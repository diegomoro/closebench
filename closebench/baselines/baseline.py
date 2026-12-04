"""CloseBench reference baseline for the engine track.

The harness sets CLOSEBENCH_SET to 1, 2, 3 or 4 and calls:
    python baseline.py --input CLIENT_FOLDER --month YYYY-MM --output OUTPUT_FOLDER
This file hands the call to the simple baseline written for that set. Each is deliberately naive:
it shows the file contract and sets the starting line, nothing more.
"""
import os
import runpy
import sys
from pathlib import Path

if __name__ == "__main__":
    which = os.environ.get("CLOSEBENCH_SET", "")
    if which not in ("1", "2", "3", "4"):
        sys.exit("Set CLOSEBENCH_SET to 1, 2, 3 or 4.")
    runpy.run_path(str(Path(__file__).with_name(f"set{which}.py")), run_name="__main__")
