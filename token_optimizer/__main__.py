import argparse
import json
import os
import sqlite3
import sys
from .memory import Memory, select, compact
from .client import turn


def demo():
    entries = {"goal.report":"Weekly serviceability report", "decisions.database":"PostgreSQL",
               "constraints.delivery":"Friday CSV","facts.archive":"Preserve Parquet snapshots"}
    transcript, replay, bounded = [["Initial project state", dict(entries)]], 0, 0
    for n in range(20):
        q = "Change the database to SQLite." if n == 7 else f"Review validation rule {n} for this week's report."
        replay += len(compact(dict(history=transcript, latest_user_message=q)))
        bounded += len(compact(dict(memory=select(entries,q), latest_user_message=q)))
        if n == 7:
            entries["decisions.database"] = "SQLite"
        transcript.append([q, f"Rule {n} reviewed. Keep delivery on Friday as CSV. Database: {entries['decisions.database']}."])
    return dict(turns=20, replay_payload_chars=replay, bounded_payload_chars=bounded,
                final_state=entries, note="Synthetic input characters only. Excludes instructions, outputs and provider overhead.")


def run():
    p = argparse.ArgumentParser(prog="token-optimizer")
    p.add_argument("-p", "--project", default="default")
    p.add_argument("--home", default=os.getenv("TOKEN_OPTIMIZER_HOME","~/.token-optimizer"))
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("show","patch","stats","demo"):
        sub.add_parser(name)
    for name in ("remember","forget"):
        s = sub.add_parser(name)
        s.add_argument("key")
        if name == "remember":
            s.add_argument("value")
    for name in ("ask","preview"):
        s = sub.add_parser(name)
        s.add_argument("question")
        s.add_argument("--budget", type=int, default=2400)
        s.add_argument("--include", action="append", default=[])
        if name == "ask":
            s.add_argument("--provider", choices=["anthropic","openai"],default="anthropic")
            s.add_argument("--model", required=True)
            s.add_argument("--apply", action="store_true",help="auto-apply validated model changes")
    a = p.parse_args()
    if a.cmd == "demo":
        return demo()
    store = Memory(a.home, a.project)
    rev, entries = store.read()
    if a.cmd == "show":
        return dict(revision=rev, entries=entries)
    if a.cmd == "stats":
        return store.stats()
    if a.cmd == "patch":
        obj = json.load(sys.stdin)
        if not isinstance(obj,dict) or set(obj) != {"base","set","remove"}:
            raise ValueError("expected base, set and remove")
        return dict(revision=store.patch(obj["base"],obj["set"],obj["remove"]))
    if a.cmd == "remember":
        return dict(revision=store.patch(rev,{a.key:a.value},[]))
    if a.cmd == "forget":
        return dict(revision=store.patch(rev,{},[a.key]))
    if a.cmd == "preview":
        ctx = select(entries, a.question,a.budget,a.include)
        return dict(memory=ctx,memory_chars=len(compact(ctx)),latest_user_message=a.question)
    return turn(store,a.question,a.provider,a.model,a.budget,a.include,a.apply)


def main():
    try:
        print(json.dumps(run(),indent=2,ensure_ascii=False))
    except (ValueError, OSError, sqlite3.Error, KeyError, IndexError, TypeError) as exc:
        sys.exit(f"Error: {exc}")


if __name__ == "__main__":
    main()
