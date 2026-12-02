"""Utilities for extracting and preparing uploaded video scripts."""

from __future__ import annotations

import io
import math
import re
from dataclasses import dataclass

from docx import Document
from pypdf import PdfReader

SUPPORTED_EXTENSIONS: tuple[str, ...] = ("txt", "md", "srt", "vtt", "pdf", "docx")

_SRT_TIMING_RE = re.compile(
    r"^\d{1,2}:\d{2}:\d{2}[,.]\d{3}\s*-->\s*\d{1,2}:\d{2}:\d{2}[,.]\d{3}.*$"
)
_VTT_TIMING_RE = re.compile(
    r"^(?:\d{1,2}:)?\d{2}:\d{2}\.\d{3}\s*-->\s*(?:\d{1,2}:)?\d{2}:\d{2}\.\d{3}.*$"
)
_VTT_VOICE_RE = re.compile(r"<v\s+([^>]+)>")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WORD_RE = re.compile(r"[A-Za-z0-9']+")


@dataclass(frozen=True, slots=True)
class ScriptStats:
    """Summary metrics for an extracted script."""

    characters: int
    words: int
    lines: int
    estimated_minutes: float


def _decode_bytes(raw_bytes: bytes) -> str:
    """Decode text bytes using common encodings without failing on BOM or Latin-1."""
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("utf-8", errors="replace")


def _clean_subtitle_lines(lines: list[str], *, is_vtt: bool) -> str:
    """Strip subtitle cue indices, timestamps, headers, and markup tags."""
    cleaned: list[str] = []
    skip_header = is_vtt

    for raw_line in lines:
        line = raw_line.strip()
        if skip_header:
            if not line:
                skip_header = False
                continue
            if line.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")):
                continue
            skip_header = False

        if not line:
            continue
        if line.isdigit():
            continue
        if _SRT_TIMING_RE.match(line) or _VTT_TIMING_RE.match(line):
            continue
        if line.startswith(("NOTE ", "STYLE", "REGION")):
            continue

        if is_vtt:
            line = _VTT_VOICE_RE.sub(r"\1: ", line)
        line = _HTML_TAG_RE.sub("", line).strip()
        if not line:
            continue

        # Collapse duplicate consecutive captions common in auto-generated VTT/SRT files.
        if not cleaned or cleaned[-1] != line:
            cleaned.append(line)

    return "\n".join(cleaned)


def _extract_pdf_text(raw_bytes: bytes) -> str:
    reader = PdfReader(io.BytesIO(raw_bytes))
    pages = [(page.extract_text() or "").strip() for page in reader.pages]
    return "\n\n".join(page for page in pages if page)


def _extract_docx_text(raw_bytes: bytes) -> str:
    document = Document(io.BytesIO(raw_bytes))
    blocks: list[str] = [p.text.strip() for p in document.paragraphs if p.text.strip()]
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                blocks.append(" | ".join(cells))
    return "\n\n".join(blocks)


def parse_uploaded_script(filename: str, raw_bytes: bytes) -> str:
    """Extract normalized plain text from an uploaded script file.

    Supports ``.txt``, ``.md``, ``.srt``, ``.vtt``, ``.pdf``, and ``.docx``.
    """
    if not raw_bytes:
        raise ValueError("The uploaded file is empty.")

    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(f".{ext}" for ext in SUPPORTED_EXTENSIONS)
        raise ValueError(
            f"Unsupported file type '.{extension}'. Please upload one of: {supported}."
        )

    if extension in {"txt", "md"}:
        text = _decode_bytes(raw_bytes)
    elif extension == "srt":
        text = _clean_subtitle_lines(_decode_bytes(raw_bytes).splitlines(), is_vtt=False)
    elif extension == "vtt":
        text = _clean_subtitle_lines(_decode_bytes(raw_bytes).splitlines(), is_vtt=True)
    elif extension == "pdf":
        text = _extract_pdf_text(raw_bytes)
    else:
        text = _extract_docx_text(raw_bytes)

    normalized = re.sub(r"\n{3,}", "\n\n", text.replace("\r\n", "\n").replace("\r", "\n")).strip()
    if not normalized:
        raise ValueError("No readable text could be extracted from the uploaded script.")
    return normalized


def compute_script_stats(text: str) -> ScriptStats:
    """Calculate character, word, line, and speaking-time statistics for a script."""
    stripped = text.strip()
    if not stripped:
        return ScriptStats(characters=0, words=0, lines=0, estimated_minutes=0.0)

    words = len(stripped.split())
    lines = len([line for line in stripped.splitlines() if line.strip()])
    # Typical video narration averages ~150 words per minute.
    estimated_minutes = round(words / 150.0, 1)
    return ScriptStats(
        characters=len(stripped),
        words=words,
        lines=lines,
        estimated_minutes=estimated_minutes,
    )


def select_relevant_context(text: str, query: str, max_chars: int = 24000) -> str:
    """Return full script when within budget, or top keyword-matching chunks in order."""
    if len(text) <= max_chars:
        return text

    chunk_size = 1800
    overlap = 200
    step = chunk_size - overlap
    chunks: list[tuple[int, str]] = []
    for idx, start in enumerate(range(0, len(text), step)):
        chunk = text[start : start + chunk_size]
        if chunk.strip():
            chunks.append((idx, chunk))

    query_terms = {term.lower() for term in _WORD_RE.findall(query) if len(term) > 2}
    if not query_terms:
        return sample_script_for_quiz(text, max_chars=max_chars)

    scored: list[tuple[int, int, str]] = []
    for idx, chunk in chunks:
        chunk_terms = {term.lower() for term in _WORD_RE.findall(chunk)}
        score = len(query_terms & chunk_terms)
        scored.append((score, idx, chunk))

    # Always include the opening chunk for framing, then highest-scoring chunks.
    budget = max_chars
    selected: dict[int, str] = {}
    if chunks:
        first_idx, first_chunk = chunks[0]
        selected[first_idx] = first_chunk
        budget -= len(first_chunk)

    for _score, idx, chunk in sorted(scored, key=lambda item: (-item[0], item[1])):
        if idx in selected:
            continue
        if len(chunk) + 12 > budget:
            continue
        selected[idx] = chunk
        budget -= len(chunk) + 12

    ordered = [selected[idx] for idx in sorted(selected)]
    return "\n\n[...]\n\n".join(ordered)


def sample_script_for_quiz(text: str, max_chars: int = 24000) -> str:
    """Evenly sample sections across long scripts so quiz questions span the whole video."""
    if len(text) <= max_chars:
        return text

    num_slices = 4
    slice_len = max(1000, math.floor((max_chars - 60) / num_slices))
    max_start = max(0, len(text) - slice_len)
    sections: list[str] = []
    for i in range(num_slices):
        start = round((max_start * i) / (num_slices - 1)) if num_slices > 1 else 0
        sections.append(text[start : start + slice_len].strip())
    return "\n\n[...]\n\n".join(sections)
