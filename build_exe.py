"""
Reproducible PyInstaller build script for standalone single-file native desktop
CareerLens.exe (windowed mode using Edge WebView2 via pywebview).
"""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def build() -> int:
    sep = ";" if os.name == "nt" else ":"
    icon_file = ROOT / "frontend" / "static" / "img" / "careerlens.ico"

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        "CareerLens",
    ]
    if icon_file.is_file():
        cmd.extend(["--icon", str(icon_file)])

    cmd.extend([
        "--add-data",
        f"{ROOT / 'frontend' / 'templates'}{sep}frontend/templates",
        "--add-data",
        f"{ROOT / 'frontend' / 'static'}{sep}frontend/static",
        "--collect-all",
        "webview",
        "--collect-all",
        "pythonnet",
        "--collect-all",
        "clr_loader",
        "--collect-all",
        "pypdfium2",
        "--collect-all",
        "pypdfium2_raw",
        "--collect-submodules",
        "uvicorn",
        "--collect-submodules",
        "fastapi",
        "--collect-submodules",
        "starlette",
        "--collect-submodules",
        "pydantic",
        "--collect-submodules",
        "pydantic_settings",
        "--collect-submodules",
        "bs4",
        "--collect-submodules",
        "api",
        "--collect-submodules",
        "frontend",
        "--collect-submodules",
        "src.cv",
        "--collect-submodules",
        "src.evaluation",
        "--collect-submodules",
        "src.matching",
        "--collect-submodules",
        "src.assistant",
        "--hidden-import",
        "clr",
        "--hidden-import",
        "multipart",
        "--hidden-import",
        "python_multipart",
        "--hidden-import",
        "dotenv",
        "--hidden-import",
        "werkzeug.security",
        "--hidden-import",
        "werkzeug.serving",
        "--hidden-import",
        "sqlite3",
        str(ROOT / "desktop_entry.py"),
    ])

    # Exclude unrelated GUI, scientific, and dev/test packages from the global environment
    for excluded in (
        "PyQt5",
        "PyQt6",
        "PySide2",
        "PySide6",
        "shiboken6",
        "kivy",
        "kivymd",
        "pygame",
        "wx",
        "gi",
        "zmq",
        "pytest",
        "tkinter",
        "matplotlib",
        "scipy",
        "pandas",
        "numpy",
        "PIL",
        "torch",
        "tensorflow",
        "cv2",
        "IPython",
        "jupyter",
        "notebook",
        "streamlit",
        "langchain",
        "langgraph",
        "langchain_core",
        "rich",
        "pygments",
    ):
        cmd.extend(["--exclude-module", excluded])

    print("Running PyInstaller native desktop build...")
    result = subprocess.run(cmd, cwd=str(ROOT))
    if result.returncode != 0:
        return result.returncode

    exe_path = ROOT / "dist" / ("CareerLens.exe" if os.name == "nt" else "CareerLens")
    if not exe_path.is_file():
        print(f"[ERROR] Expected executable not found at {exe_path}")
        return 1

    size_mb = exe_path.stat().st_size / (1024 * 1024)
    print(f"\n[OK] Standalone native desktop EXE built: {exe_path} ({size_mb:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(build())
