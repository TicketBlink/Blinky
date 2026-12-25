#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use percent_encoding::{utf8_percent_encode, AsciiSet, CONTROLS};
use rand::RngCore;
use serde::Serialize;
use std::{
    fs,
    io::{BufRead, BufReader, Read, Write},
    net::{SocketAddr, TcpStream},
    path::PathBuf,
    process::{Child, ChildStderr, ChildStdout, Command, Stdio},
    sync::{mpsc, Arc, Mutex},
    thread,
    time::{Duration, Instant},
};
use tauri::{Manager, RunEvent, State};

const SQLITE_PATH_ENCODE_SET: &AsciiSet = &CONTROLS
    .add(b' ')
    .add(b'"')
    .add(b'#')
    .add(b'?')
    .add(b'%');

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
                request_graceful_shutdown(&self.api);
                let deadline = Instant::now() + Duration::from_secs(5);
                loop {
                    match child.try_wait() {
                        Ok(Some(_)) => break,
                        Ok(None) if Instant::now() < deadline => {
                            thread::sleep(Duration::from_millis(100));
                        }
                        _ => {
                            let _ = child.kill();
                            let _ = child.wait();
                            break;
                        }
                    }
                }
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

fn sqlite_url(path: &std::path::Path) -> String {
    let path = path.to_string_lossy().replace('\\', "/");
    let encoded_path = utf8_percent_encode(&path, SQLITE_PATH_ENCODE_SET);
    format!("sqlite:///{encoded_path}")
}

fn sidecar_executable(resource_dir: &std::path::Path) -> PathBuf {
    let name = if cfg!(windows) { "blinky-api.exe" } else { "blinky-api" };
    resource_dir.join("blinky-api").join(name)
}

fn request_graceful_shutdown(api: &ApiConfig) {
    let address = SocketAddr::from(([127, 0, 0, 1], api.port));
    let origin = if cfg!(debug_assertions) {
        "http://localhost:3000"
    } else if cfg!(target_os = "windows") {
        "http://tauri.localhost"
    } else {
        "tauri://localhost"
    };
    if let Ok(mut stream) = TcpStream::connect_timeout(&address, Duration::from_secs(1)) {
        let _ = stream.set_write_timeout(Some(Duration::from_secs(1)));
        let _ = stream.set_read_timeout(Some(Duration::from_secs(1)));
        let request = format!(
            "POST /desktop/shutdown HTTP/1.1\r\nHost: 127.0.0.1:{}\r\nOrigin: {}\r\nX-Blinky-Desktop-Token: {}\r\nContent-Length: 0\r\nConnection: close\r\n\r\n",
            api.port, origin, api.token
        );
        if stream.write_all(request.as_bytes()).is_ok() {
            let mut response = [0_u8; 512];
            let _ = stream.read(&mut response);
        }
    }
}

/// Capture bounded startup diagnostics without writing them to disk.
fn capture_stderr(
    stderr: ChildStderr,
    token: String,
) -> (Arc<Mutex<String>>, thread::JoinHandle<()>) {
    const MAX_DIAGNOSTIC_BYTES: usize = 12 * 1024;
    let captured = Arc::new(Mutex::new(String::new()));
    let output = Arc::clone(&captured);
    let reader = thread::spawn(move || {
        let reader = BufReader::new(stderr);
        for line in reader.lines() {
            match line {
                Ok(line) => {
                    let safe_line = line.replace(token.as_str(), "[redacted]");
                    if let Ok(mut buffer) = output.lock() {
                        buffer.push_str(&safe_line);
                        buffer.push('\n');
                        if buffer.len() > MAX_DIAGNOSTIC_BYTES {
                            let excess = buffer.len() - MAX_DIAGNOSTIC_BYTES;
                            let boundary = buffer
                                .char_indices()
                                .find(|(index, _)| *index >= excess)
                                .map(|(index, _)| index)
                                .unwrap_or(buffer.len());
                            buffer.drain(..boundary);
                        }
                    }
                }
                Err(_) => break,
            }
        }
    });
    (captured, reader)
}

fn startup_error(message: &str, diagnostics: &Arc<Mutex<String>>) -> String {
    let details = diagnostics.lock().map(|value| value.clone()).unwrap_or_default();
    if details.trim().is_empty() {
        message.to_string()
    } else {
        format!("{message}\n\nStartup diagnostics (sensitive values redacted):\n{details}")
    }
}

/// Read the actual port chosen by the child after it has bound its own socket.
fn wait_for_api(child: &mut Child, stdout: ChildStdout, token: &str) -> Result<u16, String> {
    let (sender, receiver) = mpsc::channel();
    thread::spawn(move || {
        let reader = BufReader::new(stdout);
        for line in reader.lines() {
            match line {
                Ok(line) => {
                    if line.starts_with("BLINKY_API_READY:") && sender.send(line).is_err() {
                        break;
                    }
                }
                Err(_) => break,
            }
        }
    });

    // First launch may need to initialize a fresh SQLite database and apply several migrations.\n    // Allow slower disks and security-scanned Windows installations enough time to finish.\n    let startup_deadline = Instant::now() + Duration::from_secs(120);
    let port = loop {
        if let Some(status) = child.try_wait().map_err(|_| "Could not inspect the local API process.".to_string())? {
            return Err(format!("The local API process exited during startup ({status}). Check the bundled API resources."));
        }
        match receiver.recv_timeout(Duration::from_millis(100)) {
            Ok(line) => {
                if let Some(value) = line.strip_prefix("BLINKY_API_READY:") {
                    let port = value.trim().parse::<u16>()
                        .map_err(|_| "The local API reported an invalid listening port.".to_string())?;
                    if port == 0 {
                        return Err("The local API reported port zero instead of a bound port.".to_string());
                    }
                    break port;
                }
            }
            Err(mpsc::RecvTimeoutError::Timeout) => {
                if Instant::now() >= startup_deadline {
                    return Err("The local API did not report a listening port within 20 seconds.".to_string());
                }
            }
            Err(mpsc::RecvTimeoutError::Disconnected) => {
                return Err("The local API closed its startup channel unexpectedly.".to_string());
            }
        }
    };

    let address = SocketAddr::from(([127, 0, 0, 1], port));
    let origin = if cfg!(debug_assertions) {
        "http://localhost:3000"
    } else if cfg!(target_os = "windows") {
        "http://tauri.localhost"
    } else {
        "tauri://localhost"
    };
    let request = format!(
        "GET /ready HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nOrigin: {origin}\r\nX-Blinky-Desktop-Token: {token}\r\nConnection: close\r\n\r\n"
    );
    let health_deadline = Instant::now() + Duration::from_secs(5);
    loop {
        if let Some(status) = child.try_wait().map_err(|_| "Could not inspect the local API process.".to_string())? {
            return Err(format!("The local API process stopped during health verification ({status})."));
        }
        if let Ok(mut stream) = TcpStream::connect_timeout(&address, Duration::from_millis(250)) {
            let _ = stream.set_read_timeout(Some(Duration::from_secs(2)));
            if stream.write_all(request.as_bytes()).is_ok() {
                let mut response = String::new();
                if stream.read_to_string(&mut response).is_ok()
                    && response.starts_with("HTTP/1.1 200")
                {
                    return Ok(port);
                }
            }
        }
        if Instant::now() >= health_deadline {
            return Err("The local API failed its authenticated database readiness check.".to_string());
        }
        thread::sleep(Duration::from_millis(100));
    }
}

fn start_runtime(app: &tauri::App) -> Result<DesktopRuntime, Box<dyn std::error::Error>> {
    let resource_dir = app.path().resource_dir()?;
    let executable = sidecar_executable(&resource_dir);
    let sidecar_dir = executable.parent().ok_or_else(|| {
        std::io::Error::new(std::io::ErrorKind::NotFound, "Invalid bundled API path")
    })?;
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
    let token = new_token();
    let mut command = Command::new(&executable);
    command
        .current_dir(sidecar_dir)
        .env("APP_ENV", if cfg!(debug_assertions) { "development" } else { "production" })
        .env("BLINKY_DESKTOP_MODE", "true")
        .env("BLINKY_DESKTOP_TOKEN", &token)
        .env("BLINKY_DESKTOP_PORT", "0")
        .env("DATABASE_URL", sqlite_url(&database_path))
        .env("UPLOADS_DIRECTORY", uploads_dir.to_string_lossy().as_ref());

    // PyInstaller needs a console-enabled executable so stdout/stderr can carry
    // the readiness handshake and diagnostics. Suppress a separate console window
    // when the parent is the Windows GUI application.
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x08000000); // CREATE_NO_WINDOW
    }

    let mut child = command
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()?;

    let stderr = child.stderr.take().ok_or_else(|| {
        std::io::Error::other("Could not capture local API diagnostics")
    })?;
    let (diagnostics, diagnostics_reader) = capture_stderr(stderr, token.clone());

    let stdout = child.stdout.take().ok_or_else(|| {
        std::io::Error::other("Could not capture local API startup channel")
    })?;
    let port = match wait_for_api(&mut child, stdout, &token) {
        Ok(port) => port,
        Err(error) => {
            let _ = child.kill();
            let _ = child.wait();
            let _ = diagnostics_reader.join();
            return Err(std::io::Error::other(startup_error(&error, &diagnostics)).into());
        }
    };

    drop(diagnostics_reader);
    let api = ApiConfig { port, token };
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
