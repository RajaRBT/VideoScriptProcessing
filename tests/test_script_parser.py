"""Unit tests for script parsing and context selection."""

from __future__ import annotations

import io
import unittest

from docx import Document

from videoscriptprocessing.script_parser import (
    compute_script_stats,
    parse_uploaded_script,
    sample_script_for_quiz,
    select_relevant_context,
)


class ScriptParserTests(unittest.TestCase):
    def test_parse_txt_and_md_with_bom(self) -> None:
        raw = "\ufeffHello world.\r\n\r\n\r\nSecond paragraph.".encode("utf-8")
        result = parse_uploaded_script("script.txt", raw)
        self.assertEqual(result, "Hello world.\n\nSecond paragraph.")

        md = parse_uploaded_script("notes.md", b"# Title\nBody text")
        self.assertEqual(md, "# Title\nBody text")

    def test_parse_srt_strips_indices_timestamps_and_html(self) -> None:
        srt = (
            "1\n"
            "00:00:01,000 --> 00:00:03,500\n"
            "<i>Welcome</i> to the video.\n\n"
            "2\n"
            "00:00:04,000 --> 00:00:07,000\n"
            "<i>Welcome</i> to the video.\n\n"
            "3\n"
            "00:00:07,500 --> 00:00:10,000\n"
            "Today we cover RAG.\n"
        ).encode("utf-8")
        result = parse_uploaded_script("captions.srt", srt)
        self.assertEqual(result, "Welcome to the video.\nToday we cover RAG.")

    def test_parse_vtt_strips_headers_and_formats_speakers(self) -> None:
        vtt = (
            "WEBVTT\n"
            "Kind: captions\n"
            "Language: en\n\n"
            "00:00.000 --> 00:03.200 align:start position:0%\n"
            "<v Host>Hello everyone!</v>\n\n"
            "00:03.500 --> 00:06.000\n"
            "Let us begin.\n"
        ).encode("utf-8")
        result = parse_uploaded_script("captions.vtt", vtt)
        self.assertEqual(result, "Host: Hello everyone!\nLet us begin.")

    def test_parse_docx_extracts_paragraphs_and_tables(self) -> None:
        doc = Document()
        doc.add_paragraph("Intro narration line.")
        table = doc.add_table(rows=1, cols=2)
        table.rows[0].cells[0].text = "Scene 1"
        table.rows[0].cells[1].text = "Opening shot"
        buf = io.BytesIO()
        doc.save(buf)

        result = parse_uploaded_script("script.docx", buf.getvalue())
        self.assertIn("Intro narration line.", result)
        self.assertIn("Scene 1 | Opening shot", result)

    def test_parse_errors_on_empty_or_unsupported(self) -> None:
        with self.assertRaises(ValueError):
            parse_uploaded_script("empty.txt", b"")
        with self.assertRaises(ValueError):
            parse_uploaded_script("video.mp4", b"binary")

    def test_stats_and_context_selection(self) -> None:
        stats = compute_script_stats("one two three\nfour five six")
        self.assertEqual(stats.words, 6)
        self.assertEqual(stats.lines, 2)

        long_text = ("alpha intro section. " * 200) + ("quantum embeddings secret. " * 120)
        selected = select_relevant_context(long_text, "quantum embeddings", max_chars=4000)
        self.assertIn("quantum embeddings", selected)
        self.assertLessEqual(len(selected), 4100)

        sampled = sample_script_for_quiz(long_text, max_chars=4000)
        self.assertLessEqual(len(sampled), 4100)


if __name__ == "__main__":
    unittest.main()
