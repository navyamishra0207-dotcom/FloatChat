"""Run a project utility or unittest from the repository root."""
import os
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parent
FOLDERS = [ROOT / name for name in ("src", "scripts", "tests")]

def main():
    os.chdir(ROOT)
    sys.path[:0] = [str(folder) for folder in FOLDERS]
    args = sys.argv[1:]
    if args[:2] == ["-m", "unittest"]:
        sys.argv = ["unittest", *args[2:]]
        runpy.run_module("unittest", run_name="__main__")
        return
    if not args:
        raise SystemExit("Usage: python run.py filename.py [arguments]")
    matches = [folder / Path(args[0]).name for folder in FOLDERS]
    matches = [p for p in matches if p.is_file() and p.suffix == ".py"]
    if len(matches) != 1:
        raise SystemExit("Specify a Python file in src, scripts or tests.")
    sys.argv = [str(matches[0]), *args[1:]]
    runpy.run_path(sys.argv[0], run_name="__main__")

if __name__ == "__main__":
    main()
