"""Parse plain-text todo.txt progress items for display in the Streamlit UI."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class TodoItem:
    """A single bullet item from todo.txt."""

    phase: str
    text: str
    done: bool


@dataclass(frozen=True, slots=True)
class TodoSummary:
    """Parsed phases and completion counts from todo.txt."""

    items: list[TodoItem]
    done_count: int
    total_count: int


def parse_todo_text(raw_text: str) -> TodoSummary:
    """Parse phase headings and ``- [DONE]`` / ``- [PENDING]`` bullet points."""
    items: list[TodoItem] = []
    current_phase = "General"

    for raw_line in raw_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("VIDEO SCRIPT STUDIO"):
            continue
        if line.startswith("- [DONE]"):
            items.append(
                TodoItem(
                    phase=current_phase,
                    text=line.removeprefix("- [DONE]").strip(),
                    done=True,
                )
            )
        elif line.startswith("- [PENDING]"):
            items.append(
                TodoItem(
                    phase=current_phase,
                    text=line.removeprefix("- [PENDING]").strip(),
                    done=False,
                )
            )
        elif line.startswith("- "):
            items.append(
                TodoItem(
                    phase=current_phase,
                    text=line.removeprefix("- ").strip(),
                    done=False,
                )
            )
        else:
            current_phase = line

    done_count = sum(1 for item in items if item.done)
    return TodoSummary(items=items, done_count=done_count, total_count=len(items))


def load_todo_summary(todo_path: Path) -> TodoSummary:
    """Load and parse ``todo.txt`` from disk if it exists."""
    if not todo_path.is_file():
        return TodoSummary(items=[], done_count=0, total_count=0)
    return parse_todo_text(todo_path.read_text(encoding="utf-8"))
