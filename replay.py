#!/usr/bin/env python3
"""Replay the stretches a run recorded as episodes through the utility model with other prompts; nothing is stored.

    python replay.py RUN OUT.jsonl --system FILE --message FILE [--only say|probe] [--limit N] [--preset NAME]

Needs the temporary bench_replay plugin in the instance (usr/plugins/bench_replay).
"""
import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import bench

parser = argparse.ArgumentParser()
parser.add_argument("run")
parser.add_argument("out")
parser.add_argument("--system")
parser.add_argument("--message")
parser.add_argument("--only")
parser.add_argument("--limit", type=int)
parser.add_argument("--preset", help="model preset to replay with; the chats get the run's own preset back afterwards")
parser.add_argument("--base", default=os.environ.get("A0_BENCH_URL"), help="Web UI address of the spare instance (or A0_BENCH_URL)")
args = parser.parse_args()
if not args.base:
    parser.error("name the spare instance: --base URL or A0_BENCH_URL")

run = bench.HERE / "runs" / args.run
state = json.loads((run / "state.json").read_text())
ctx = {label: chat["ctx"] for label, chat in state["chats"].items()}
rows = [json.loads(line) for line in open(run / "results.jsonl")]
jobs = [(row, episode) for row in rows if row["kind"] in ("say", "probe") and (not args.only or row["kind"] == args.only)
        for episode in row.get("episodes", [])][:args.limit]
client = bench.Bench(argparse.Namespace(scenario="scenario.yaml", run=args.run, base=args.base, container=""))
system = Path(args.system).read_text() if args.system else ""
message = Path(args.message).read_text() if args.message else ""


def replay(job):
    row, episode = job
    try:
        answer = client.api("plugins/bench_replay/replay", timeout=300, context=ctx[row["chat"]], first=episode["seq"][0],
                            last=episode["seq"][1], system=system, message=message)
    except SystemExit:  # the chat was deleted during the run
        return None
    return {"day": row["day"], "kind": row["kind"], "chat": row["chat"], "seq": episode["seq"], "was": episode["text"], **answer}


def preset(name):
    for chat in {ctx[row["chat"]] for row, _ in jobs}:
        try:
            client.api("plugins/_model_config/model_override", context_id=chat, action="set_preset", preset_name=name)
        except SystemExit:
            pass


client.auth()
if args.preset:
    preset(args.preset)
try:
    with ThreadPoolExecutor(4) as pool, open(args.out, "w") as out:
        for result in filter(None, pool.map(replay, jobs)):
            out.write(json.dumps(result, ensure_ascii=False) + "\n")
            print(result["day"], result["kind"], result["seq"], result["chars_in"], len(result.get("text", "")), flush=True)
finally:
    if args.preset and state.get("preset"):
        preset(state["preset"])
