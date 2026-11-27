"""Tests for ganttchart."""

import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from ganttchart.cli import main
from ganttchart.core import (
    Task,
    critical_path,
    load_tasks,
    render_ascii,
    render_svg,
    timeline,
    validate_tasks,
)

TASKS_JSON = [
    {"name": "Design", "start": "2026-12-01", "end": "2026-12-05", "progress": 100},
    {"name": "Build", "start": "2026-12-06", "end": "2026-12-12", "progress": 50,
     "depends_on": ["Design"]},
    {"name": "Test", "start": "2026-12-13", "end": "2026-12-15", "progress": 0,
     "depends_on": ["Build"]},
    {"name": "Docs", "start": "2026-12-06", "end": "2026-12-08", "progress": 25,
     "depends_on": ["Design"]},
]

TASKS_CSV = """name,start,end,group,progress,depends_on
Design,2026-12-01,2026-12-05,,100,
Build,2026-12-06,2026-12-12,,50,Design
"""


def _write(tmp, name, content):
    path = Path(tmp) / name
    path.write_text(content, encoding="utf-8")
    return path


class TestLoading(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_load_json(self):
        path = _write(self.tmp.name, "plan.json", json.dumps(TASKS_JSON))
        tasks = load_tasks(path)
        self.assertEqual(len(tasks), 4)
        self.assertEqual(tasks[1].depends_on, ["Design"])
        self.assertEqual(tasks[0].start, date(2026, 12, 1))

    def test_load_csv(self):
        path = _write(self.tmp.name, "plan.csv", TASKS_CSV)
        tasks = load_tasks(path)
        self.assertEqual(len(tasks), 2)
        self.assertEqual(tasks[1].progress, 50)

    def test_unsupported_extension(self):
        path = _write(self.tmp.name, "plan.txt", "hello")
        with self.assertRaises(ValueError):
            load_tasks(path)

    def test_bad_date(self):
        path = _write(self.tmp.name, "bad.json", json.dumps(
            [{"name": "X", "start": "Dec 1", "end": "2026-12-05"}]))
        with self.assertRaises(ValueError):
            load_tasks(path)

    def test_missing_field(self):
        path = _write(self.tmp.name, "bad.json", json.dumps([{"name": "X"}]))
        with self.assertRaises(ValueError):
            load_tasks(path)


class TestValidation(unittest.TestCase):
    def test_clean_plan(self):
        tasks = [Task("A", date(2026, 12, 1), date(2026, 12, 3)),
                 Task("B", date(2026, 12, 4), date(2026, 12, 5), depends_on=["A"])]
        self.assertEqual(validate_tasks(tasks), [])

    def test_end_before_start(self):
        tasks = [Task("A", date(2026, 12, 5), date(2026, 12, 1))]
        self.assertTrue(any("before start" in e for e in validate_tasks(tasks)))

    def test_bad_progress(self):
        tasks = [Task("A", date(2026, 12, 1), date(2026, 12, 2), progress=150)]
        self.assertTrue(any("progress" in e for e in validate_tasks(tasks)))

    def test_unknown_dependency(self):
        tasks = [Task("A", date(2026, 12, 1), date(2026, 12, 2), depends_on=["Ghost"])]
        self.assertTrue(any("unknown task" in e for e in validate_tasks(tasks)))

    def test_duplicate_names(self):
        tasks = [Task("A", date(2026, 12, 1), date(2026, 12, 2)),
                 Task("A", date(2026, 12, 3), date(2026, 12, 4))]
        self.assertTrue(any("duplicate" in e for e in validate_tasks(tasks)))

    def test_dependency_cycle(self):
        tasks = [Task("A", date(2026, 12, 1), date(2026, 12, 2), depends_on=["B"]),
                 Task("B", date(2026, 12, 3), date(2026, 12, 4), depends_on=["A"])]
        self.assertTrue(any("cycle" in e for e in validate_tasks(tasks)))

    def test_dependent_starting_before_dependency(self):
        tasks = [Task("A", date(2026, 12, 5), date(2026, 12, 6)),
                 Task("B", date(2026, 12, 1), date(2026, 12, 2), depends_on=["A"])]
        self.assertTrue(any("before its dependency" in e for e in validate_tasks(tasks)))


class TestRendering(unittest.TestCase):
    def setUp(self):
        self.tasks = [
            Task("Design", date(2026, 12, 1), date(2026, 12, 5), progress=100),
            Task("Build", date(2026, 12, 6), date(2026, 12, 12), progress=50),
        ]

    def test_timeline(self):
        self.assertEqual(timeline(self.tasks), (date(2026, 12, 1), date(2026, 12, 12)))

    def test_ascii_contains_tasks_and_dates(self):
        out = render_ascii(self.tasks)
        self.assertIn("Design", out)
        self.assertIn("Build", out)
        self.assertIn("2026-12-01", out)
        self.assertIn("2026-12-12", out)
        self.assertIn("#", out)  # completed portion

    def test_ascii_empty(self):
        self.assertEqual(render_ascii([]), "no tasks")

    def test_svg_structure(self):
        svg = render_svg(self.tasks, title="Demo plan")
        self.assertIn("<svg", svg)
        self.assertIn("Design", svg)
        self.assertIn("<rect", svg)
        self.assertIn("Demo plan", svg)
        self.assertIn("2026-12-01", svg)

    def test_svg_empty_rejected(self):
        with self.assertRaises(ValueError):
            render_svg([])

    def test_svg_escapes_names(self):
        tasks = [Task("A & B <test>", date(2026, 12, 1), date(2026, 12, 2))]
        svg = render_svg(tasks)
        self.assertIn("A &amp; B &lt;test&gt;", svg)
        self.assertNotIn("A & B", svg)


class TestCriticalPath(unittest.TestCase):
    def test_longest_chain(self):
        tasks = [
            Task("Design", date(2026, 12, 1), date(2026, 12, 5)),
            Task("Build", date(2026, 12, 6), date(2026, 12, 12), depends_on=["Design"]),
            Task("Test", date(2026, 12, 13), date(2026, 12, 15), depends_on=["Build"]),
            Task("Docs", date(2026, 12, 6), date(2026, 12, 8), depends_on=["Design"]),
        ]
        chain, days = critical_path(tasks)
        self.assertEqual(chain, ["Design", "Build", "Test"])
        self.assertEqual(days, 5 + 7 + 3)

    def test_single_task(self):
        tasks = [Task("Solo", date(2026, 12, 1), date(2026, 12, 4))]
        chain, days = critical_path(tasks)
        self.assertEqual(chain, ["Solo"])
        self.assertEqual(days, 4)

    def test_cycle_raises(self):
        tasks = [Task("A", date(2026, 12, 1), date(2026, 12, 2), depends_on=["B"]),
                 Task("B", date(2026, 12, 3), date(2026, 12, 4), depends_on=["A"])]
        with self.assertRaises(ValueError):
            critical_path(tasks)


class TestCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = _write(self.tmp.name, "plan.json", json.dumps(TASKS_JSON))

    def tearDown(self):
        self.tmp.cleanup()

    def test_render_ascii(self):
        self.assertEqual(main(["render", str(self.path)]), 0)

    def test_render_svg_writes_file(self):
        out = Path(self.tmp.name) / "chart.svg"
        self.assertEqual(main(["render", str(self.path), "--svg", str(out)]), 0)
        self.assertIn("<svg", out.read_text(encoding="utf-8"))

    def test_validate_ok(self):
        self.assertEqual(main(["validate", str(self.path)]), 0)

    def test_validate_bad_plan(self):
        bad = _write(self.tmp.name, "bad.json", json.dumps(
            [{"name": "X", "start": "2026-12-05", "end": "2026-12-01"}]))
        self.assertEqual(main(["validate", str(bad)]), 1)

    def test_critical(self):
        self.assertEqual(main(["critical", str(self.path)]), 0)

    def test_missing_file(self):
        self.assertEqual(main(["render", str(Path(self.tmp.name) / "nope.json")]), 2)


if __name__ == "__main__":
    unittest.main()
