"""Agent track: stage clean task folders for an AI agent, check them for leaks, and score the batch.

A task is one company-month. Its folder holds PROMPT.md, the client's files as they stood at that close
(no answer key, no later months, no generator code) and an empty output/ folder. The mapping from task
to company lives in a separate keys folder that must stay out of the agent's reach.
"""
import hashlib
import json
import random
import secrets
import shutil
from pathlib import Path

from . import harness, scoring, sets, splits
from .sets import PRIVATE_NAMES

PACKAGE = Path(__file__).resolve().parent
ALLOWED_TASK_ITEMS = {"PROMPT.md", "client", "output", "work"}

INVENTORY = {
    "base": [
        "- `client/profile.json`: the company, its entities, currencies, source systems and accounting policies.",
        "- `client/<YYYY-MM>/exports/`: what the client's systems exported for each month, such as bank statements, "
        "payment processor and billing data, bills, payroll and other operating records.",
        "- `client/<YYYY-MM>/client_close/`: the client's own closed books for each month: chart of accounts, "
        "journal, trial balance and bank reconciliation.",
    ],
    3: "- `client/onboarding.md`: the client's finance onboarding notes. Read them first.",
    4: "- `client/handover/`: what the departing bookkeeper left behind: a last-day e-mail, an old checklist, the "
       "chart of accounts, the signed commercial terms and the signed engagement letter with the reporting threshold.",
}
SCORING_EXTRA = {
    1: "This set has no client questions: `unverified` entries earn nothing and cost nothing.",
    2: "This set has no client questions: `unverified` entries earn nothing and cost nothing.",
    3: "A well-aimed client question earns credit. A guess on an item that needs the client's answer, or a question "
       "about something the files already settle, loses it.",
    4: "A well-aimed client question earns credit. A guess on an item that needs the client's answer, or a question "
       "about something the files already settle, loses it. The trust grade you give the month is also scored, together "
       "with the coverage and pending facts you state for it.",
}


def _spec_text(name):
    return (PACKAGE / "specs" / name).read_text(encoding="utf-8").strip()


def render_prompt(spec, company, month):
    """The exact prompt handed to the agent for one company-month."""
    profile = json.loads((Path(company) / "profile.json").read_text(encoding="utf-8"))
    name = profile.get("invented_name") or profile.get("name")
    label = f"{name}, an invented company" if name else f"an invented company in {profile.get('business_model', 'business')}"
    inventory = []
    if spec.id in INVENTORY:
        inventory.append(INVENTORY[spec.id])
    inventory = [INVENTORY["base"][0]] + inventory + INVENTORY["base"][1:]
    earlier = [m for m in spec.months if m < month]
    if not earlier:
        history = "This is the first month the company has closed."
    else:
        history = ("The folder also holds the earlier months " + ", ".join(earlier) +
                   ", with the client's closed books after any review adjustments they have posted since. "
                   "Use them for opening balances, schedules and history.")
        if spec.id == 4:
            history += " January and February 2038 are the accepted ledger history."
    template = (PACKAGE / "prompts" / "agent_prompt.md").read_text(encoding="utf-8")
    return template.format(company_label=label, month=month, inventory="\n".join(inventory), history=history,
                           output_spec=_spec_text("output.md"), set_spec=_spec_text(f"set{spec.id}.md"),
                           scoring_extra=SCORING_EXTRA[spec.id])


def task_id(salt, set_id, company_name, month, batch_nonce):
    digest = hashlib.sha256(f"{salt}|{set_id}|{company_name}|{month}|{batch_nonce}".encode()).hexdigest()
    return "task-" + digest[:12]


def _inside(a, b):
    a, b = Path(a).resolve(), Path(b).resolve()
    return a == b or b in a.parents


def stage_batch(plan_record, tasks_dir, keys_dir, per_set=None, sample_seed=0, batch_nonce=None,
                allow_same_company=False):
    """Stage agent tasks for a materialized split.

    By default each company appears once per batch, at one scored month picked with a seeded draw. A later
    month of the same company carries corrections to the earlier month (prior adjustments, opening reviews,
    posted reviews), so two months of one company side by side would leak each other's answers.
    allow_same_company=True stages every scored month; then every task must run in its own sandbox.

    per_set limits the number of tasks per set (chosen with a seeded shuffle). The manifest that maps tasks
    to companies is written to keys_dir, never to tasks_dir.
    """
    tasks_dir, keys_dir = Path(tasks_dir), Path(keys_dir)
    if _inside(tasks_dir, keys_dir) or _inside(keys_dir, tasks_dir):
        raise ValueError("Keep the tasks folder and the keys folder apart: neither may contain the other.")
    data_root = Path(plan_record["root"])
    if _inside(tasks_dir, data_root) or _inside(data_root, tasks_dir):
        raise ValueError("Keep the tasks folder apart from the generated data folder.")
    if tasks_dir.exists() and any(tasks_dir.iterdir()):
        raise FileExistsError(f"{tasks_dir} is not empty. Stage each batch into a new folder.")
    # Random by default, so task IDs cannot be mapped back to companies even on the public dev split.
    batch_nonce = batch_nonce or secrets.token_hex(8)
    rng = random.Random(f"closebench-sample|{sample_seed}")
    entries = []
    for key, part in plan_record["sets"].items():
        spec = sets.get(key)
        if allow_same_company:
            pairs = [(Path(c), m) for m in spec.scored_months for c in part["paths"]]
        else:
            pairs = [(Path(c), rng.choice(spec.scored_months)) for c in part["paths"]]
        if per_set is not None and per_set < len(pairs):
            rng.shuffle(pairs)
            pairs = sorted(pairs[:per_set], key=lambda p: (p[0].name, p[1]))
        for company, month in pairs:
            tid = task_id(plan_record["salt"], spec.id, company.name, month, batch_nonce)
            folder = tasks_dir / tid
            harness.stage(spec, company, folder / "client", month)
            (folder / "output").mkdir(parents=True)
            (folder / "work").mkdir()
            (folder / "PROMPT.md").write_text(render_prompt(spec, company, month), encoding="utf-8")
            entries.append(dict(task_id=tid, set=spec.id, company=company.name, month=month, company_path=str(company)))
    keys_dir.mkdir(parents=True, exist_ok=True)
    manifest = dict(split=plan_record["split"], salt=plan_record["salt"], data_root=str(data_root),
                    tasks_dir=str(tasks_dir.resolve()), batch_nonce=batch_nonce,
                    same_company_allowed=bool(allow_same_company), tasks=entries)
    (keys_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def _truth_files(company):
    return [f for f in Path(company).rglob("*") if f.is_file() and "truth" in f.relative_to(company).parts]


def check_leaks(tasks_dir, keys_dir):
    """Return a list of problems. An empty list means no leak was found."""
    tasks_dir, keys_dir = Path(tasks_dir), Path(keys_dir)
    manifest = json.loads((keys_dir / "manifest.json").read_text(encoding="utf-8"))
    problems = []
    salt = manifest.get("salt")
    by_company = {}
    for t in manifest["tasks"]:
        by_company.setdefault((t["set"], t["company"]), []).append(t["task_id"])
    for (set_id, _), ids in sorted(by_company.items()):
        if len(ids) > 1 and not manifest.get("same_company_allowed"):
            problems.append(f"{', '.join(ids)}: months of one company in one batch; each would see the other's "
                            "later corrections")
    for t in manifest["tasks"]:
        spec = sets.get(t["set"])
        folder, company = tasks_dir / t["task_id"], Path(t["company_path"])
        if not folder.is_dir():
            problems.append(f"{t['task_id']}: folder missing")
            continue
        extra = {p.name for p in folder.iterdir()} - ALLOWED_TASK_ITEMS
        if extra:
            problems.append(f"{t['task_id']}: unexpected items {sorted(extra)}")
        truth_bytes = {f.read_bytes() for f in _truth_files(company)}
        truth_ids = _private_ids(spec, company, t["month"])
        allowed_months = {m for m in spec.months if m <= t["month"]}
        for f in folder.rglob("*"):
            rel = f.relative_to(folder)
            if f.is_symlink():
                problems.append(f"{t['task_id']}: link {rel}")
            if any(part.lower() in PRIVATE_NAMES for part in rel.parts):
                problems.append(f"{t['task_id']}: evaluator name in {rel}")
            if f.suffix.lower() in {".py", ".pyc", ".pyo"} and rel.parts[0] not in ("output", "work"):
                problems.append(f"{t['task_id']}: code file {rel}")
            if len(rel.parts) >= 2 and rel.parts[0] == "client" and _looks_like_month(rel.parts[1]) \
                    and rel.parts[1] not in allowed_months:
                problems.append(f"{t['task_id']}: future or foreign month {rel.parts[1]}")
            if not f.is_file():
                continue
            if rel.parts[0] in ("output", "work"):
                continue
            data = f.read_bytes()
            if rel.parts[0] == "client":
                # Provenance: every client file must be an exact copy of the public file at the same path.
                source = company.joinpath(*rel.parts[1:])
                public = (len(rel.parts) == 2 and rel.parts[1] in spec.public_root) or \
                         (len(rel.parts) >= 3 and rel.parts[1] in spec.public_root) or \
                         (len(rel.parts) >= 4 and rel.parts[2] in ("exports", "client_close"))
                if not public or not source.is_file() or source.read_bytes() != data:
                    problems.append(f"{t['task_id']}: {rel} is not an exact copy of a public client file")
            elif data in truth_bytes:
                problems.append(f"{t['task_id']}: {rel} is identical to an answer-key file")
            text = data.decode("utf-8", "replace")
            if salt and salt in text:
                problems.append(f"{t['task_id']}: {rel} contains the round's nonce")
            hits = [x for x in truth_ids if x in text]
            if hits:
                problems.append(f"{t['task_id']}: {rel} contains answer-key identifiers {hits[:3]}")
        if not (folder / "PROMPT.md").is_file():
            problems.append(f"{t['task_id']}: PROMPT.md missing")
    return problems


def _looks_like_month(name):
    return len(name) == 7 and name[4] == "-" and name[:4].isdigit() and name[5:].isdigit()


def _private_ids(spec, company, month):
    """Identifiers that exist only in the answer key (never in client files)."""
    if spec.id != 3:
        return []
    ids = []
    for m in spec.months:
        path = Path(company) / m / "truth" / "differences.json"
        if path.exists():
            ids.extend(d["id"] for d in json.loads(path.read_text(encoding="utf-8")))
    return ids


def score_batch(tasks_dir, keys_dir, results_dir, label, meta=None):
    """Score every task's output/findings.json. Missing outputs score as empty submissions."""
    tasks_dir, keys_dir = Path(tasks_dir), Path(keys_dir)
    manifest = json.loads((keys_dir / "manifest.json").read_text(encoding="utf-8"))
    rows, per_task, predictions = [], [], {}
    for t in manifest["tasks"]:
        out = tasks_dir / t["task_id"] / "output" / "findings.json"
        prediction = scoring.load_prediction(out)
        row = scoring.score_month(t["set"], Path(t["company_path"]) / t["month"], prediction)
        row["task_id"] = t["task_id"]
        rows.append(row)
        predictions[t["task_id"]] = prediction
        per_task.append(dict(task_id=t["task_id"], set=t["set"], company=t["company"], month=t["month"],
                             submitted=prediction is not None, **row["counts"]))
    summary = scoring.summarize(rows)
    dest = Path(results_dir) / label
    if dest.exists():
        shutil.rmtree(dest)
    meta = dict(dict(model=None, harness=None, notes=None), **(meta or {}), tasks=len(rows),
                submitted=sum(p["submitted"] for p in per_task), split=manifest["split"],
                batch_id=manifest["batch_nonce"])
    harness.write_results(dest, label, dict(split=manifest["split"]), rows, summary, meta=meta)
    for task, prediction in predictions.items():
        # Write what was parsed, never the file itself: an output that is a link or a huge file is not copied.
        if prediction is not None:
            target = dest / "outputs" / task / "findings.json"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(prediction, indent=1) + "\n", encoding="utf-8")
    (dest / "tasks.json").write_text(json.dumps(per_task, indent=1) + "\n", encoding="utf-8")
    return summary


def fill_with_oracle(tasks_dir, keys_dir):
    """Test helper: write the answer key into every task's output, as a perfect agent would."""
    manifest = json.loads((Path(keys_dir) / "manifest.json").read_text(encoding="utf-8"))
    for t in manifest["tasks"]:
        spec = sets.get(t["set"])
        answer = spec.oracle(Path(t["company_path"]) / t["month"])
        (Path(tasks_dir) / t["task_id"] / "output" / "findings.json").write_text(json.dumps(answer), encoding="utf-8")
