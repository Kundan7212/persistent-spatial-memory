"""`psm all` goes from nothing to a results table; `psm replay --small` checks an install."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import yaml

from psm.eval.cases import disagreements, failures
from psm.eval.make_queries import make_queries
from psm.eval.report import judge_run, write_report
from psm.explain import evidence_sheet
from psm.io import folder_hash, read_jsonl, read_room
from psm.overturn import replay as replay_overturn
from psm.runner import answer_one, cited_too_late, load_questions, run_room, summary
from psm.schema import Answer, Question, parse_question
from psm.serve import server
from psm.store import AsOfStore
from psm.synthetic.generate import generate
from psm.systems import Settings
from psm.threerscan import adapt

FREEZE = "freeze-v3"
SMALL = Path("data_small")
OVERTURNED = SMALL / "overturned"
WORKERS = 4


def read_config(path: Path) -> dict[str, Any]:
    """Fitted values are copied into the config, so the recorded hash covers them."""
    config: dict[str, Any] = yaml.safe_load(path.read_text())
    memory = config.get("memory", {})
    if isinstance(memory.get("weights"), str):
        memory["weights"] = json.loads(Path(memory["weights"]).read_text())
    if isinstance(config.get("decision"), str):
        config["decision"] = json.loads(Path(config["decision"]).read_text())
    return config


def settings_of(config: dict[str, Any]) -> Settings:
    own = {name: config.get(name, {}) for name in ("memory", "rivals", "decision")}
    return Settings(**config["matching"], **own)


def _git(*args: str) -> str:
    try:
        return subprocess.run(
            ["git", *args], capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unavailable"


def _room_job(
    job: tuple[Path, list[Question], list[str], Settings],
) -> tuple[dict[str, list[Answer]], dict[str, float], list[str]]:
    folder, questions, names, settings = job
    answers, cost = run_room(folder, questions, names, settings)
    log, _ = read_room(folder)
    late = [x for name in names for x in cited_too_late(log, questions, answers[name])]
    return answers, cost, late


def run(config: dict[str, Any], data: Path, out: Path, workers: int = WORKERS) -> None:
    """Answer every query with every system and save one line per answer."""
    names, settings = config["systems"], settings_of(config)
    rooms = load_questions(data / "queries.jsonl")
    jobs = [(data / "obs" / room, qs, names, settings) for room, qs in rooms.items()]
    start = time.perf_counter()
    if workers <= 1 or len(jobs) == 1:
        done = [_room_job(j) for j in jobs]
    else:
        with ProcessPoolExecutor(min(workers, len(jobs))) as pool:
            done = list(pool.map(_room_job, jobs))
    seconds = time.perf_counter() - start
    late = [x for _, _, found in done for x in found]
    if late:
        raise SystemExit(f"FAILED: answers cite frames from the future: {late[:5]}")
    out.mkdir(parents=True, exist_ok=True)
    for name in names:
        lines = [a.record() + "\n" for answers, _, _ in done for a in answers[name]]
        (out / f"predictions_{name}.jsonl").write_text("".join(lines), newline="\n")
    count = sum(map(len, rooms.values()))
    text = json.dumps(config, sort_keys=True)
    info = {
        "config": config,
        "config_sha256": hashlib.sha256(text.encode()).hexdigest(),
        "observations_sha256": folder_hash(data / "obs"),
        "queries_sha256": hashlib.sha256((data / "queries.jsonl").read_bytes()).hexdigest(),
        "commit": _git("rev-parse", "HEAD"),
        "uncommitted_changes": bool(_git("status", "--porcelain", "--", "src", "configs")),
        "queries": count,
        "wall_seconds": round(seconds, 1),
        "workers": workers,
        "cost": summary([c for _, c, _ in done], names, count),
        "python": platform.python_version(),
        "platform": platform.platform(),
    }
    (out / "run.json").write_text(json.dumps(info, indent=1) + "\n", newline="\n")
    print(
        f"{count} queries x {len(names)} systems in {seconds:.1f}s; no answer cites a later frame"
    )


def replay_small() -> None:
    """Rerun the committed clip and compare every answer and table with the committed ones."""
    config = read_config(SMALL / "config.yaml")
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        run(config, SMALL, out, workers=1)
        write_report(SMALL, out, config["scoring"])
        for name in [f"predictions_{s}.jsonl" for s in config["systems"]] + ["table.md"]:
            if (out / name).read_text() != (SMALL / "expected" / name).read_text():
                raise SystemExit(f"FAILED: {name} differs from {SMALL / 'expected' / name}")
        print((out / "table.md").read_text())
    print("replay matches the committed answers and table exactly")


def explain(data: Path, run_dir: Path, query_id: str, out: Path) -> None:
    """Replay one query from nothing with every system, and draw its evidence."""
    info = json.loads((run_dir / "run.json").read_text())
    question = next(
        (
            q
            for qs in load_questions(data / "queries.jsonl").values()
            for q in qs
            if q.query_id == query_id
        ),
        None,
    )
    if question is None:
        raise SystemExit(f"no query {query_id} in {data}")
    log, _ = read_room(data / "obs" / question.room)
    view = AsOfStore(log).view(question.t)
    print(
        f"{query_id}: {question.type} at t={question.t:g}, {len(view.frames)} frames seen by then"
    )
    print(f"  A = {question.box_a}\n  B = {question.box_b}")
    for name in info["config"]["systems"]:
        answer = answer_one(name, log, question, settings_of(info["config"]))
        saved = next(
            r
            for r in read_jsonl(run_dir / f"predictions_{name}.jsonl")
            if r["query_id"] == query_id
        )
        same = json.loads(answer.record()) == saved
        print(f"  {name}: {answer.value}  confidence {answer.confidence:.2f}  ({answer.reason})")
        print(f"    best guess {answer.guess}; evidence {list(answer.evidence)}")
        print(f"    location status {answer.location_status}; equals the saved answer: {same}")
        picture = out / f"{query_id}_{name}.png"
        evidence_sheet(view, question, answer, picture)
        print(f"    frames drawn in {picture}")
        if not same:
            raise SystemExit("FAILED: replayed answer differs from the saved one")


def show_cases(config: dict[str, Any], data: Path, run_dir: Path, out: Path, kind: str) -> None:
    """List disagreements with `single_hypothesis`, or failures of `ours`, and draw the first."""
    judged = judge_run(data, run_dir, config["scoring"])
    saved = {
        n: {a["query_id"]: a for a in read_jsonl(run_dir / f"predictions_{n}.jsonl")}
        for n in ("ours", "single_hypothesis")
    }
    ours, other = judged["ours"], judged["single_hypothesis"]
    if kind == "disagreements":
        found = disagreements(ours, other, saved["ours"], saved["single_hypothesis"])
    else:
        found = failures(ours, saved["ours"])
    records = {q["query_id"]: q for q in read_jsonl(data / "queries.jsonl")}
    labels = {x["query_id"]: x for x in read_jsonl(data / "truth" / "labels.jsonl")}
    for name, rows in found.items():
        print(f"\n## {name}: {len(rows)}")
        if not rows:
            print("none")
            continue
        i = rows[0].query_id
        question, label = parse_question(records[i]), labels[i]
        print(f"{i}: {question.type} at t={question.t:g}, cases {records[i]['case_tags']}")
        print(f"  A = {question.box_a}\n  B = {question.box_b}")
        why = label["reason"] or "yes"
        print(f"  truth {label['truth']}; answerable: {why}")
        for system, answers in saved.items():
            a = answers[i]
            print(f"  {system}: {a['value']}  confidence {a['confidence']:.2f}  ({a['reason']})")
            print(f"    best guess {a['guess']}; evidence {a['evidence']}")
        a = saved["ours"][i]
        answer = Answer(**{**a, "evidence": tuple(a["evidence"])})
        view = AsOfStore(read_room(data / "obs" / question.room)[0]).view(question.t)
        picture = out / f"{kind}_{name.replace(' ', '_')}_{i}.png"
        evidence_sheet(view, question, answer, picture)
        print(f"  frames drawn in {picture}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="psm", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name, text in (
        ("generate", "film synthetic rooms, or convert 3RScan rooms"),
        ("make-queries", "draw queries and labels"),
        ("run", "answer every query"),
        ("score", "judge saved answers and write tables"),
        ("disagreements", "where our method and its single-hypothesis version differ"),
        ("failures", "wrong answers and needless unknowns of our method, by kind"),
        ("all", "generate, make-queries, run and score"),
    ):
        p = sub.add_parser(name, help=text)
        p.add_argument("--config", type=Path, required=True)
        p.add_argument("--data", type=Path, required=True)
        if name in ("run", "score", "all"):
            p.add_argument("--out", type=Path, required=True)
        if name in ("disagreements", "failures"):
            p.add_argument("--run", type=Path, required=True)
            p.add_argument("--out", type=Path, default=Path("runs/explain"))
    p = sub.add_parser("replay", help="rerun the small committed clip on CPU and compare")
    p.add_argument("--small", action="store_true", required=True)
    p = sub.add_parser("overturn", help="replay a clip in which new frames overturn a match")
    p.add_argument("--config", type=Path, default=OVERTURNED / "config.yaml")
    p.add_argument("--data", type=Path, default=OVERTURNED)
    p.add_argument("--out", type=Path, default=Path("runs/explain"))
    p = sub.add_parser("explain", help="replay one query and draw its evidence frames")
    p.add_argument("query_id")
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--run", type=Path, required=True)
    p.add_argument("--out", type=Path, default=Path("runs/explain"))
    p = sub.add_parser("serve", help="answer questions over HTTP, with a page to click on")
    p.add_argument("--config", type=Path, default=SMALL / "config.yaml")
    p.add_argument("--data", type=Path, default=SMALL)
    p.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)

    if args.command == "replay":
        return replay_small()
    if args.command == "overturn":
        for line in replay_overturn(args.data, settings_of(read_config(args.config)), args.out):
            print(line)
        return None
    if args.command == "explain":
        return explain(args.data, args.run, args.query_id, args.out)
    config = read_config(args.config)
    if args.command == "serve":
        with server(args.data, settings_of(config), args.port) as http:
            print(f"open http://127.0.0.1:{http.server_port}/  (Ctrl+C stops it)", flush=True)
            try:
                http.serve_forever()
            except KeyboardInterrupt:
                return None
    if args.command in ("disagreements", "failures"):
        return show_cases(config, args.data, args.run, args.out, args.command)
    if args.command in ("generate", "all"):
        d = config["data"]
        if d["split"].startswith("heldout") and not _git("tag", "--list", FREEZE):
            sys.exit(f"held-out rooms cannot be prepared before the tag {FREEZE} exists")
        if (args.data / "obs").exists():
            sys.exit(f"{args.data} already holds data; choose another folder")
        if d.get("source") == "3rscan":
            lines = adapt(args.data, d, WORKERS)
        else:
            lines = generate(args.data, d["split"], d["rooms"], d["scene"], d["seed"], WORKERS)
        print("\n".join(lines))
    if args.command in ("make-queries", "all"):
        found = make_queries(
            args.data, config["queries"]["per_type_per_room"], config["queries"]["seed"], WORKERS
        )
        print(f"{len(found)} queries, {sum(not q['supported'] for q in found)} unanswerable")
    if args.command in ("run", "all"):
        run(config, args.data, args.out)
    if args.command in ("score", "all"):
        write_report(args.data, args.out, config["scoring"])
        print((args.out / "table.md").read_text())
    return None


if __name__ == "__main__":
    main()
