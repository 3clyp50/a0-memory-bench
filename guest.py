"""Runs inside the Agent Zero container, fed on stdin by bench.py: python - <command> '<json args>'.

Reads and edits only the benchmark's own project and memory scope, plus read-only chat markers, and installs or
removes the call counter (tap.py).
"""
import collections
import csv
import io
import json
import random
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path

USR = Path("/a0/usr")
TAP_FILE = Path("/a0/tmp/bench-tap.jsonl")
SHIFTED = ("start", "end", "timestamp")


def store(scope):
    folder = USR / "projects" / scope[9:] / ".a0proj" / "memory" if scope.startswith("projects/") else USR / "memory" / scope
    return folder / "memory.sqlite3"


def project_dir(name):
    if not name.endswith("_bench"):
        raise SystemExit("refusing to touch a project that is not a benchmark project")
    return USR / "projects" / name


def snapshot(scope, chats=()):
    """Every episode record, the record count per area, and each chat's persisted episode marker."""
    out = {"areas": {}, "episodes": [], "markers": {}}
    if store(scope).exists():
        conn = sqlite3.connect(f"file:{store(scope)}?mode=ro", uri=True)
        areas = collections.Counter()
        for key, text, raw in conn.execute("SELECT id, text, metadata FROM docs"):
            meta = json.loads(raw)
            areas[str(meta.get("area"))] += 1
            if meta.get("area") == "episodes":
                out["episodes"].append({"id": key, "text": text, "meta": meta})
        out["areas"] = dict(areas)
    for chat in chats:
        try:
            data = json.loads((USR / "chats" / chat / "chat.json").read_text())
            out["markers"][chat] = next((a["data"].get("episode_seq") for a in data.get("agents", []) if "episode_seq" in (a.get("data") or {})), None)
        except OSError:
            out["markers"][chat] = "no chat file"
    return out


def shift(scope, seconds):
    """The time machine: move every stored moment of the scope into the past. Metadata only, so the index stays valid."""
    if not store(scope).exists():
        return {"shifted": 0}
    delta, shifted = timedelta(seconds=seconds), 0
    conn = sqlite3.connect(store(scope), timeout=30)
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        for key, raw in conn.execute("SELECT id, metadata FROM docs").fetchall():
            meta, changed = json.loads(raw), False
            for field in SHIFTED:
                try:
                    moment = datetime.fromisoformat(meta[field])
                except (KeyError, TypeError, ValueError):
                    continue
                meta[field], changed = (moment - delta).isoformat(timespec="seconds"), True
            if changed:
                conn.execute("UPDATE docs SET metadata=? WHERE id=?", (json.dumps(meta), key))
                shifted += 1
    return {"shifted": shifted}


def write(project, path, content):
    """Write or (content None) remove a file inside the benchmark project."""
    target = (project_dir(project) / path).resolve()
    if project_dir(project).resolve() not in target.parents:
        raise SystemExit("path escapes the benchmark project")
    if content is None:
        target.unlink(missing_ok=True)
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
    return {"path": str(target)}


def memory_config(project, changes):
    """The project's memory settings: the instance's, with the given changes; none restores the instance's."""
    if not changes:
        return write(project, ".a0proj/plugins/_memory/config.json", None)
    saved = USR / "plugins" / "_memory" / "config.json"
    if saved.exists():
        base = json.loads(saved.read_text())
    else:
        import yaml
        base = yaml.safe_load(Path("/a0/plugins/_memory/default_config.yaml").read_text())
    # A saved plugin config replaces the defaults entirely, so the project file carries every setting.
    return write(project, ".a0proj/plugins/_memory/config.json", json.dumps({**base, **changes}))


def tap(points, source):
    """Install the utility-call counter with an empty log, or with no source remove both."""
    for point in points:
        folder = USR / "extensions" / "python" / point
        if source:
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "_99_bench_tap.py").write_text(source)
            continue
        (folder / "_99_bench_tap.py").unlink(missing_ok=True)
        for empty in (folder, folder.parent, folder.parent.parent):
            try:
                empty.rmdir()
            except OSError:
                break
    if source:
        TAP_FILE.parent.mkdir(parents=True, exist_ok=True)
        TAP_FILE.write_text("")
    else:
        TAP_FILE.unlink(missing_ok=True)
    return {"installed": bool(source)}


CUSTOMERS = ["Caffè Roma", "Bar Centrale", "Trattoria Da Pinù", "Hotel Miralago", "Enoteca Bottà", "Mensa San Niccolò", "Gelateria Più"]
PRODUCTS = [("Pane casereccio", "bread", 3.20), ("Rosette", "bread", 0.45), ("Focaccia", "bread", 2.80), ("Cornetto alla crema", "pastry", 1.30),
            ("Crostata", "pastry", 14.00), ("Bignè", "pastry", 0.90), ("Caffè in grani 1kg", "drinks", 19.50), ("Succo di pera", "drinks", 2.10)]
ROWS = {1: 214, 2: 198, 3: 231, 4: 207, 5: 226, 6: 219}


def fixtures(project):
    """Six monthly exports from the bakery's old till (cp1252, semicolons, decimal commas) and one from the new till."""
    rng, data = random.Random(1962), project_dir(project) / "data"
    data.mkdir(parents=True, exist_ok=True)
    for month, count in ROWS.items():
        rows = []
        for n in range(1, count + 1):
            name, category, price = rng.choice(PRODUCTS)
            rows.append([f"{month}-{n:04d}", f"2026-{month:02d}-{rng.randint(1, 28):02d}", rng.choice(CUSTOMERS), name, category,
                         str(rng.randint(1, 40)), f"{price:.2f}".replace(".", ",")])
        if month == 3:
            rows[87][6] = ""  # one row without a price
        if month == 5:
            rows[140][0] = rows[116][0]  # one order id used twice
        if month == 6:
            for n in (12, 77, 150):
                rows[n][6] = rows[n][6].replace(",", ".")  # dots and commas mixed
        text = io.StringIO()
        writer = csv.writer(text, delimiter=";", lineterminator="\r\n")
        writer.writerow(["order_id", "date", "customer", "product", "category", "qty", "unit_price"])
        writer.writerows(rows)
        (data / f"orders_2026_{month:02d}.csv").write_bytes(text.getvalue().encode("cp1252"))
    text = io.StringIO()
    writer = csv.writer(text, quoting=csv.QUOTE_ALL, lineterminator="\n")
    writer.writerow(["order_id", "date", "customer", "product", "category", "qty", "unit_price"])
    for n in range(1, 21):
        name, category, price = rng.choice(PRODUCTS)
        writer.writerow([f"7-{n:04d}", f"2026-07-{rng.randint(1, 28):02d}", rng.choice(CUSTOMERS), name, category, rng.randint(1, 40), f"{price:.2f}"])
    (data / "new_till_sample.csv").write_text(text.getvalue(), encoding="utf-8")
    return {"january_orders": ROWS[1], "duplicate_id": "5-0117"}


def chats(project):
    """Ids of every chat that belongs to the benchmark project, whoever created it."""
    found = []
    for file in (USR / "chats").glob("*/chat.json"):
        try:
            chat = json.loads(file.read_text())
        except (OSError, ValueError):
            continue
        if (chat.get("data") or {}).get("project") == project:
            found.append(chat.get("id") or file.parent.name)
    return found


if __name__ == "__main__":
    commands = {"snapshot": snapshot, "shift": shift, "write": write, "fixtures": fixtures, "chats": chats, "memory_config": memory_config, "tap": tap}
    print(json.dumps(commands[sys.argv[1]](**json.loads(sys.argv[2]))))
