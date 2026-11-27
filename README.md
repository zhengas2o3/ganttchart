# ganttchart

[![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Tests](https://img.shields.io/badge/tests-27%20passing-brightgreen.svg)](#)

Render Gantt charts from a JSON or CSV task list — ASCII in the terminal for a
quick look, or a standalone SVG file to drop into a report or a slide. Pure
Python standard library, zero third-party dependencies.

## Features

- **render** — ASCII Gantt chart in the terminal, with `#` for completed work
  and `=` for the remaining part of each bar; `--svg` writes a standalone SVG
  with month gridlines and per-task progress.
- **validate** — checks a plan for end-before-start dates, progress outside
  0–100, unknown or self dependencies, duplicate names, tasks starting before
  their dependencies, and dependency cycles. Exit code `1` on problems, so it
  works as a CI gate.
- **critical** — the longest dependency chain (critical path) by summed
  duration, in days.
- Task lists in JSON or CSV, with `name`, `start`, `end`, `group`,
  `progress` (0–100) and `depends_on` fields.

## Installation

```bash
pip install .
# or run it directly without installing:
python3 -m ganttchart --help
```

Requires Python 3.9+.

## Quickstart

Task list (`examples/paper-plan.json`):

```json
[
  {"name": "Literature review", "start": "2026-12-01", "end": "2026-12-04", "group": "Research", "progress": 100},
  {"name": "Prototype model", "start": "2026-12-05", "end": "2026-12-11", "group": "Research", "progress": 60, "depends_on": ["Literature review"]},
  {"name": "Evaluation", "start": "2026-12-12", "end": "2026-12-16", "group": "Research", "progress": 0, "depends_on": ["Prototype model"]},
  {"name": "Write-up", "start": "2026-12-12", "end": "2026-12-18", "group": "Writing", "progress": 10, "depends_on": ["Evaluation"]},
  {"name": "Figures", "start": "2026-12-05", "end": "2026-12-09", "group": "Writing", "progress": 40}
]
```

```bash
$ ganttchart render examples/paper-plan.json
                   2026-12-01                                        2026-12-18
Literature review  |#############                                               | 2026-12-01 -> 2026-12-04
Prototype model    |             ##############=========                        | 2026-12-05 -> 2026-12-11
Evaluation         |                                     =================      | 2026-12-12 -> 2026-12-16
Write-up           |                                     ##=====================| 2026-12-12 -> 2026-12-18
Figures            |             #######==========                              | 2026-12-05 -> 2026-12-09

$ ganttchart critical examples/paper-plan.json
Literature review -> Prototype model -> Evaluation -> Write-up
critical path: 23 days

$ ganttchart validate examples/paper-plan.json
OK: 5 tasks, no problems found

$ ganttchart render examples/paper-plan.json --svg plan.svg
wrote plan.svg (5 tasks)
```

A CSV task list works the same way:

```csv
name,start,end,group,progress,depends_on
Design,2026-12-01,2026-12-05,,100,
Build,2026-12-06,2026-12-12,,50,Design
```

## Project structure

```
ganttchart/
├── ganttchart/
│   ├── __init__.py     # package version
│   ├── __main__.py     # python -m ganttchart entry point
│   ├── cli.py          # argparse subcommands
│   └── core.py         # loading, validation, ASCII/SVG rendering, critical path
├── examples/
│   └── paper-plan.json # demo task list
└── tests/
    └── test_ganttchart.py  # unittest suite (loading, validation, rendering, CLI)
```

## Roadmap

- [ ] Milestones (zero-duration tasks rendered as diamonds)
- [ ] Resource / owner column and per-person load view
- [ ] `--today` marker line on both ASCII and SVG output
- [ ] HTML export with hover tooltips

## License

MIT — see [LICENSE](LICENSE).
