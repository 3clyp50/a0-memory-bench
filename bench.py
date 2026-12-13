#!/usr/bin/env python3
"""Memory benchmark for Agent Zero: plays a scripted project against a live instance and moves the past away between days.

    python bench.py setup              create the benchmark project, fixtures and the utility-call tap (restarts the instance)
    python bench.py run [--until DAY]  play the scenario from where the last run stopped
    python bench.py report             write runs/<run>/report.md
    python bench.py teardown [--purge] remove the tap (restarts the instance); --purge also deletes the project and its chats

Point it at a spare instance, never the one you work in: --container NAME --base URL, or A0_BENCH_CONTAINER and A0_BENCH_URL.
"""
import argparse
import collections
import itertools
import json
import os
import re
import subprocess
import time
from datetime import datetime, timedelta
from pathlib import Path

import requests
import yaml

HERE = Path(__file__).parent
TAP_FILE = "/a0/tmp/bench-tap.jsonl"  # inside the container, written by tap.py
TAP_POINTS = ("util_model_call_before", "util_model_call_after")
QUIET_SECONDS = 6
DAY = 86400
STAMP = r"\d{4}-\d\d-\d\dT[\d:]+"


class Bench:
    def __init__(self, args):
        self.args = args
        self.scenario = yaml.safe_load((HERE / args.scenario).read_text())
        self.project = self.scenario["project"]["name"]
        self.scope = "projects/" + self.project
        self.dir = HERE / "runs" / args.run
        self.dir.mkdir(parents=True, exist_ok=True)
        self.state_file = self.dir / "state.json"
        self.state = json.loads(self.state_file.read_text()) if self.state_file.exists() else {}
        self.timezone = subprocess.run(["timedatectl", "show", "-p", "Timezone", "--value"], capture_output=True, text=True).stdout.strip() or "UTC"
        self.session = None

    # ---- plumbing -------------------------------------------------------------------------------------------------

    def save(self):
        self.state_file.write_text(json.dumps(self.state, indent=1))

    def record(self, **result):
        with open(self.dir / "results.jsonl", "a") as stream:
            stream.write(json.dumps(result, ensure_ascii=False) + "\n")

    def auth(self):
        self.session = requests.Session()
        token = self.session.get(self.args.base + "/api/csrf_token", headers={"Origin": self.args.base}, timeout=30).json()
        if not token.get("ok"):
            raise SystemExit(f"cannot open a session: {token.get('error')}")
        self.session.headers.update({"X-CSRF-Token": token["token"], "Origin": self.args.base, "Connection": "close"})

    def api(self, path, timeout=60, **payload):
        if not self.session:
            self.auth()
        response = self.session.post(self.args.base + "/api/" + path, json=payload, timeout=timeout)
        if response.status_code == 403:
            self.auth()
            response = self.session.post(self.args.base + "/api/" + path, json=payload, timeout=timeout)
        if response.status_code != 200:
            raise SystemExit(f"{path} answered {response.status_code}: {response.text[:400]}")
        return response.json()

    def guest(self, command, **arguments):
        done = subprocess.run(["docker", "exec", "-i", "-w", "/a0", self.args.container, "python", "-", command, json.dumps(arguments)],
                              input=(HERE / "guest.py").read_text(), capture_output=True, text=True)
        if done.returncode:
            raise SystemExit(f"guest {command} failed: {done.stderr[-600:]}")
        return json.loads(done.stdout.strip().splitlines()[-1])

    def restart(self):
        subprocess.run(["docker", "restart", self.args.container], check=True, capture_output=True)
        for _ in range(120):
            try:
                if requests.get(self.args.base + "/", timeout=5).ok:
                    break
            except requests.RequestException:
                pass
            time.sleep(2)
        else:
            raise SystemExit("the instance did not come back after the restart")
        time.sleep(5)
        self.auth()

    def tap(self):
        """Utility-model calls recorded since the last read."""
        offset = self.state.get("tap_offset", 0)
        read = subprocess.run(["docker", "exec", self.args.container, "sh", "-c", f"tail -c +{offset + 1} {TAP_FILE} 2>/dev/null"], capture_output=True)
        lines = read.stdout.splitlines(keepends=True)
        if lines and not lines[-1].endswith(b"\n"):
            lines.pop()
        self.state["tap_offset"] = offset + sum(map(len, lines))
        return [json.loads(line) for line in lines]

    def settle(self, timeout=240):
        """Wait until the background memory work has gone quiet; return the utility calls it made."""
        events, started, last = [], time.time(), time.time()
        while time.time() - started < timeout:
            fresh = self.tap()
            if fresh:
                events += fresh
                last = time.time()
            running = {e["call"] for e in events if e["phase"] == "before"} - {e["call"] for e in events if e["phase"] == "after"}
            if not running and time.time() - last >= QUIET_SECONDS:
                return events, []
            time.sleep(1)
        return events, ["background memory work did not go quiet in time"]

    def logs(self, ctx, since):
        polled = self.api("poll", context=ctx, log_from=since, notifications_from=0, timezone=self.timezone)
        return polled.get("logs") or [], polled.get("log_version", since)

    def text(self, template):
        def weekday(match):
            return (datetime.now() - timedelta(days=self.state["day"] - int(match.group(1)))).strftime("%A").lower()
        template = re.sub(r"\{wd@(\d+)\}", weekday, template)
        return re.sub(r"\{fx:(\w+)\}", lambda m: str(self.state["fixtures"][m.group(1)]), template)

    # ---- setup and teardown ---------------------------------------------------------------------------------------

    def purge(self):
        # A chat that outlives its project turns into a chat of the default scope, where a dream then learns from it.
        mine = {chat["ctx"] for chat in (self.state.get("chats") or {}).values()} | set(self.guest("chats", project=self.project))
        for ctx in mine:
            try:
                self.api("chat_remove", context=ctx)
            except SystemExit:
                pass
        if any(p["name"] == self.project for p in self.api("projects", action="list").get("data", [])):
            if not self.project.endswith("_bench"):
                raise SystemExit("refusing to delete a project that is not a benchmark project")
            self.api("projects", action="delete", name=self.project)

    def setup(self):
        self.purge()
        self.api("projects", action="create", project={**self.scenario["project"], "description": "", "instructions": "", "git_url": ""})
        fixtures = self.guest("fixtures", project=self.project)
        # Dreams run only when the scenario asks for one.
        self.guest("write", project=self.project, path=".a0proj/plugins/autodream/config.json", content=json.dumps({"min_hours": 1000000, "min_sessions": 1000000}))
        if self.args.preset:
            self.guest("write", project=self.project, path=".a0proj/plugins/_model_config/config.json", content=json.dumps({"model_preset": self.args.preset}))
        self.memory_config(self.args.memory)
        self.guest("tap", points=TAP_POINTS, source=(HERE / "tap.py").read_text())
        self.restart()
        for stale in ("results.jsonl", "report.md"):
            (self.dir / stale).unlink(missing_ok=True)
        self.state = {"next": 0, "day": self.scenario["days"][0]["day"], "chats": {}, "seen": {}, "ranges": {}, "tap_offset": 0,
                      "fixtures": fixtures, "episodes_on": True, "preset": self.args.preset, "memory": self.args.memory, "started": datetime.now().isoformat(timespec="seconds")}
        self.save()
        print(f"ready: project {self.project}, fixtures {fixtures}")

    def memory_config(self, config):
        """The project's memory settings: the instance's, with the given changes; none restores the instance's."""
        self.guest("memory_config", project=self.project, changes=config or None)

    def teardown(self):
        if self.args.purge:
            self.purge()
        self.guest("tap", points=TAP_POINTS, source=None)
        self.restart()
        print("tap removed" + (", project and chats deleted" if self.args.purge else ""))

    # ---- the store, before and after ------------------------------------------------------------------------------

    def snapshot(self):
        return self.guest("snapshot", scope=self.scope, chats=[chat["ctx"] for chat in self.state["chats"].values()])

    def digest(self, snap, expect_episode_for=None):
        """Compare the store with what was seen before: new episodes, folds, and anything that breaks the rules."""
        seen, findings, folds = self.state["seen"], [], []
        threads = {chat["ctx"]: chat["thread"] for chat in self.state["chats"].values()}
        now = {e["id"]: e for e in snap["episodes"]}
        days = float(self.scenario.get("detail_days", 10))
        for key, episode in now.items():
            meta = episode["meta"]
            if not meta.get("start") or not meta.get("end") or meta["start"] > meta["end"]:
                findings.append(f"{key}: bad span {meta.get('start')} to {meta.get('end')}")
            if meta.get("level") == 0 and not (meta.get("chat") and isinstance(meta.get("seq"), list) and meta["seq"][0] <= meta["seq"][1]):
                findings.append(f"{key}: episode without chat or sequence range")
            if meta.get("level", 0) > 0 and ("chat" in meta or "seq" in meta):
                findings.append(f"{key}: fold still carries chat or sequence range")
        fresh = [now[key] for key in now if key not in seen]
        gone = [key for key in seen if key not in now and not seen[key].get("gone")]
        new_episodes = [e for e in fresh if e["meta"].get("level") == 0]
        for episode in sorted(new_episodes, key=lambda e: e["meta"]["seq"][0]):
            chat, (first, last) = episode["meta"]["chat"], episode["meta"]["seq"]
            if chat not in threads:
                findings.append(f"{episode['id']}: episode of a chat outside the benchmark ({chat})")
            if episode["meta"]["start"] < (datetime.now() - timedelta(hours=1)).isoformat(timespec="seconds"):
                findings.append(f"{episode['id']}: a new episode reaches back to {episode['meta']['start']}")
            ranges = self.state["ranges"].setdefault(chat, [])
            if ranges and first != ranges[-1][1] + 1:
                findings.append(f"{episode['id']}: chat {chat} jumps from message {ranges[-1][1]} to {first}")
            ranges.append([first, last])
        def split(waiting, pool):
            """Five sources per fold with exactly its span and no record used twice; None when the records do not divide so."""
            if not waiting:
                return []
            meta = waiting[0]["meta"]
            inside = [key for key in pool if seen[key]["level"] == meta["level"] - 1 and meta["start"] <= seen[key]["start"] and seen[key]["end"] <= meta["end"]]
            for five in itertools.combinations(inside, 5):
                if (min(seen[k]["start"] for k in five), max(seen[k]["end"] for k in five)) == (meta["start"], meta["end"]):
                    rest = split(waiting[1:], [key for key in pool if key not in five])
                    if rest is not None:
                        return [list(five)] + rest
            return None

        new_folds = [e for e in fresh if e["meta"].get("level", 0) > 0]
        shares = split(new_folds, gone)
        for position, fold in enumerate(new_folds):
            level = fold["meta"]["level"]
            inside = [key for key in gone if seen[key]["level"] == level - 1 and fold["meta"]["start"] <= seen[key]["start"] and seen[key]["end"] <= fold["meta"]["end"]]
            sources = shares[position] if shares else inside[:5]
            for key in sources:
                gone.remove(key)
                seen[key]["gone"] = True
            if len(sources) != 5:
                findings.append(f"{fold['id']}: fold of level {level} with {len(sources)} sources instead of 5")
            elif (min(seen[k]["start"] for k in sources), max(seen[k]["end"] for k in sources)) != (fold["meta"]["start"], fold["meta"]["end"]):
                findings.append(f"{fold['id']}: fold span differs from its sources")
            age = min((datetime.now() - datetime.fromisoformat(seen[k]["end"])).total_seconds() / DAY for k in sources) if sources else 0
            if sources and age < days * 5 ** (level - 1):
                findings.append(f"{fold['id']}: folded records only {age:.1f} days old at level {level - 1}")
            mix = collections.Counter(thread for key in sources for thread in seen[key]["threads"])
            folds.append({"id": fold["id"], "level": level, "start": fold["meta"]["start"], "end": fold["meta"]["end"], "threads": dict(mix),
                          "youngest_days": round(age, 1), "chars_in": sum(seen[k]["chars"] for k in sources), "chars_out": len(fold["text"]),
                          "text": fold["text"]})
        for key in gone:
            seen[key]["gone"] = True
            findings.append(f"{key}: record of level {seen[key]['level']} disappeared without a fold")
        for episode in fresh:
            meta = episode["meta"]
            mine = next((f["threads"] for f in folds if f["id"] == episode["id"]), None)
            seen[episode["id"]] = {"level": meta.get("level", 0), "start": meta["start"], "end": meta["end"], "chars": len(episode["text"]),
                                   "threads": list(mine) if mine else [threads.get(meta.get("chat"), "?")], "day": self.state["day"]}
        if new_episodes and not folds:
            for level in sorted({e["meta"].get("level", 0) for e in now.values()}):
                cutoff = (datetime.now() - timedelta(days=days * 5 ** level)).isoformat(timespec="seconds")
                due = sum(1 for e in now.values() if e["meta"].get("level", 0) == level and e["meta"]["end"] < cutoff)
                if due >= 5:
                    findings.append(f"a fold was due ({due} records of level {level} past their age) and none happened")
                    break
        deleted = {chat["ctx"] for chat in self.state["chats"].values() if chat.get("deleted")}
        skipped = []
        for chat, marker in snap["markers"].items():
            ranges = self.state["ranges"].get(chat)
            # A marker that moved on without a record: the writer judged the stretch a look back and stored nothing.
            if ranges and self.state["episodes_on"] and chat not in deleted and marker is not None and marker > ranges[-1][1]:
                skipped.append(chat)
                ranges.append([ranges[-1][1] + 1, marker])
            elif ranges and self.state["episodes_on"] and chat not in deleted and marker != ranges[-1][1]:
                findings.append(f"chat {chat}: saved marker {marker}, last recorded message {ranges[-1][1]}")
        if expect_episode_for:
            got = [e for e in new_episodes if e["meta"]["chat"] == expect_episode_for]
            if self.state["episodes_on"] and not got and expect_episode_for not in skipped:
                findings.append("no episode was recorded for this turn")
            if not self.state["episodes_on"] and got:
                findings.append("an episode was recorded while episodes were off")
        return {"episodes": [{"id": e["id"], "seq": e["meta"]["seq"], "start": e["meta"]["start"], "end": e["meta"]["end"],
                              "chars": len(e["text"]), "text": e["text"]} for e in new_episodes],
                "folds": folds, "findings": findings, "areas": snap["areas"], "skipped": bool(skipped),
                "levels": dict(collections.Counter(str(e["meta"].get("level", 0)) for e in now.values()))}

    # ---- steps ----------------------------------------------------------------------------------------------------

    def chat(self, label, thread, project=True):
        if label not in self.state["chats"]:
            created = self.api("chat_create", project_name=self.project if project else "")
            self.state["chats"][label] = {"ctx": created["ctxid"], "thread": thread or label, "project": project}
            if self.state.get("preset"):
                self.api("plugins/_model_config/model_override", context_id=created["ctxid"], action="set_preset", preset_name=self.state["preset"])
        return self.state["chats"][label]["ctx"]

    def turn(self, ctx, text, stop_after=None):
        """One user message, then everything the instance did about it."""
        _, since = self.logs(ctx, 0)
        started, hung = time.time(), []
        if stop_after:
            self.api("message_async", text=text, context=ctx)
            time.sleep(stop_after)
            self.api("stop", context=ctx)
            answer = ""
            time.sleep(3)
        else:
            try:
                answer = self.api("message", timeout=self.args.turn_timeout, text=text, context=ctx).get("message") or ""
            except requests.exceptions.ReadTimeout:
                self.api("stop", context=ctx)
                self.restart()
                answer, hung = "", [f"the turn did not finish in {self.args.turn_timeout} s; it was stopped and the instance restarted"]
        seconds = round(time.time() - started, 1)
        calls, findings = self.settle()
        findings = hung + findings
        logs, _ = self.logs(ctx, since)
        seen = {"recalled_memories": "", "recalled_episodes": "", "recall": [], "loads": [], "load_results": [], "tools": [], "notes": []}
        for log in logs:
            heading, content, kvps = str(log.get("heading") or ""), str(log.get("content") or ""), log.get("kvps") or {}
            if log.get("type") == "util":
                if "found" in heading:
                    seen["recall"].append(heading)
                    seen["recalled_memories"] += str(kvps.get("memories") or "") + "\n"
                    seen["recalled_episodes"] += str(kvps.get("episodes") or "") + "\n"
                elif "pisode" in heading or "emor" in heading:
                    seen["notes"].append(heading)
            if log.get("type") in ("warning", "error"):
                seen["notes"].append(f"{log['type']}: {(heading + ' ' + content)[:200]}")
            if "Searching memories" in heading:
                seen["load_results"].append(content)
            try:
                call = json.loads(content) if content.startswith("{") else {}
            except ValueError:
                call = {}
            if call.get("tool_name"):
                seen["tools"].append(call["tool_name"])
                if call["tool_name"].startswith("memory"):
                    seen["loads"].append(call.get("tool_args"))
        return {"answer": answer, "seconds": seconds, "calls": calls, "findings": findings, **seen}

    def judge(self, probe, result, snap):
        def hit(patterns, where):
            return bool(patterns) and all(re.search(self.text(p), where, re.I | re.S) for p in patterns)
        answer, exact = result["answer"], probe.get("exact") or []
        verdict = "exact" if hit(exact, answer) else "gist" if hit(probe.get("gist"), answer) else "lost"
        fact = self.text(probe.get("fact") or (exact[0] if exact else "$^"))
        sources = [name for name, where in (("recalled memories", result["recalled_memories"]), ("recalled episodes", result["recalled_episodes"]),
                                           ("load", "\n".join(result["load_results"]))) if re.search(fact, where, re.I | re.S)]
        return {"verdict": verdict, "invented": [p for p in probe.get("must_not") or [] if re.search(self.text(p), answer, re.I | re.S)],
                "sources": sources, "loaded_episodes": any("area: episodes" in r for r in result["load_results"]),
                "fact_in_store_levels": sorted({e["meta"].get("level", 0) for e in snap["episodes"] if re.search(fact, e["text"], re.I | re.S)})}

    def dream(self):
        self.tap()
        try:
            asked = self.api("plugins/autodream/dream", project_name=self.project, agent_profile="")
        except SystemExit as error:  # the AutoDream plugin is optional
            return {"started": False, "error": str(error)[:200]}
        if not asked.get("running"):
            return {"started": False, "pending_sessions": asked.get("pending_sessions")}
        started = time.time()
        while time.time() - started < 900 and self.api("plugins/autodream/stats", project_name=self.project, agent_profile="").get("running"):
            time.sleep(5)
        calls, _ = self.settle()
        prompt = next((e["full"] for e in calls if e.get("full")), "")
        chats = {}
        for label, chat in self.state["chats"].items():
            sent = re.search(r'"context_id": "%s".*?"transcript": "(.{0,80})' % re.escape(chat["ctx"]), prompt, re.S)
            if sent:
                chats[label] = {"from_episodes": bool(re.match(STAMP, sent.group(1))), "starts": sent.group(1)}
        return {"started": True, "seconds": round(time.time() - started), "chats": chats, "calls": calls,
                "summary_calls": sum(1 for e in calls if e["phase"] == "before" and kind(e) == "summary:other")}

    def run(self):
        steps = [(day["day"], step) for day in self.scenario["days"] for step in day["steps"]]
        while self.state["next"] < len(steps):
            day, step = steps[self.state["next"]]
            if self.args.until is not None and day > self.args.until:
                break
            if day > self.state["day"]:
                # A night passes: the instance starts fresh, which also keeps the run under the sandbox shell limit.
                self.restart()
                moved = self.guest("shift", scope=self.scope, seconds=(day - self.state["day"]) * DAY)
                for known in self.state["seen"].values():
                    for field in ("start", "end"):
                        known[field] = (datetime.fromisoformat(known[field]) - timedelta(days=day - self.state["day"])).isoformat(timespec="seconds")
                self.record(day=day, kind="shift", days=day - self.state["day"], records=moved["shifted"])
                print(f"--- day {day}: the past moved {day - self.state['day']} days away ({moved['shifted']} records)")
                self.state["day"] = day
                self.save()
            base = {"day": day, "index": self.state["next"]}
            if "say" in step or "probe" in step:
                probe = self.scenario["probes"][step["probe"]] if "probe" in step else None
                label = step.get("chat") or f"probe {step['probe']} day {day}"
                ctx = self.chat(label, step.get("thread") or ("probe" if probe else None), project=not (probe or {}).get("outside"))
                text = self.text(probe["ask"] if probe else step["say"]).strip()
                result = self.turn(ctx, text, step.get("stop_after"))
                snap = self.snapshot()
                looked_back = any(str(note).startswith("No episode") for note in result.get("notes") or [])
                store = self.digest(snap, expect_episode_for=ctx if self.state["chats"][label]["project"] and not step.get("stop_after") and result["answer"] and not looked_back else None)
                store["skipped"] = looked_back
                extra = {"probe": step["probe"], **self.judge(probe, result, snap)} if probe else {}
                findings = result.pop("findings") + store.pop("findings")
                self.record(**base, kind="probe" if probe else "say", chat=label, thread=self.state["chats"][label]["thread"], said=text,
                            episodes_on=self.state["episodes_on"], stopped=bool(step.get("stop_after")), findings=findings, **result, **store, **extra)
                shown = f"{extra['verdict']:5} via {extra['sources'] or '-'}" if probe else f"{len(store['episodes'])} episode(s), {len(store['folds'])} fold(s)"
                print(f"day {day:2} {label[:28]:28} {result['seconds']:6}s  {shown}  {'; '.join(findings)}")
            elif "restart" in step:
                self.restart()
                self.record(**base, kind="restart")
                print(f"day {day:2} instance restarted")
            elif "config" in step:
                config = step["config"]
                self.memory_config({**(self.state.get("memory") or {}), **(config or {})})
                self.state["episodes_on"] = (config or {}).get("memory_episodes_enabled", True)
                if not self.state["episodes_on"]:
                    self.state["ranges"] = {}  # what happens while episodes are off is skipped, so sequences may jump
                self.record(**base, kind="config", config=config)
                print(f"day {day:2} memory settings for the project: {config or 'back to the instance settings'}")
            elif "delete_chat" in step:
                self.api("chat_remove", context=self.state["chats"][step["delete_chat"]]["ctx"])
                self.state["chats"][step["delete_chat"]]["deleted"] = True
                self.record(**base, kind="delete_chat", chat=step["delete_chat"])
                print(f"day {day:2} chat {step['delete_chat']} deleted")
            elif "dream" in step:
                result = self.dream()
                snap = self.snapshot()
                self.record(**base, kind="dream", **result, **self.digest(snap))
                print(f"day {day:2} dream: {json.dumps({k: v for k, v in result.items() if k != 'calls'})[:300]}")
            self.state["next"] += 1
            self.save()
        print("scenario complete" if self.state["next"] >= len(steps) else f"stopped before day {steps[self.state['next']][0]}")

    # ---- report ---------------------------------------------------------------------------------------------------

    def report(self):
        results = [json.loads(line) for line in open(self.dir / "results.jsonl")]
        turns = [r for r in results if r["kind"] in ("say", "probe")]
        probes = [r for r in results if r["kind"] == "probe"]
        out = [f"# Episodic memory benchmark: run `{self.args.run}`" + (f", model preset {self.state['preset']}" if self.state.get("preset") else ""), "",
               f"Started {self.state.get('started')}. {len(turns)} turns ({len(probes)} probes) over simulated days "
               f"{results[0]['day']} to {results[-1]['day']}.", ""]

        out += ["## Probes", "", "| Day | Probe | Verdict | Invented | Fact came from | Read episodes with `load` | Fact in store at level |", "| --- | --- | --- | --- | --- | --- | --- |"]
        for r in probes:
            out.append(f"| {r['day']} | {r['probe']} | {r['verdict']} | {'yes' if r['invented'] else ''} | {', '.join(r['sources']) or 'nothing recalled'} | "
                       f"{'yes' if r['loaded_episodes'] else ''} | {', '.join(map(str, r['fact_in_store_levels'])) or 'not in any episode'} |")
        score = collections.Counter(r["verdict"] for r in probes)
        out += ["", f"Totals: {dict(score)}; invented in {sum(1 for r in probes if r['invented'])} answers.", ""]

        repeated = collections.defaultdict(list)
        for r in probes:
            repeated[r["probe"]].append(r)
        days = sorted({r["day"] for r in probes})
        out += ["## Survival of the same fact over time", "", "| Probe | " + " | ".join(f"day {d}" for d in days) + " |", "| --- |" + " --- |" * len(days)]
        for name, asked in repeated.items():
            if len(asked) > 1:
                cells = {r["day"]: f"{r['verdict']} (level {','.join(map(str, r['fact_in_store_levels'])) or 'none'})" for r in asked}
                out.append(f"| {name} | " + " | ".join(cells.get(d, "") for d in days) + " |")

        folds = [(r["day"], f) for r in results for f in r.get("folds", [])]
        today = datetime.fromisoformat(self.state["started"]).date()
        out += ["", "## Folds", "", "| Day | To level | Covers simulated days | Subjects of the five sources | Youngest source (days) | Characters in to out |", "| --- | --- | --- | --- | --- | --- |"]
        for day, f in folds:
            first, last = (day - (today - datetime.fromisoformat(f[edge]).date()).days for edge in ("start", "end"))
            out.append(f"| {day} | {f['level']} | {first} to {last} | {f['threads']} | {f['youngest_days']} | {f['chars_in']} to {f['chars_out']} |")

        out += ["", "## Findings", ""]
        found = [(r["day"], r.get("chat") or r["kind"], f) for r in results for f in r.get("findings", [])]
        out += [f"- day {day}, {where}: {finding}" for day, where, finding in found] or ["- none"]
        out += [f"- day {r['day']}, {r.get('chat')}: note from the driver: {r['driver_note']}" for r in results if r.get("driver_note")]

        out += ["", "## Utility-model calls per turn", "", "| Episodes | Turns | Calls per turn | By kind (calls per turn) | Characters in per turn | Characters out per turn |", "| --- | --- | --- | --- | --- | --- |"]
        for on in (True, False):
            group = [r for r in turns if r["episodes_on"] == on and r["kind"] == "say" and not r["stopped"]]
            if group:
                before = [e for r in group for e in r["calls"] if e["phase"] == "before"]
                after = [e for r in group for e in r["calls"] if e["phase"] == "after"]
                kinds = collections.Counter(kind(e) for e in before)
                out.append(f"| {'on' if on else 'off'} | {len(group)} | {len(before) / len(group):.2f} | "
                           f"{', '.join(f'{k} {v / len(group):.2f}' for k, v in kinds.most_common())} | "
                           f"{sum(e['chars_in'] for e in before) // len(group)} | {sum(e['chars_out'] for e in after) // len(group)} |")

        recalls = [r for r in turns if r["kind"] == "say" and r["recall"]]
        with_episodes = [r for r in recalls if r["recalled_episodes"].strip()]
        out += ["", "## Ambient recall on work turns", "",
                f"Auto-recall ran on {len(recalls)} work turns and brought episodes into {len(with_episodes)} of them.", ""]
        out += [f"- day {r['day']}, `{r['chat']}`: {'; '.join(r['recall'])}" for r in with_episodes]

        sizes = sorted(e["chars"] for r in turns for e in r["episodes"])
        looked_back = [r for r in turns if r.get("skipped") and not r["episodes"]]
        skipped = collections.Counter(r["kind"] for r in looked_back)
        out += ["", "## Episodes recorded", "",
                f"{len(sizes)} episodes" + (f", median {sizes[len(sizes) // 2]} characters" if sizes else "") + ". "
                f"Turns that stored none because they only looked back: {skipped['probe']} probes, {skipped['say']} work turns.", ""]
        out += [f"- day {r['day']}, `{r['chat']}`: {r['said'][:100]}" for r in looked_back if r["kind"] == "say"]

        out += ["", "## Store over time", "", "| Day | Records per area | Episode records per level |", "| --- | --- | --- |"]
        for day in sorted({r["day"] for r in results if r.get("areas")}):
            last = [r for r in results if r["day"] == day and r.get("areas")][-1]
            out.append(f"| {day} | {last['areas']} | {last['levels']} |")

        for r in results:
            if r["kind"] == "dream" and r.get("started"):
                out += ["", f"## Dream on day {r['day']}", "", f"Started: {r.get('started')}; summary calls for whole chats: {r.get('summary_calls')}.", ""]
                out += [f"- chat `{label}`: {'read from its episodes' if c['from_episodes'] else 'read as transcript'} (`{c['starts'][:50]}`)" for label, c in (r.get("chats") or {}).items()]
        (self.dir / "report.md").write_text("\n".join(out) + "\n")
        print(self.dir / "report.md")


def kind(event):
    system, body = event["sys"], event["head"].split("\n", 1)[-1].lstrip()
    if system.startswith("# AutoDream"):
        return "autodream"
    if "diary of an AI agent" in system:
        return "fold" if "older diary entries" in system else "episode"
    if "summarization assistant" in system:
        return "fold" if re.match(STAMP + " to ", body) else "episode" if re.match(r"(user|assistant): ", body) else "summary:other"
    for marker, name in (("chat naming", "chat name"), ("Assistant's job", "memorize"), ("Keyword Extraction", "consolidation keywords"),
                         ("Consolidation Analysis", "consolidation"), ("AI's job", "recall query")):
        if marker in system:
            return name
    return system.splitlines()[0].strip("# ")[:40]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["setup", "run", "report", "teardown"])
    parser.add_argument("--run", default="main", help="name of the run; results go to runs/<name>/")
    parser.add_argument("--scenario", default="scenario.yaml")
    parser.add_argument("--until", type=int, help="stop after this simulated day")
    parser.add_argument("--purge", action="store_true")
    parser.add_argument("--preset", help="with setup: the model preset every chat of the run uses")
    parser.add_argument("--memory", type=json.loads, default={}, help='with setup: memory settings the whole run uses, as JSON, e.g. \'{"memory_recall_enabled": false}\'')
    parser.add_argument("--turn-timeout", type=int, default=600, help="seconds a turn may take before it is stopped; slow models need more")
    parser.add_argument("--container", default=os.environ.get("A0_BENCH_CONTAINER"), help="Docker container of the spare instance (or A0_BENCH_CONTAINER)")
    parser.add_argument("--base", default=os.environ.get("A0_BENCH_URL"), help="its Web UI address, e.g. http://localhost:50080 (or A0_BENCH_URL)")
    arguments = parser.parse_args()
    if arguments.command != "report" and not (arguments.container and arguments.base):
        parser.error("name the spare instance: --container NAME --base URL, or A0_BENCH_CONTAINER and A0_BENCH_URL")
    arguments.base = (arguments.base or "").rstrip("/")
    bench = Bench(arguments)
    getattr(bench, arguments.command)()
    bench.save()
