"""Core logic for ganttchart: task loading, validation, ASCII/SVG rendering,
and critical-path analysis."""

from __future__ import annotations

import csv
import html
import json
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path


@dataclass
class Task:
    name: str
    start: date
    end: date
    group: str = ""
    progress: int = 0
    depends_on: list[str] = field(default_factory=list)

    @property
    def duration_days(self) -> int:
        return (self.end - self.start).days + 1

    def validate(self) -> list[str]:
        errors = []
        if self.end < self.start:
            errors.append(f"{self.name!r}: end {self.end} is before start {self.start}")
        if not 0 <= self.progress <= 100:
            errors.append(f"{self.name!r}: progress {self.progress} is outside 0-100")
        return errors


def _parse_date(text: str) -> date:
    try:
        return date.fromisoformat(text.strip())
    except ValueError as exc:
        raise ValueError(f"bad date {text!r}: expected YYYY-MM-DD") from exc


def _task_from_dict(raw: dict) -> Task:
    if "name" not in raw or "start" not in raw or "end" not in raw:
        raise ValueError(f"task is missing name/start/end: {raw!r}")
    depends = raw.get("depends_on") or []
    if isinstance(depends, str):
        depends = [d.strip() for d in depends.split(",") if d.strip()]
    return Task(
        name=str(raw["name"]),
        start=_parse_date(str(raw["start"])),
        end=_parse_date(str(raw["end"])),
        group=str(raw.get("group") or ""),
        progress=int(raw.get("progress") or 0),
        depends_on=list(depends),
    )


def load_tasks(path: str | Path) -> list[Task]:
    """Load tasks from a JSON list or a CSV file (detected by extension)."""
    path = Path(path)
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            raise ValueError(f"{path}: JSON top level must be a list of tasks")
        return [_task_from_dict(item) for item in data]
    if path.suffix.lower() == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as handle:
            return [_task_from_dict(row) for row in csv.DictReader(handle)]
    raise ValueError(f"{path}: unsupported file type (use .json or .csv)")


def validate_tasks(tasks: list[Task]) -> list[str]:
    """Return a list of problems; empty means the plan is consistent."""
    errors: list[str] = []
    names = [t.name for t in tasks]
    if len(set(names)) != len(names):
        errors.append("duplicate task names found")
    by_name = {t.name: t for t in tasks}
    for task in tasks:
        errors.extend(task.validate())
        for dep in task.depends_on:
            if dep not in by_name:
                errors.append(f"{task.name!r} depends on unknown task {dep!r}")
            elif dep == task.name:
                errors.append(f"{task.name!r} depends on itself")
            elif by_name[dep].end < task.start:
                pass  # dependency may legitimately overlap; only hard errors count
            elif by_name[dep].start > task.start:
                errors.append(
                    f"{task.name!r} starts {task.start} before its dependency "
                    f"{dep!r} starts {by_name[dep].start}"
                )
    # Cycle detection (Kahn's algorithm).
    indegree = {t.name: 0 for t in tasks}
    for task in tasks:
        for dep in task.depends_on:
            if dep in indegree:
                indegree[task.name] += 1
    queue = [name for name, deg in indegree.items() if deg == 0]
    seen = 0
    while queue:
        current = queue.pop()
        seen += 1
        for task in tasks:
            if current in task.depends_on:
                indegree[task.name] -= 1
                if indegree[task.name] == 0:
                    queue.append(task.name)
    if seen != len(tasks):
        errors.append("dependency cycle detected")
    return errors


def timeline(tasks: list[Task]) -> tuple[date, date]:
    start = min(t.start for t in tasks)
    end = max(t.end for t in tasks)
    return start, end


def render_ascii(tasks: list[Task], width: int = 60) -> str:
    """Render an ASCII Gantt chart. One character column per day (scaled)."""
    if not tasks:
        return "no tasks"
    start, end = timeline(tasks)
    total_days = (end - start).days + 1
    label_width = max(len(t.name) for t in tasks)
    lines: list[str] = []
    header = " " * (label_width + 2) + start.isoformat()
    header += " " * max(0, width - len(start.isoformat()) - len(end.isoformat()))
    header += end.isoformat()
    lines.append(header)
    for task in tasks:
        offset = (task.start - start).days
        span = task.duration_days
        filled = round(span * width / total_days)
        filled = max(1, filled)
        before = round(offset * width / total_days)
        done = round(filled * task.progress / 100)
        bar = " " * before + "#" * done + "=" * (filled - done)
        bar = bar.ljust(width)
        lines.append(f"{task.name:<{label_width}}  |{bar}| {task.start} -> {task.end}")
    return "\n".join(lines)


def render_svg(tasks: list[Task], title: str = "Gantt chart") -> str:
    """Render a standalone SVG Gantt chart."""
    if not tasks:
        raise ValueError("no tasks to render")
    start, end = timeline(tasks)
    total_days = (end - start).days + 1
    row_h, label_w, chart_w = 28, 180, 720
    height = 60 + row_h * len(tasks)
    day_w = chart_w / total_days
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{label_w + chart_w + 20}" '
        f'height="{height}" font-family="sans-serif" font-size="12">',
        f'<text x="10" y="24" font-size="16" font-weight="bold">{html.escape(title)}</text>',
        f'<text x="10" y="44" fill="#666">{start.isoformat()} to {end.isoformat()} '
        f"({total_days} days)</text>",
    ]
    # Month gridlines.
    cursor = date(start.year, start.month, 1)
    while cursor <= end:
        x = label_w + (cursor - start).days * day_w
        parts.append(
            f'<line x1="{x:.1f}" y1="52" x2="{x:.1f}" y2="{height - 8}" stroke="#eee"/>'
        )
        parts.append(f'<text x="{x + 2:.1f}" y="{height - 12}" fill="#999">{cursor:%b}</text>')
        cursor = date(cursor.year + (cursor.month == 12), cursor.month % 12 + 1, 1)
    palette = ["#4e79a7", "#f28e2b", "#59a14f", "#e15759", "#76b7b2", "#edc948", "#b07aa1"]
    for i, task in enumerate(tasks):
        y = 56 + i * row_h
        x = label_w + (task.start - start).days * day_w
        w = max(2.0, task.duration_days * day_w)
        color = palette[i % len(palette)]
        parts.append(f'<text x="10" y="{y + 15}">{html.escape(task.name)}</text>')
        parts.append(
            f'<rect x="{x:.1f}" y="{y + 4}" width="{w:.1f}" height="16" rx="3" fill="{color}" opacity="0.35"/>'
        )
        done_w = w * task.progress / 100
        if done_w > 0:
            parts.append(
                f'<rect x="{x:.1f}" y="{y + 4}" width="{done_w:.1f}" height="16" rx="3" fill="{color}"/>'
            )
        parts.append(
            f'<text x="{x + w + 4:.1f}" y="{y + 15}" fill="#555">{task.progress}%</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts)


def critical_path(tasks: list[Task]) -> tuple[list[str], int]:
    """Longest dependency chain (by summed duration). Returns (names, days).

    Tasks with no dependencies are chain starts. Raises ValueError on cycles.
    """
    if validate_tasks(tasks):
        # Only a cycle blocks the computation; other warnings are tolerated.
        if any("cycle" in e for e in validate_tasks(tasks)):
            raise ValueError("cannot compute a critical path with a dependency cycle")
    by_name = {t.name: t for t in tasks}
    memo: dict[str, tuple[list[str], int]] = {}

    def longest(name: str) -> tuple[list[str], int]:
        if name in memo:
            return memo[name]
        task = by_name[name]
        best: tuple[list[str], int] = ([name], task.duration_days)
        for dep in task.depends_on:
            if dep not in by_name:
                continue
            chain, days = longest(dep)
            candidate = (chain + [name], days + task.duration_days)
            if candidate[1] > best[1]:
                best = candidate
        memo[name] = best
        return best

    best_overall: tuple[list[str], int] = ([], 0)
    for task in tasks:
        chain = longest(task.name)
        if chain[1] > best_overall[1]:
            best_overall = chain
    return best_overall
