"""Groq-backed Q&A and quiz generation services for uploaded video scripts."""

from __future__ import annotations

import json
import os
import re
from collections.abc import Iterator, Sequence
from typing import Any, Literal

from dotenv import load_dotenv
from groq import Groq
from pydantic import BaseModel, Field, ValidationError

from videoscriptprocessing.script_parser import sample_script_for_quiz, select_relevant_context

DEFAULT_MODEL = "llama-3.3-70b-versatile"
AVAILABLE_MODELS: tuple[str, ...] = (
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
    "meta-llama/llama-4-scout-17b-16e-instruct",
    "qwen/qwen3-32b",
)

QuestionType = Literal["multiple_choice", "true_false", "short_answer"]

QUESTION_TYPE_LABELS: dict[QuestionType, str] = {
    "multiple_choice": "Multiple choice",
    "true_false": "True / False",
    "short_answer": "Short answer",
}

_JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


class QuizQuestion(BaseModel):
    """A single validated quiz question generated from a script."""

    id: int = Field(ge=1)
    question_type: QuestionType
    question: str = Field(min_length=1)
    options: list[str] = Field(default_factory=list)
    correct_answer: str = Field(min_length=1)
    explanation: str = ""
    source_quote: str = ""


class Quiz(BaseModel):
    """A collection of quiz questions generated from a script."""

    title: str = "Script comprehension quiz"
    questions: list[QuizQuestion] = Field(min_length=1)


def resolve_api_key(user_key: str | None = None) -> str | None:
    """Resolve Groq API key from explicit input, ``.env``/env vars, or Streamlit secrets."""
    if user_key and user_key.strip():
        return user_key.strip()

    load_dotenv(override=False)
    env_key = os.getenv("GROQ_API_KEY", "").strip()
    if env_key:
        return env_key

    try:
        import streamlit as st

        secret_val = st.secrets.get("GROQ_API_KEY")
        if isinstance(secret_val, str) and secret_val.strip():
            return secret_val.strip()
    except Exception:
        # Secrets may be absent in unit tests or CLI contexts.
        pass

    return None


def create_groq_client(api_key: str) -> Groq:
    """Create a Groq API client instance."""
    return Groq(api_key=api_key)


def build_qa_messages(
    script_text: str,
    chat_history: Sequence[dict[str, str]],
    question: str,
) -> list[dict[str, str]]:
    """Construct chat completion messages grounded in the uploaded script."""
    context = select_relevant_context(script_text, question)
    system_prompt = (
        "You are a helpful video script assistant. Answer the user's question using ONLY "
        "the information present in the uploaded script below.\n"
        "- Be clear, concise, and well-structured.\n"
        "- Quote brief supporting phrases from the script when helpful.\n"
        "- If the script does not contain enough information to answer, state that clearly "
        "rather than guessing or inventing facts.\n\n"
        f"<uploaded_script>\n{context}\n</uploaded_script>"
    )
    messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
    for msg in chat_history[-10:]:
        role = msg.get("role")
        content = msg.get("content", "").strip()
        if role in {"user", "assistant"} and content:
            messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": question})
    return messages


def stream_script_answer(
    client: Groq,
    model: str,
    script_text: str,
    chat_history: Sequence[dict[str, str]],
    question: str,
) -> Iterator[str]:
    """Stream an answer to a user query grounded in the uploaded script."""
    messages = build_qa_messages(script_text, chat_history, question)
    stream = client.chat.completions.create(
        model=model,
        messages=messages,  # type: ignore[arg-type]
        temperature=0.2,
        max_tokens=1500,
        stream=True,
    )
    for chunk in stream:
        delta = chunk.choices[0].delta.content if chunk.choices else None
        if delta:
            yield delta


def _strip_json_fences(raw_text: str) -> str:
    cleaned = raw_text.strip()
    cleaned = _JSON_FENCE_RE.sub("", cleaned).strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        return cleaned[start : end + 1]
    return cleaned


def _normalize_question_type(raw_type: str) -> QuestionType:
    normalized = raw_type.strip().lower().replace("-", "_").replace(" ", "_")
    if normalized in {"mc", "mcq", "multiple_choice", "multiplechoice"}:
        return "multiple_choice"
    if normalized in {"tf", "true_false", "truefalse", "boolean"}:
        return "true_false"
    if normalized in {"short", "short_answer", "shortanswer", "open", "free_text"}:
        return "short_answer"
    return "multiple_choice"


def parse_quiz_payload(raw_text: str) -> Quiz:
    """Parse and validate LLM JSON output into a ``Quiz`` model."""
    json_str = _strip_json_fences(raw_text)
    try:
        payload: dict[str, Any] = json.loads(json_str)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Model returned invalid JSON for quiz: {exc}") from exc

    raw_questions = payload.get("questions")
    if not isinstance(raw_questions, list) or not raw_questions:
        raise ValueError("Quiz JSON did not contain any questions.")

    normalized_questions: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_questions, start=1):
        if not isinstance(item, dict):
            continue
        q_type = _normalize_question_type(str(item.get("question_type", "multiple_choice")))
        question_text = str(item.get("question", "")).strip()
        correct = str(item.get("correct_answer", "")).strip()
        explanation = str(item.get("explanation", "")).strip()
        source_quote = str(item.get("source_quote", "")).strip()

        raw_options = item.get("options")
        options = (
            [str(opt).strip() for opt in raw_options if str(opt).strip()]
            if isinstance(raw_options, list)
            else []
        )

        if q_type == "true_false":
            options = ["True", "False"]
            if correct.lower() in {"true", "t", "yes"}:
                correct = "True"
            elif correct.lower() in {"false", "f", "no"}:
                correct = "False"
            else:
                correct = "True"
        elif q_type == "multiple_choice":
            if len(options) < 2:
                # Fall back to short answer if model omitted options.
                q_type = "short_answer"
                options = []
            elif correct not in options:
                # Match case-insensitively or by leading letter/prefix before falling back.
                lowered = {opt.lower(): opt for opt in options}
                if correct.lower() in lowered:
                    correct = lowered[correct.lower()]
                else:
                    correct = options[0]
        else:
            options = []

        if not question_text or not correct:
            continue

        normalized_questions.append(
            {
                "id": idx,
                "question_type": q_type,
                "question": question_text,
                "options": options,
                "correct_answer": correct,
                "explanation": explanation,
                "source_quote": source_quote,
            }
        )

    try:
        return Quiz(
            title=str(payload.get("title") or "Script comprehension quiz").strip(),
            questions=[QuizQuestion(**q) for q in normalized_questions],
        )
    except ValidationError as exc:
        raise ValueError(f"Generated quiz failed validation: {exc}") from exc


def generate_quiz(
    client: Groq,
    model: str,
    script_text: str,
    *,
    num_questions: int = 5,
    difficulty: str = "Mixed",
    question_types: Sequence[QuestionType] = ("multiple_choice", "true_false"),
    topic_focus: str = "",
) -> Quiz:
    """Generate a structured quiz strictly from the uploaded video script."""
    selected_types = list(question_types) or ["multiple_choice"]
    sampled_script = sample_script_for_quiz(script_text)
    focus_clause = (
        f"Focus especially on this topic or instruction: {topic_focus.strip()}\n"
        if topic_focus.strip()
        else ""
    )

    system_prompt = (
        "You are an expert instructional designer creating a quiz strictly from a video script.\n"
        "Return ONLY valid JSON matching this exact structure:\n"
        "{\n"
        '  "title": "Short descriptive quiz title",\n'
        '  "questions": [\n'
        "    {\n"
        '      "id": 1,\n'
        '      "question_type": "multiple_choice" | "true_false" | "short_answer",\n'
        '      "question": "Clear question text",\n'
        '      "options": ["Option A", "Option B", "Option C", "Option D"],\n'
        '      "correct_answer": "Exact matching option text (or True/False, or concise ideal answer)",\n'
        '      "explanation": "Brief explanation citing why the answer is right",\n'
        '      "source_quote": "Short verbatim snippet from the script"\n'
        "    }\n"
        "  ]\n"
        "}\n"
        "Rules:\n"
        "- Ground every question and answer strictly in the script.\n"
        "- For multiple_choice: provide exactly 4 distinct plausible options and ensure "
        "correct_answer matches one of the options verbatim.\n"
        '- For true_false: set options to ["True", "False"] and correct_answer to "True" or "False".\n'
        "- For short_answer: set options to [] and provide a concise model answer in correct_answer."
    )

    user_prompt = (
        f"Generate {num_questions} questions at '{difficulty}' difficulty.\n"
        f"Allowed question_type values: {', '.join(selected_types)}.\n"
        f"{focus_clause}\n"
        f"<uploaded_script>\n{sampled_script}\n</uploaded_script>"
    )

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.3,
        max_tokens=3000,
        response_format={"type": "json_object"},
    )
    raw_content = response.choices[0].message.content or ""
    return parse_quiz_payload(raw_content)


def grade_short_answer(
    client: Groq,
    model: str,
    *,
    question: str,
    expected_answer: str,
    user_answer: str,
    script_text: str,
) -> tuple[bool, str]:
    """Evaluate a user's short-answer response against the model answer and script."""
    if not user_answer.strip():
        return False, "No answer was submitted."

    context = select_relevant_context(script_text, f"{question} {expected_answer}", max_chars=8000)
    prompt = (
        "Grade the student's short answer against the expected answer and script excerpt.\n"
        'Return ONLY JSON: {"is_correct": true/false, "feedback": "1-2 sentence feedback"}.\n\n'
        f"Question: {question}\n"
        f"Expected answer: {expected_answer}\n"
        f"Student answer: {user_answer}\n\n"
        f"Script context:\n{context}"
    )
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=300,
            response_format={"type": "json_object"},
        )
        data = json.loads(_strip_json_fences(response.choices[0].message.content or "{}"))
        return bool(data.get("is_correct", False)), str(
            data.get("feedback", "Evaluated against script reference.")
        )
    except Exception:
        normalized_user = user_answer.strip().lower()
        normalized_expected = expected_answer.strip().lower()
        is_match = normalized_user in normalized_expected or normalized_expected in normalized_user
        return is_match, f"Reference answer: {expected_answer}"


def quiz_to_markdown(quiz: Quiz, *, include_answers: bool = True) -> str:
    """Format a quiz as clean Markdown for download or sharing."""
    lines = [f"# {quiz.title}", ""]
    for q in quiz.questions:
        lines.append(f"## {q.id}. {q.question}")
        if q.options:
            for idx, opt in enumerate(q.options):
                label = chr(ord("A") + idx)
                lines.append(f"- **{label}.** {opt}")
        else:
            lines.append("- *Short answer*")
        if include_answers:
            lines.append("")
            lines.append(f"**Answer:** {q.correct_answer}")
            if q.explanation:
                lines.append(f"**Explanation:** {q.explanation}")
            if q.source_quote:
                lines.append(f"> \"{q.source_quote}\"")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def quiz_to_json(quiz: Quiz) -> str:
    """Serialize a quiz as formatted JSON."""
    return quiz.model_dump_json(indent=2)
