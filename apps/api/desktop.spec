# PyInstaller one-directory bundle for the local FastAPI sidecar.
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

api_dir = Path(SPECPATH).resolve()
hidden = []
for package in ("app", "alembic", "uvicorn", "fastapi", "pydantic_settings", "multipart", "docx", "pypdf", "sqlalchemy.dialects.sqlite"):
    hidden.extend(collect_submodules(package))

a = Analysis(
    [str(api_dir / "desktop_entry.py")],
    pathex=[str(api_dir)],
    binaries=[],
    datas=[
        (str(api_dir / "alembic.ini"), "."),
        (str(api_dir / "migrations"), "migrations"),
    ],
    hiddenimports=hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="blinky-api",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="blinky-api",
)
