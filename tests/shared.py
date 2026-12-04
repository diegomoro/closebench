"""Shared, generated-once fixtures for the test modules. unittest runs every module in one process."""
import atexit
import shutil
import tempfile
from pathlib import Path

from closebench import harness, splits

_ROOT = None
_CACHE = {}


def workdir():
    global _ROOT
    if _ROOT is None:
        _ROOT = Path(tempfile.mkdtemp(prefix="closebench-tests-"))
        atexit.register(shutil.rmtree, _ROOT, True)
    return _ROOT


def dev_split():
    """The full dev split, generated once per test process."""
    if "dev" not in _CACHE:
        _CACHE["dev"] = splits.materialize("dev", workdir() / "data")
    return _CACHE["dev"]


def dev_run(engine):
    """Oracle or baseline summary over the full dev split, computed once."""
    key = ("run", engine)
    if key not in _CACHE:
        _CACHE[key] = harness.run(engine, dev_split(), workdir() / "results", engine, progress=None)
    return _CACHE[key]
