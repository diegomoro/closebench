"""CloseBench command line. Run `python -m closebench --help`."""
import argparse
import json
import sys
from pathlib import Path

from . import __version__, agent, harness, scoring, sets, splits

DEFAULT_DATA = Path("closebench-data")
DEFAULT_RESULTS = Path("results")


def _sets_arg(text):
    if not text:
        return None
    out = sorted({int(x) for x in str(text).replace(" ", "").split(",") if x})
    for k in out:
        sets.get(k)
    return out


def _split_args(p, default="dev"):
    p.add_argument("--split", choices=("dev", "test", "preview"), default=default,
                   help="dev: public seeds. test: fresh seeds salted with the round's published nonce. "
                        "preview: the test recipe with a fixed public nonce.")
    p.add_argument("--nonce", help="Evaluation-round nonce (test split only).")
    p.add_argument("--sets", help="Comma-separated subset of sets, for example 1,3. A headline needs all four.")
    p.add_argument("--per-set", type=int, help="Companies per set (default: the whole split).")
    p.add_argument("--data", type=Path, default=DEFAULT_DATA, help=f"Where generated companies live (default {DEFAULT_DATA}).")


def _materialize(a):
    if a.split == "test" and len(str(a.nonce or "").strip()) < splits.MIN_NONCE_LENGTH:
        raise ValueError(f"A test round needs a secret nonce of at least {splits.MIN_NONCE_LENGTH} characters. "
                         "Make one with `python -m closebench nonce new`.")
    return splits.materialize(a.split, a.data, a.nonce, a.per_set, _sets_arg(a.sets))


def _plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def _print_summary(label, summary):
    print(f"\n{label}")
    for k, s in summary["sets"].items():
        c = s["components"]
        parts = ", ".join(f"{scoring.COMPONENT_NAMES[n]} {100 * v:.1f}%" for n, v in c.items() if v is not None)
        print(f"  {sets.get(k).title}: {s['score']:.2f}  ({parts}; found {s['counts']['found']}/"
              f"{s['counts']['material']}, false alarms {s['counts']['false_alarms']})")
    if summary["complete"]:
        print(f"  CloseBench score: {summary['headline']:.2f} / 100")
    else:
        print("  Partial run: no headline score.")


def cmd_generate(a):
    spec = sets.get(a.set)
    path = spec.generate(a.seed, a.difficulty, a.out, a.salt)
    print(path)


def cmd_split(a):
    record = _materialize(a)
    n = sum(len(v["paths"]) for v in record["sets"].values())
    print(f"Generated {n} companies for the {a.split} split under {record['root']}")


def cmd_run(a):
    record = _materialize(a)
    engine = a.engine
    label = a.label or (engine if engine in ("oracle", "baseline") else Path(engine).stem)
    print(f"Running {label} on the {a.split} split")
    summary = harness.run(engine, record, a.results, label, timeout=a.timeout)
    _print_summary(label, summary)
    print(f"\nScoreboard: {Path(a.results) / label / 'SCOREBOARD.md'}")


def cmd_bench(a):
    """Generate the dev split, run the answer-key oracle and the baseline, and print both."""
    a.split, a.nonce = "dev", None
    record = _materialize(a)
    print(f"Dev split ready under {record['root']}")
    out = {}
    for engine in ("oracle", "baseline"):
        out[engine] = harness.run(engine, record, a.results, engine, progress=None)
        _print_summary(engine, out[engine])
    print(f"\nScoreboards: {Path(a.results) / 'oracle' / 'SCOREBOARD.md'} and {Path(a.results) / 'baseline' / 'SCOREBOARD.md'}")
    if out["oracle"]["complete"] and out["oracle"]["headline"] != 100.0:
        sys.exit("The oracle should score 100. Something is wrong with the scorer or the data.")


def cmd_score(a):
    prediction = scoring.load_prediction(a.findings)
    row = scoring.score_month(a.set, a.month, prediction)
    summary = scoring.summarize([row])
    print(json.dumps(dict(counts=row["counts"], set=summary["sets"][int(a.set)]), indent=2))


def cmd_agent_stage(a):
    record = _materialize(a)
    manifest = agent.stage_batch(record, a.tasks, a.keys, per_set=a.tasks_per_set, sample_seed=a.sample_seed,
                                 allow_same_company=a.allow_same_company)
    problems = agent.check_leaks(a.tasks, a.keys)
    print(f"Staged {_plural(len(manifest['tasks']), 'task')} in {a.tasks}")
    print(f"Answer mapping in {Path(a.keys) / 'manifest.json'}. Keep that folder away from the agent.")
    if problems:
        print("LEAK CHECK FAILED:")
        for p in problems[:50]:
            print("  " + p)
        sys.exit(1)
    print("Leak check passed.")


def cmd_agent_check(a):
    problems = agent.check_leaks(a.tasks, a.keys)
    if problems:
        for p in problems[:100]:
            print(p)
        sys.exit(1)
    print("Leak check passed.")


def cmd_agent_score(a):
    meta = {k: v for k, v in dict(model=a.model, harness=a.harness, notes=a.notes).items() if v}
    summary = agent.score_batch(a.tasks, a.keys, a.results, a.label, meta)
    _print_summary(a.label, summary)
    print(f"\nScoreboard: {Path(a.results) / a.label / 'SCOREBOARD.md'}")


def cmd_nonce_new(a):
    nonce = splits.new_nonce()
    print(f"nonce:      {nonce}")
    print(f"commitment: {splits.commitment(nonce)}")
    print("Publish only the commitment when the round opens. Keep the nonce secret until every output is frozen.")


def cmd_nonce_verify(a):
    if splits.commitment(a.nonce.strip()) != a.commitment.strip().lower():
        sys.exit("The nonce does not match the commitment.")
    print("The nonce matches the commitment.")


def cmd_agent_prompt(a):
    spec = sets.get(a.set)
    record = splits.materialize("dev", a.data, set_ids=[spec.id], per_set=1)
    company = Path(record["sets"][str(spec.id)]["paths"][0])
    print(agent.render_prompt(spec, company, a.month or spec.scored_months[0]))


def build_parser():
    p = argparse.ArgumentParser(prog="closebench", description="CloseBench: a month-end close benchmark for AI agents "
                                "and close engines, on invented companies with planted errors and answer keys.")
    p.add_argument("--version", action="version", version=f"closebench {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    g = sub.add_parser("generate", help="Generate one company.")
    g.add_argument("--set", required=True, type=int, choices=sorted(sets.SETS))
    g.add_argument("--seed", required=True, type=int)
    g.add_argument("--difficulty", required=True, type=int, choices=range(1, 6))
    g.add_argument("--salt", help="Optional salt for the random stream (test rounds use the nonce).")
    g.add_argument("--out", type=Path, default=DEFAULT_DATA / "custom")
    g.set_defaults(func=cmd_generate)

    s = sub.add_parser("split", help="Generate every company of a split.")
    _split_args(s)
    s.set_defaults(func=cmd_split)

    r = sub.add_parser("run", help="Engine track: run an engine over a split and score it.")
    r.add_argument("--engine", required=True, help="Path to an engine script, a command line, 'baseline' or 'oracle'.")
    r.add_argument("--label", help="Name for the results folder.")
    r.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    r.add_argument("--timeout", type=int, default=900, help="Seconds allowed per company-month.")
    _split_args(r)
    r.set_defaults(func=cmd_run)

    b = sub.add_parser("bench", help="Generate the dev split, score the oracle and the baseline, print the scoreboard.")
    b.add_argument("--data", type=Path, default=DEFAULT_DATA)
    b.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    b.set_defaults(func=cmd_bench, sets=None, per_set=None)

    sc = sub.add_parser("score", help="Score one findings.json against one generated company-month.")
    sc.add_argument("--set", required=True, type=int, choices=sorted(sets.SETS))
    sc.add_argument("--month", required=True, type=Path, help="Path to the generated month folder, for example .../sim-3-d3/2032-05")
    sc.add_argument("--findings", required=True, type=Path)
    sc.set_defaults(func=cmd_score)

    ag = sub.add_parser("agent", help="Agent track: stage tasks, check for leaks, score a batch.")
    asub = ag.add_subparsers(dest="agent_command", required=True)
    st = asub.add_parser("stage", help="Stage clean task folders for an agent.")
    _split_args(st)
    st.add_argument("--tasks", required=True, type=Path, help="New, empty folder for the task folders (hand this to the agent).")
    st.add_argument("--keys", required=True, type=Path, help="Separate folder for the private task manifest.")
    st.add_argument("--tasks-per-set", type=int, help="Tasks per set (default: one per company in the split).")
    st.add_argument("--sample-seed", type=int, default=0, help="Seed for choosing each company's month and the sample.")
    st.add_argument("--allow-same-company", action="store_true",
                    help="Stage every scored month of each company. Later months show corrections to earlier ones, "
                         "so then every task must run in its own sandbox.")
    st.set_defaults(func=cmd_agent_stage)
    ck = asub.add_parser("check", help="Check staged task folders for answer-key leaks.")
    ck.add_argument("--tasks", required=True, type=Path)
    ck.add_argument("--keys", required=True, type=Path)
    ck.set_defaults(func=cmd_agent_check)
    sa = asub.add_parser("score", help="Score every task's output/findings.json.")
    sa.add_argument("--tasks", required=True, type=Path)
    sa.add_argument("--keys", required=True, type=Path)
    sa.add_argument("--label", required=True, help="Run name, for example model-name-2026-12-04.")
    sa.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    sa.add_argument("--model", help="Model identifier, recorded with the score.")
    sa.add_argument("--harness", help="Agent harness or tool setup, recorded with the score.")
    sa.add_argument("--notes", help="Free-text notes recorded with the score.")
    sa.set_defaults(func=cmd_agent_score)
    n = sub.add_parser("nonce", help="Make or check a test-round nonce (commit-reveal).")
    nsub = n.add_subparsers(dest="nonce_command", required=True)
    nn = nsub.add_parser("new", help="Print a fresh 128-bit nonce and its public commitment.")
    nn.set_defaults(func=cmd_nonce_new)
    nv = nsub.add_parser("verify", help="Check a revealed nonce against the published commitment.")
    nv.add_argument("--nonce", required=True)
    nv.add_argument("--commitment", required=True)
    nv.set_defaults(func=cmd_nonce_verify)

    pr = asub.add_parser("prompt", help="Print the agent prompt for a sample dev task of a set.")
    pr.add_argument("--set", required=True, type=int, choices=sorted(sets.SETS))
    pr.add_argument("--month")
    pr.add_argument("--data", type=Path, default=DEFAULT_DATA)
    pr.set_defaults(func=cmd_agent_prompt)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        args.func(args)
    except (ValueError, FileExistsError, FileNotFoundError) as e:
        sys.exit(f"closebench: {e}")
