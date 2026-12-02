"""VideoScriptProcessing package."""

from videoscriptprocessing.script_parser import (
    SUPPORTED_EXTENSIONS,
    ScriptStats,
    compute_script_stats,
    parse_uploaded_script,
)

__all__ = [
    "SUPPORTED_EXTENSIONS",
    "ScriptStats",
    "compute_script_stats",
    "main",
    "parse_uploaded_script",
]


def main() -> None:
    """CLI entry point."""
    print("Run the live app with: streamlit run streamlit_app.py")
