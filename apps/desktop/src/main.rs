#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use rand::RngCore;
use serde::Serialize;
use std::{
    fs,
    io::{Read, Write},
    net::{TcpListener, TcpStream, SocketAddr},
    path::PathBuf,
    process::{Child, Command, Stdio},
    sync::Mutex,
    thread,
    time::{Duration, Instant},
};
use tauri::{Manager, RunEvent, State};

#[derive(Clone, Serialize)]
#[serde(rename_all = "camelCase")]
struct ApiConfig {
    port: u16,
    token: String,
}

struct DesktopRuntime {
    child: Mutex<Option<Child>>,
    api: ApiConfig,
}

impl DesktopRuntime {
    fn shutdown(&self) {
        if let Ok(mut guard) = self.child.lock() {
            if let Some(child) = guard.as_mut() {
                let _ = child.kill();
                let _ = child.wait();
            }
            *guard = None;
        }
    }
}

impl Drop for DesktopRuntime {
    fn drop(&mut self) {
        self.shutdown();
    }
}

#[tauri::command]
fn get_api_config(runtime: State<'_, DesktopRuntime>) -> ApiConfig {
    runtime.api.clone()
}

fn new_token() -> String {
    let mut bytes = [0_u8; 32];
    rand::rngs::OsRng.fill_bytes(&mut bytes);
    bytes.iter().map(|byte| format!("{byte:02x}")).collect()
}

fn allocate_loopback_port() -> Result<u16, String> {
    let listener = TcpListener::bind(("127.0.0.1", 0))
        .map_err(|_| "Could not reserve a local API port.".to_string())?;
    listener.local_addr().map(|address| address.port())
        .map_err(|_| "Could not determine the local API port.".to_string())
}

fn sqlite_url(path: &std::path::Path) -> String {
    let path = path.to_string_lossy().replace('\\', "/");
    if path.starts_with('/') {
        format!("sqlite:///{path}")
    } else {
        format!("sqlite:///{path}")
    }
}

fn sidecar_executable(resource_dir: &std::path::Path) -> PathBuf {
    let name = if cfg!(windows) { "blinky-api.exe" } else { "blinky-api" };
    resource_dir.join("blinky-api").join(name)
}

fn wait_for_api(child: &mut Child, port: u16, token: &str) -> Result<(), String> {
    let address = SocketAddr::from(([127, 0, 0, 1], port));
    let deadline = Instant::now() + Duration::from_secs(15);
    loop {
        if let Some(status) = child.try_wait().map_err(|_| "Could not inspect the local API process.".to_string())? {
            return Err(format!("The local API process exited during startup ({status}). Check the bundled API resources."));
        }
        if let Ok(mut stream) = TcpStream::connect_timeout(&address, Duration::from_millis(150)) {
            let origin = if cfg!(target_os = "windows") {
                "http://tauri.localhost"
            } else {
                "tauri://localhost"
            };
            let request = format!(
                "GET /health HTTP/1.1\\r\\nHost: 127.0.0.1:{port}\\r\\nOrigin: {origin}\\r\\nX-Blinky-Desktop-Token: {token}\\r\\nConnection: close\\r\\n\\r\\n"
            );
            let _ = stream.set_read_timeout(Some(Duration::from_secs(2)));
            if stream.write_all(request.as_bytes()).is_ok() {
                let mut response = String::new();
                if stream.read_to_string(&mut response).is_ok()
                    && response.starts_with("HTTP/1.1 200")
                {
                    return Ok(());
                }
            }
        }
        if Instant::now() >= deadline {
            let _ = child.kill();
            let _ = child.wait();
            return Err("The local API did not start within 15 seconds.".to_string());
        }
        thread::sleep(Duration::from_millis(100));
    }
}

fn start_runtime(app: &tauri::App) -> Result<DesktopRuntime, Box<dyn std::error::Error>> {
    let resource_dir = app.path().resource_dir()?;
    let executable = sidecar_executable(&resource_dir);
    let sidecar_dir = executable.parent().ok_or_else(|| std::io::Error::new(std::io::ErrorKind::NotFound, "Invalid bundled API path"))?;
    if !executable.is_file() || !sidecar_dir.join("_internal").is_dir() {
        return Err(format!(
            "Bundled API sidecar is missing. Build it for this operating system and place it in {}.",
            sidecar_dir.display()
        ).into());
    }

    let app_data = app.path().app_data_dir()?;
    let uploads_dir = app_data.join("uploads");
    fs::create_dir_all(&uploads_dir)?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        fs::set_permissions(&app_data, fs::Permissions::from_mode(0o700))?;
        fs::set_permissions(&uploads_dir, fs::Permissions::from_mode(0o700))?;
    }

    let database_path = app_data.join("blinky.sqlite3");
    let port = allocate_loopback_port()?;
    let token = new_token();
    let api = ApiConfig { port, token: token.clone() };

    let mut child = Command::new(&executable)
        .current_dir(sidecar_dir)
        .env("APP_ENV", "production")
        .env("BLINKY_DESKTOP_MODE", "true")
        .env("BLINKY_DESKTOP_TOKEN", &token)
        .env("BLINKY_DESKTOP_PORT", port.to_string())
        .env("DATABASE_URL", sqlite_url(&database_path))
        .env("UPLOADS_DIRECTORY", uploads_dir.to_string_lossy().as_ref())
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()?;

    if let Err(error) = wait_for_api(&mut child, port, &token) {
        let _ = child.kill();
        let _ = child.wait();
        return Err(std::io::Error::other(error).into());
    }

    Ok(DesktopRuntime { child: Mutex::new(Some(child)), api })
}

fn main() {
    let app = tauri::Builder::default()
        .setup(|app| {
            let runtime = start_runtime(app)?;
            app.manage(runtime);
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![get_api_config])
        .build(tauri::generate_context!())
        .expect("error while building Blinky desktop application");

    app.run(|handle, event| {
        if matches!(event, RunEvent::Exit) {
            if let Some(runtime) = handle.try_state::<DesktopRuntime>() {
                runtime.shutdown();
            }
        }
    });
}
