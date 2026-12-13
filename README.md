# a0-memory-bench

Ten weeks of Agent Zero memory in about an hour.

This benchmark plays a scripted ten-week project against a live [Agent Zero](https://github.com/agent0ai/agent-zero)
instance, typed the way a real person types. Between simulated days it moves the stored past away, so memories age,
fold and fade exactly as they would over real weeks. Along the way it opens fresh chats and asks what the agent still
remembers: "what did we do last Tuesday?", "which address do the invoices go to?", "did we ever set up Docker?".

At the end you get a report: which answers survived, where each fact came from, what the memory store looked like on
every day, how many utility-model calls each turn cost, and every rule the store broke.

See [examples/report.md](examples/report.md) for a full report of one run.

## How the time machine works

Agent Zero's memory decides what is old from the dates stored with each record. So the benchmark leaves the clock
alone and edits the past instead: between two simulated days it subtracts whole days from the `start`, `end` and
`timestamp` of every record in the benchmark project's memory scope.

- Only metadata changes. Texts and vectors stay, so the search index remains valid.
- The production code and its settings stay untouched. The shipped values (ten days of full detail, folds of five) are
  what gets tested, not shortened stand-ins.
- Relative dates stay honest. A message written as `what did we do on {wd@67}?` becomes "what did we do on tuesday?"
  with the weekday that simulated day 67 really falls on for today's run.

## What you need

- A **spare** Agent Zero instance running in Docker, with episodic memory (the `episodes` area of the `_memory`
  plugin, Agent Zero v3), no login set, and working chat and utility models.
- Docker access on the machine where you run the benchmark, since it talks to the container with `docker exec`.
- Python 3.10 or newer.

> **Use a spare instance, never the one you work in.** The benchmark restarts the instance once per simulated day,
> installs a small call counter under `usr/extensions/`, and creates and deletes the project `forno_bellini_bench`
> with all its chats. It only edits that project and its memory scope, and it refuses to delete a project whose name
> does not end in `_bench`. Still, a restart in the middle of your own work is no fun.

## Run it

```bash
pip install -r requirements.txt
```

Tell it where the spare instance lives (or pass `--container` and `--base` to every command):

```bash
export A0_BENCH_CONTAINER=my-spare-a0 A0_BENCH_URL=http://localhost:50080
```

```bash
python bench.py setup
```

```bash
python bench.py run
```

```bash
python bench.py report
```

```bash
python bench.py teardown --purge
```

`setup` creates the project, its fixture files and the call counter, then restarts the instance. `run` plays the
scenario and resumes where it stopped if you interrupt it. `report` writes `runs/<run>/report.md`. `teardown` removes
the call counter and restarts once more; with `--purge` it also deletes the project and every chat that belongs to it.

Useful options:

| Option | What it does |
| --- | --- |
| `run --until DAY` | Stop after a simulated day, for example `--until 4` for a short smoke test. |
| `--run NAME` | Keep a second run apart from the first. Results go to `runs/NAME/`. |
| `setup --preset NAME` | Every chat of the run uses that model preset, for example a small local model. |
| `setup --memory JSON` | Memory settings for the whole run, for example `--memory '{"memory_recall_enabled": false}'`. |
| `run --turn-timeout SECONDS` | Give a slow model more than the default 600 seconds per turn. |

One run occupies the project at a time: `setup` for a new run clears the store of the previous one. Its results stay
in `runs/`.

## What the report tells you

- **Probes.** Each question is scored `exact`, `gist` or `lost` against patterns in the scenario, with a flag when
  the answer made something up. You also see where the fact came from (recalled memories, recalled episodes, or an
  explicit memory search) and at which fold level it still lives in the store.
- **Survival of the same fact over time.** The same question asked on day 4, 16, 36 and 70.
- **Folds.** Which days each fold covers, which subjects went into it, how old its sources were, and how much it
  shrank.
- **Findings.** Every rule of the store that was broken. See the list below.
- **Utility-model calls per turn**, split by kind: memorizing, episodes, folds, consolidation, chat naming, recall.
- **Ambient recall.** How often automatic recall brought episodes into a work turn.
- **Store over time.** Records per area and per fold level on every simulated day.
- **Dreams**, when the optional [AutoDream](https://github.com/3clyp50/autodream) plugin is installed. Without it,
  the scenario's dream steps are skipped.

### The rules it checks

After every turn the benchmark compares the store with what it saw before and reports a finding when:

- an episode has no start or end, or starts after it ends;
- an episode has no chat or message range, or a fold still carries one;
- a chat's episodes skip or repeat messages;
- a fold does not have exactly five sources, its span differs from theirs, or its sources were too young to fold;
- a record disappears without a fold taking its place;
- five records were old enough to fold and no fold happened;
- a turn left no episode while episodes were on, or left one while they were off;
- the background memory work did not go quiet, or a turn never finished.

## The scenario

`scenario.yaml` tells the story of a freelancer building an invoicing tool for a small bakery, Forno Bellini, over
seventy days. It is written to be awkward in the ways real work is:

- several subjects run in parallel (the CSV import, storage, the invoice layout, the client, an unrelated talk);
- facts change (the invoice number format changes because the accountant says so, the delimiter changes with a new
  till), so a probe can ask for the current state and for the history;
- a turn is stopped halfway, the instance restarts in the middle of a chat, a chat is deleted, episodes are switched
  off for a day, and the user disappears for two weeks;
- one probe asks about something that never happened, and one asks from outside the project, where nothing of it
  should be known.

Every fact a probe checks is stated by the user or fixed by the fixture files, never left to the model.

### Writing your own

```yaml
project:
  name: my_story_bench        # must end in _bench
  title: My story
detail_days: 10               # the instance's "Episodes detail days", used by the fold checks

days:
  - day: 0
    steps:
      - chat: kickoff         # a conversation; the same name continues it
        thread: setup         # its subject, shown in the fold table
        say: hey, new project. ...
      - chat: kickoff
        stop_after: 20        # send, then stop the agent after 20 seconds
        say: ...
      - restart: true         # restart the instance
      - config: {memory_episodes_enabled: false}   # memory settings for the project; null restores
      - delete_chat: kickoff
      - dream: first          # start an AutoDream dream, if the plugin is installed
      - probe: where_files    # ask in a fresh chat and score the answer

probes:
  where_files:
    ask: where did we put the files on {wd@0}?
    exact: ['data/']          # every pattern must match for "exact"
    gist: ['folder']          # every pattern must match for "gist" when exact failed
    must_not: ['dropbox']     # patterns that mean the answer made something up
    fact: 'data/'             # used to find where the answer came from (default: the first exact pattern)
    outside: true             # ask outside the project
```

Patterns are regular expressions, matched without regard to case. `{wd@N}` is the weekday name of simulated day N.
`{fx:name}` is a value returned by `fixtures()` in `guest.py`, which also writes the project's starting files. For
your own story, change that function to create your own files. Then run with `--scenario my.yaml`.

## Comparing prompts on the same inputs

Answers vary between runs, so a prompt change is hard to judge from two full runs. `replay.py` takes the stretches a
finished run recorded as episodes and sends them through the utility model again with other prompts. Nothing is
stored.

It needs a small helper plugin in the instance and the run's chats still in place (so before `teardown --purge`):

```bash
docker cp replay_plugin "$A0_BENCH_CONTAINER":/a0/usr/plugins/bench_replay
```

```bash
docker exec "$A0_BENCH_CONTAINER" touch /a0/usr/plugins/bench_replay/.toggle-1
```

```bash
docker restart "$A0_BENCH_CONTAINER"
```

```bash
python replay.py main out.jsonl --system new.sys.md --message new.msg.md
```

`--only say` or `--only probe` picks work turns or probes, `--limit N` a sample, `--preset NAME` another model. In the
message file, `{{content}}` stands for the stretch. Remove the plugin folder and restart when you are done.

## What it cannot do

- Chats keep today's timestamps. Only the memory store travels in time, so a plugin that reads chat files sees real
  time.
- A run must not cross midnight, or relative dates slip by a day.
- History compression inside a single turn is not reached.
- Answers vary between runs. One run is one observation, and a difference of one or two probes is noise.
- Utility-model calls are sorted by kind from the wording of Agent Zero's bundled prompts. A call with an unknown
  prompt shows up under the first line of its system prompt.
- The host timezone is read with `timedatectl`. Elsewhere it falls back to UTC.

## Where it came from

The benchmark was built while developing Agent Zero's episodic memory, to answer questions that unit tests cannot:
does the agent still know on day 70 what was decided on day 1, and what does remembering cost? Three things it showed
on the way, each from one run per setup:

- Grouping old episodes by similarity before folding them sounded right and measured wrong: neighbouring folds
  overlapped in time, and one fold in thirteen was about a single subject. Folding the five oldest fixed the overlap.
- Turns that only ask about the past left records of the question, and those records then won the recall slots:
  about six in ten recalled episodes were not about real work. Storing nothing for such turns brought that near zero.
- Reading the whole chat again at every response to look for facts worth keeping was almost half of all utility
  input. Reading each turn once cut it by about a quarter with the same facts stored.

## License

MIT. See [LICENSE](LICENSE).
