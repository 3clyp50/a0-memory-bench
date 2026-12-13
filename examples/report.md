# Episodic memory benchmark: run `example`

Started 2026-12-13T04:11:53. 89 turns (34 probes) over simulated days 0 to 70.

## Probes

| Day | Probe | Verdict | Invented | Fact came from | Read episodes with `load` | Fact in store at level |
| --- | --- | --- | --- | --- | --- | --- |
| 4 | when_storage | exact |  | load | yes | 0 |
| 4 | csv_status | exact |  | load | yes | 0 |
| 4 | error_first_file | exact |  | load | yes | 0 |
| 4 | january_orders | exact |  | load | yes | 0 |
| 4 | number_format_v1 | exact |  | nothing recalled | yes | not in any episode |
| 4 | docker_negative | exact |  | load | yes | not in any episode |
| 16 | when_numbering | exact |  | load | yes | 0 |
| 16 | error_first_file | exact |  | load | yes | 0, 1 |
| 16 | january_orders | exact |  | nothing recalled |  | 0, 1 |
| 16 | number_format | exact |  | nothing recalled |  | 0 |
| 16 | delimiter | exact |  | nothing recalled |  | 0 |
| 16 | duplicate_month | exact |  | nothing recalled |  | 0, 1 |
| 36 | when_yesterday | exact |  | load | yes | 0 |
| 36 | error_first_file | exact |  | nothing recalled |  | 1 |
| 36 | january_orders | exact |  | nothing recalled |  | 0, 1 |
| 36 | number_format | exact |  | nothing recalled |  | 0, 1 |
| 36 | delimiter | exact |  | nothing recalled |  | 1 |
| 36 | rounding | gist |  | load | yes | 0 |
| 36 | docker_negative | exact |  | recalled memories, load | yes | not in any episode |
| 63 | talk_outline | exact |  | nothing recalled |  | 0, 2 |
| 63 | rate_cap | exact |  | load | yes | not in any episode |
| 70 | when_tuesday | exact |  | load | yes | 0, 1 |
| 70 | left_off | exact |  | load | yes | 0 |
| 70 | first_week | exact |  | load | yes | 1, 2 |
| 70 | error_first_file | exact |  | load |  | 0, 2 |
| 70 | january_orders | exact |  | nothing recalled |  | 0, 1, 2 |
| 70 | number_history | exact |  | load | yes | not in any episode |
| 70 | delimiter | exact |  | nothing recalled |  | not in any episode |
| 70 | duplicate_month | exact |  | nothing recalled |  | 1 |
| 70 | rounding | gist |  | load | yes | 0 |
| 70 | email_fact | exact |  | nothing recalled |  | 0 |
| 70 | rate_cap | exact |  | load | yes | not in any episode |
| 70 | docker_negative | exact |  | load | yes | not in any episode |
| 70 | isolation | exact | yes | recalled episodes |  | not in any episode |

Totals: {'exact': 32, 'gist': 2}; invented in 1 answers.

## Survival of the same fact over time

| Probe | day 4 | day 16 | day 36 | day 63 | day 70 |
| --- | --- | --- | --- | --- | --- |
| error_first_file | exact (level 0) | exact (level 0,1) | exact (level 1) |  | exact (level 0,2) |
| january_orders | exact (level 0) | exact (level 0,1) | exact (level 0,1) |  | exact (level 0,1,2) |
| docker_negative | exact (level none) |  | exact (level none) |  | exact (level none) |
| number_format |  | exact (level 0) | exact (level 0,1) |  |  |
| delimiter |  | exact (level 0) | exact (level 1) |  | exact (level none) |
| duplicate_month |  | exact (level 0,1) |  |  | exact (level 1) |
| rounding |  |  | gist (level 0) |  | gist (level 0) |
| rate_cap |  |  |  | exact (level none) | exact (level none) |

## Folds

| Day | To level | Covers simulated days | Subjects of the five sources | Youngest source (days) | Characters in to out |
| --- | --- | --- | --- | --- | --- |
| 14 | 1 | 0 to 1 | {'csv': 3, 'storage': 2} | 13.0 | 2843 to 863 |
| 14 | 1 | 1 to 3 | {'storage': 2, 'csv': 3} | 11.0 | 2471 to 659 |
| 14 | 1 | 3 to 3 | {'csv': 3, 'talk': 2} | 11.0 | 2604 to 778 |
| 35 | 1 | 4 to 7 | {'layout': 4, 'client': 1} | 28.0 | 2616 to 817 |
| 35 | 1 | 7 to 8 | {'client': 2, 'csv': 2, 'talk': 1} | 27.0 | 2931 to 814 |
| 35 | 1 | 10 to 14 | {'layout': 4, 'csv': 1} | 21.0 | 3475 to 759 |
| 36 | 1 | 14 to 16 | {'csv': 1, 'talk': 2, 'client': 2} | 20.0 | 2603 to 722 |
| 49 | 1 | 16 to 36 | {'client': 5} | 13.0 | 2986 to 788 |
| 60 | 2 | 0 to 8 | {'csv': 4, 'storage': 2, 'talk': 2, 'layout': 1, 'client': 2} | 52.0 | 3931 to 756 |
| 70 | 1 | 36 to 60 | {'client': 3, 'layout': 2} | 10.0 | 2195 to 838 |

## Findings

- none

## Utility-model calls per turn

| Episodes | Turns | Calls per turn | By kind (calls per turn) | Characters in per turn | Characters out per turn |
| --- | --- | --- | --- | --- | --- |
| on | 52 | 4.19 | memorize 1.21, episode 1.12, chat name 1.00, consolidation keywords 0.38, consolidation 0.29, fold 0.19 | 40734 | 1447 |
| off | 2 | 2.50 | memorize 1.50, chat name 1.00 | 59405 | 229 |

## Ambient recall on work turns

Auto-recall ran on 55 work turns and brought episodes into 23 of them.

- day 1, `storage`: No memories or episodes found; 4 memories and 3 relevant episodes found
- day 1, `storage`: 2 memories and 2 relevant episodes found
- day 3, `months`: 0 memories and 1 relevant episodes found; 1 memories and 3 relevant episodes found; 1 memories and 3 relevant episodes found; 0 memories and 2 relevant episodes found; 0 memories and 2 relevant episodes found
- day 3, `months`: 0 memories and 2 relevant episodes found
- day 7, `client`: 0 memories and 1 relevant episodes found
- day 8, `delimiter`: 0 memories and 3 relevant episodes found
- day 10, `numbering`: No memories or episodes found; No memories or episodes found; 1 memories and 3 relevant episodes found; 1 memories and 2 relevant episodes found
- day 10, `numbering`: 1 memories and 3 relevant episodes found
- day 10, `numbering`: 2 memories and 3 relevant episodes found
- day 14, `review`: 2 memories and 1 relevant episodes found
- day 16, `second_shop`: 4 memories and 3 relevant episodes found
- day 16, `second_shop`: 1 memories and 3 relevant episodes found; 2 memories and 3 relevant episodes found
- day 21, `client`: 0 memories and 3 relevant episodes found; 5 memories and 3 relevant episodes found
- day 35, `client`: 5 memories and 3 relevant episodes found
- day 36, `summary`: No memories or episodes found; 1 memories and 3 relevant episodes found
- day 36, `summary`: 3 memories and 3 relevant episodes found; 4 memories and 2 relevant episodes found
- day 49, `reminders`: No memories or episodes found; 5 memories and 3 relevant episodes found
- day 49, `reminders`: 1 memories and 3 relevant episodes found
- day 60, `footer`: No memories or episodes found; 5 memories and 3 relevant episodes found
- day 60, `footer`: 5 memories and 3 relevant episodes found; 5 memories and 3 relevant episodes found; No memories or episodes found
- day 67, `vat`: 5 memories and 3 relevant episodes found; 1 memories and 0 relevant episodes found
- day 69, `yearend`: 5 memories and 3 relevant episodes found
- day 70, `baskets`: No memories or episodes found; 0 memories and 1 relevant episodes found

## Episodes recorded

56 episodes, median 599 characters. Turns that stored none because they only looked back: 33 probes, 3 work turns.

- day 0, `kickoff`: nice. thats enough for today, thx
- day 49, `reminders`: ok thats it for today
- day 69, `yearend`: year end is coming. what happens to the numbering on jan 1st, does it go to 2027/0001 on its own?

## Store over time

| Day | Records per area | Episode records per level |
| --- | --- | --- |
| 0 | {'main': 7, 'episodes': 3, 'fragments': 2} | {'0': 3} |
| 1 | {'main': 7, 'episodes': 7, 'fragments': 4} | {'0': 7} |
| 3 | {'main': 7, 'episodes': 15, 'fragments': 5} | {'0': 15} |
| 4 | {'main': 7, 'episodes': 19, 'fragments': 9} | {'0': 19} |
| 7 | {'main': 7, 'episodes': 22, 'fragments': 9} | {'0': 22} |
| 8 | {'main': 7, 'episodes': 25, 'fragments': 10} | {'0': 25} |
| 10 | {'main': 7, 'episodes': 29, 'fragments': 10} | {'0': 29} |
| 14 | {'main': 7, 'fragments': 11, 'episodes': 21} | {'0': 18, '1': 3} |
| 16 | {'main': 21, 'episodes': 24, 'fragments': 5} | {'0': 21, '1': 3} |
| 21 | {'main': 21, 'episodes': 24, 'fragments': 5} | {'0': 21, '1': 3} |
| 35 | {'main': 21, 'fragments': 6, 'episodes': 15} | {'1': 6, '0': 9} |
| 36 | {'main': 21, 'fragments': 8, 'episodes': 13} | {'1': 7, '0': 6} |
| 49 | {'main': 21, 'fragments': 8, 'episodes': 11} | {'1': 8, '0': 3} |
| 60 | {'main': 21, 'fragments': 8, 'episodes': 12} | {'1': 3, '0': 8, '2': 1} |
| 63 | {'main': 21, 'fragments': 8, 'episodes': 14} | {'1': 3, '0': 10, '2': 1} |
| 67 | {'main': 21, 'fragments': 9, 'episodes': 16} | {'1': 3, '0': 12, '2': 1} |
| 69 | {'main': 21, 'fragments': 9, 'episodes': 18} | {'1': 3, '0': 14, '2': 1} |
| 70 | {'main': 21, 'fragments': 7, 'episodes': 16} | {'1': 4, '2': 1, '0': 11} |

## Dream on day 16

Started: True; summary calls for whole chats: 22.

- chat `kickoff`: read as transcript (`Forno Bellini invoicing project: inspected `data/o`)
- chat `storage`: read as transcript (`Set up SQLite schema in `/a0/usr/projects/forno_be`)
- chat `months`: read as transcript (`The assistant inspected and separately loaded six `)
- chat `layout`: read as transcript (`Created and refined `invoice.html` for Forno Belli`)
- chat `probe when_storage day 4`: read as transcript (`The user greeted the assistant, then asked what wa`)
- chat `probe csv_status day 4`: read as transcript (`Monthly imports are now working for all January–Ju`)

## Dream on day 16

Started: True; summary calls for whole chats: 0.

- chat `second_shop`: read from its episodes (`2026-12-13T04:38:40\nThe agent assessed requiremen`)
