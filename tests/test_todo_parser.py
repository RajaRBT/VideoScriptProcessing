"""Unit tests for todo.txt parser."""

from __future__ import annotations

import unittest
from pathlib import Path

from videoscriptprocessing.todo_parser import load_todo_summary, parse_todo_text


class TodoParserTests(unittest.TestCase):
    def test_parse_todo_text_counts_done_and_pending(self) -> None:
        sample = (
            "VIDEO SCRIPT STUDIO - TODO LIST\n\n"
            "Phase 1: Setup\n"
            "- [DONE] Task one\n"
            "- [PENDING] Task two\n\n"
            "Phase 2: Build\n"
            "- [DONE] Task three\n"
        )
        summary = parse_todo_text(sample)
        self.assertEqual(summary.done_count, 2)
        self.assertEqual(summary.total_count, 3)
        self.assertEqual(summary.items[0].phase, "Phase 1: Setup")
        self.assertTrue(summary.items[0].done)
        self.assertFalse(summary.items[1].done)
        self.assertEqual(summary.items[2].phase, "Phase 2: Build")

    def test_load_repo_todo_file(self) -> None:
        todo_path = Path(__file__).resolve().parents[1] / "todo.txt"
        summary = load_todo_summary(todo_path)
        self.assertGreater(summary.total_count, 0)
        self.assertGreater(summary.done_count, 0)


if __name__ == "__main__":
    unittest.main()
