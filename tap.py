import json
import time
from pathlib import Path

from helpers.extension import Extension


class BenchTap(Extension):
    """Benchmark instrument, installed by bench.py and removed by its teardown: one line per utility-model call."""

    async def execute(self, call_data: dict = {}, response=None, **kwargs):
        system, message = str(call_data.get("system")), str(call_data.get("message"))
        line = {
            "t": time.time(), "phase": Path(__file__).parent.name.rsplit("_", 1)[-1], "call": id(call_data),
            "ctx": self.agent.context.id, "sys": system[:80], "head": message[:200],
            "chars_in": len(system) + len(message), "chars_out": len(str(response or "")),
        }
        if system.startswith("# AutoDream Role"):
            line["full"] = message
        with open("/a0/tmp/bench-tap.jsonl", "a") as stream:
            stream.write(json.dumps(line) + "\n")
