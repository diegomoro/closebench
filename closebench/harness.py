"""Stage public inputs, run engines month by month, score them and write scoreboards."""
import json
import os
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

from . import scoring, sets
from .sets import PRIVATE_NAMES

PACKAGE = Path(__file__).resolve().parent
BASELINE = PACKAGE / "baselines" / "baseline.py"


def copy_public(source, dest):
    """Copy a public file or folder. Refuses evaluator files, links and anything that is not a plain file."""
    source, dest = Path(source), Path(dest)
    if source.name == ".complete":          # generator bookkeeping marker, not client data
        return
    if source.name.lower() in PRIVATE_NAMES:
        raise ValueError(f"Refusing to stage evaluator file {source}")
    attrs = getattr(source.lstat(), "st_file_attributes", 0)
    if source.is_symlink() or attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
        raise ValueError(f"Refusing to stage a link: {source}")
    if source.is_dir():
        dest.mkdir(parents=True, exist_ok=True)
        for child in sorted(source.iterdir()):
            copy_public(child, dest / child.name)
    elif source.is_file():
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
    else:
        raise ValueError(f"Missing public source {source}")


def stage(spec, company, public, month):
    """Make `public` hold what the client has handed over by the close of `month`, and nothing later."""
    company, public = Path(company), Path(public)
    if month not in spec.months:
        raise ValueError(f"{month} is not a month of set {spec.id}")
    public.mkdir(parents=True, exist_ok=True)
    for item in spec.public_root:
        if not (public / item).exists():
            copy_public(company / item, public / item)
    for m in spec.months:
        if m > month:
            break
        for part in ("exports", "client_close"):
            if not (public / m / part).exists():
                copy_public(company / m / part, public / m / part)


def engine_command(engine):
    """A .py path runs with this Python. Anything else is a command line, split with shell rules."""
    text = str(engine)
    if text.lower().endswith(".py") and Path(text).exists():
        return [sys.executable, "-B", str(Path(text).resolve())]
    return shlex.split(text, posix=(os.name != "nt"))


def run_engine_on_company(spec, company, engine, timeout=900):
    """Run an engine across the company's scored months. Yields (month, prediction or None, error text)."""
    command = engine_command(engine)
    with tempfile.TemporaryDirectory(prefix="closebench-") as tmp:
        tmp = Path(tmp)
        public, output = tmp / "client", tmp / "output"
        output.mkdir()
        env = dict(os.environ, CLOSEBENCH_SET=str(spec.id), PYTHONDONTWRITEBYTECODE="1")
        for month in spec.scored_months:
            stage(spec, company, public, month)
            try:
                done = subprocess.run(command + ["--input", str(public), "--month", month, "--output", str(output)],
                                      cwd=tmp, env=env, capture_output=True, text=True, timeout=timeout)
                error = "" if done.returncode == 0 else f"exit {done.returncode}: {done.stderr[-2000:]}"
            except subprocess.TimeoutExpired:
                error = f"timed out after {timeout}s"
            yield month, scoring.load_prediction(output / month / "findings.json"), error


def run(engine, plan_record, results_dir, label, timeout=900, progress=print):
    """Run an engine (a path, a command, 'oracle' or 'baseline') over a materialized split."""
    results_dir = Path(results_dir) / label
    if results_dir.exists():
        shutil.rmtree(results_dir)
    results_dir.mkdir(parents=True)
    rows, errors = [], []
    for key, part in plan_record["sets"].items():
        spec = sets.get(key)
        for company in map(Path, part["paths"]):
            if engine == "oracle":
                outputs = ((m, spec.oracle(company / m), "") for m in spec.scored_months)
            else:
                path = BASELINE if engine == "baseline" else engine
                outputs = run_engine_on_company(spec, company, path, timeout)
            for month, prediction, error in outputs:
                if error:
                    errors.append(dict(set=spec.id, company=company.name, month=month, error=error))
                if prediction is not None:
                    dest = results_dir / f"set{spec.id}" / company.name / month / "findings.json"
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_text(json.dumps(prediction, indent=1) + "\n", encoding="utf-8")
                rows.append(scoring.score_month(spec.id, company / month, prediction))
        if progress:
            progress(f"  set {spec.id}: scored {sum(r['set'] == spec.id for r in rows)} company-months")
    summary = scoring.summarize(rows)
    write_results(results_dir, label, plan_record, rows, summary, errors)
    return summary


def write_results(results_dir, label, plan_record, rows, summary, errors=(), meta=None):
    from .report import scoreboard_markdown, month_rows_csv
    results_dir = Path(results_dir)
    results_dir.mkdir(parents=True, exist_ok=True)
    record = dict(label=label, split=plan_record.get("split"), summary=summary, errors=list(errors), meta=meta or {})
    (results_dir / "score.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (results_dir / "months.csv").write_text(month_rows_csv(rows), encoding="utf-8")
    (results_dir / "SCOREBOARD.md").write_text(scoreboard_markdown(label, plan_record.get("split"), rows, summary, errors),
                                               encoding="utf-8")
