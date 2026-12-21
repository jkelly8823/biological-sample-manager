#!/usr/bin/env python3
import hashlib
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
REQUIREMENTS = ROOT / "requirements.txt"
INSTALL_MARKER = VENV / ".requirements.sha256"


def venv_python():
    if os.name == "nt":
        return VENV / "Scripts" / "python.exe"
    return VENV / "bin" / "python"


def main():
    if sys.version_info < (3, 10):
        raise RuntimeError("Python 3.10 or newer is required.")
    if not REQUIREMENTS.is_file():
        raise FileNotFoundError(f"Requirements file not found: {REQUIREMENTS}")

    interpreter = venv_python()
    if not interpreter.is_file():
        if VENV.exists():
            raise RuntimeError(
                f"{VENV} exists but has no Python interpreter for this OS. "
                "Use a fresh virtual environment and try again.")
        subprocess.run(
            [sys.executable, "-m", "venv", str(VENV)],
            cwd=ROOT,
            check=True)

    requirements_hash = hashlib.sha256(REQUIREMENTS.read_bytes()).hexdigest()
    installed_hash = (
        INSTALL_MARKER.read_text(encoding="utf-8").strip()
        if INSTALL_MARKER.is_file()
        else None)
    imports_available = subprocess.run(
        [str(interpreter), "-c", "import pandas, streamlit"],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False).returncode == 0

    if requirements_hash != installed_hash or not imports_available:
        subprocess.run(
            [str(interpreter), "-m", "pip", "install",
             "--disable-pip-version-check", "-r", str(REQUIREMENTS)],
            cwd=ROOT,
            check=True)
        INSTALL_MARKER.write_text(requirements_hash, encoding="utf-8")

    return subprocess.run(
        [str(interpreter), "-m", "streamlit", "run", "app.py", *sys.argv[1:]],
        cwd=ROOT,
        check=False).returncode


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (FileNotFoundError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"Unable to start Biological Sample Manager: {error}", file=sys.stderr)
        raise SystemExit(1) from error
