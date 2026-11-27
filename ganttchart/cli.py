"""Command-line interface for ganttchart."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .core import critical_path, load_tasks, render_ascii, render_svg, validate_tasks


def _load_or_die(path: str):
    try:
        return load_tasks(path)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return None


def _cmd_render(args) -> int:
    tasks = _load_or_die(args.file)
    if tasks is None:
        return 2
    if args.svg:
        try:
            svg = render_svg(tasks, title=args.title)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        Path(args.svg).write_text(svg, encoding="utf-8")
        print(f"wrote {args.svg} ({len(tasks)} tasks)")
        return 0
    print(render_ascii(tasks, width=args.width))
    return 0


def _cmd_validate(args) -> int:
    tasks = _load_or_die(args.file)
    if tasks is None:
        return 2
    errors = validate_tasks(tasks)
    if not errors:
        print(f"OK: {len(tasks)} tasks, no problems found")
        return 0
    for error in errors:
        print(f"error: {error}", file=sys.stderr)
    return 1


def _cmd_critical(args) -> int:
    tasks = _load_or_die(args.file)
    if tasks is None:
        return 2
    try:
        chain, days = critical_path(tasks)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(" -> ".join(chain))
    print(f"critical path: {days} days")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ganttchart",
        description="Render Gantt charts from a JSON or CSV task list.",
    )
    parser.add_argument("--version", action="version", version=f"ganttchart {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    r = sub.add_parser("render", help="render an ASCII chart (or --svg for an SVG file)")
    r.add_argument("file", help="task list (.json or .csv)")
    r.add_argument("--svg", default=None, help="write an SVG chart to this path")
    r.add_argument("--title", default="Gantt chart", help="title for the SVG chart")
    r.add_argument("--width", type=int, default=60, help="ASCII chart width in characters")
    r.set_defaults(func=_cmd_render)

    v = sub.add_parser("validate", help="check a task list for errors (exit 1 on problems)")
    v.add_argument("file", help="task list (.json or .csv)")
    v.set_defaults(func=_cmd_validate)

    c = sub.add_parser("critical", help="show the longest dependency chain")
    c.add_argument("file", help="task list (.json or .csv)")
    c.set_defaults(func=_cmd_critical)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
