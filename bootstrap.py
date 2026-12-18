"""Create a private venv, install, test and launch. Run from the repository."""
from pathlib import Path
import subprocess
import sys
import venv

root = Path(__file__).resolve().parent
env = root / ".venv"
python = env / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
if sys.version_info < (3, 10):
    raise SystemExit("Python 3.10+ required")
if not python.exists():
    venv.create(env, with_pip=True)
for args in [["-m", "pip", "install", "-r", "requirements.txt"],
             ["-B", "-m", "unittest", "-q"], ["-B", "app.py"]]:
    subprocess.run([str(python), *args], cwd=root, check=True)
