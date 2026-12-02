"""VideoScriptProcessing package."""

from videoscriptprocessing.script_parser import (
    SUPPORTED_EXTENSIONS,
    ScriptStats,
    compute_script_stats,
    parse_uploaded_script,
)
from videoscriptprocessing.todo_parser import (
    TodoItem,
    TodoSummary,
    load_todo_summary,
    parse_todo_text,
)

__all__ = [
    "SUPPORTED_EXTENSIONS",
    "ScriptStats",
    "TodoItem",
    "TodoSummary",
    "compute_script_stats",
    "load_todo_summary",
    "main",
    "parse_todo_text",
    "parse_uploaded_script",
]


def main() -> None:
    """CLI entry point."""
    print("Run the live app with: streamlit run streamlit_app.py")
