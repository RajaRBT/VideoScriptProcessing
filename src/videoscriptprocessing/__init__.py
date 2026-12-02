"""VideoScriptProcessing package."""

from videoscriptprocessing.llm_service import (
    AVAILABLE_MODELS,
    DEFAULT_MODEL,
    QUESTION_TYPE_LABELS,
    Quiz,
    QuizQuestion,
    create_groq_client,
    generate_quiz,
    grade_short_answer,
    quiz_to_json,
    quiz_to_markdown,
    resolve_api_key,
    stream_script_answer,
)
from videoscriptprocessing.script_parser import (
    SUPPORTED_EXTENSIONS,
    ScriptStats,
    compute_script_stats,
    parse_uploaded_script,
)

__all__ = [
    "AVAILABLE_MODELS",
    "DEFAULT_MODEL",
    "QUESTION_TYPE_LABELS",
    "Quiz",
    "QuizQuestion",
    "SUPPORTED_EXTENSIONS",
    "ScriptStats",
    "compute_script_stats",
    "create_groq_client",
    "generate_quiz",
    "grade_short_answer",
    "main",
    "parse_uploaded_script",
    "quiz_to_json",
    "quiz_to_markdown",
    "resolve_api_key",
    "stream_script_answer",
]


def main() -> None:
    """CLI entry point."""
    print("Run the live app with: streamlit run streamlit_app.py")
