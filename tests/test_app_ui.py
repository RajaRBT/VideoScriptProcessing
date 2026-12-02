"""UI tests for Step 1 (script upload, extraction, and todo progress) using AppTest."""

from __future__ import annotations

import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP_PATH = str(Path(__file__).resolve().parents[1] / "streamlit_app.py")


class ScriptUploadAppTests(unittest.TestCase):
    def test_initial_load_shows_empty_state_and_todo_view(self) -> None:
        at = AppTest.from_file(APP_PATH, default_timeout=20).run()
        self.assertFalse(at.exception)
        self.assertTrue(any("Upload and extract script" in h.value for h in at.header))
        self.assertTrue(any("No script uploaded yet" in s.value for s in at.subheader))

        at.segmented_control(key="active_view").set_value("Todo progress").run()
        self.assertFalse(at.exception)
        self.assertTrue(any(m.label == "Completed" for m in at.metric))

    def test_load_sample_script_and_clear(self) -> None:
        at = AppTest.from_file(APP_PATH, default_timeout=20).run()
        at.button(key="load_sample_btn").click().run()
        self.assertFalse(at.exception)
        self.assertTrue(any(m.label == "Words" for m in at.metric))
        self.assertTrue(any("sample_rag_explainer.txt" in s.value for s in at.subheader))

        at.button(key="clear_script_btn").click().run()
        self.assertFalse(at.exception)
        self.assertTrue(any("No script uploaded yet" in s.value for s in at.subheader))

    def test_upload_srt_extracts_clean_text_and_filters(self) -> None:
        srt_bytes = (
            "1\n"
            "00:00:01,000 --> 00:00:03,000\n"
            "Welcome to Streamlit.\n\n"
            "2\n"
            "00:00:03,500 --> 00:00:06,000\n"
            "This lesson covers script extraction.\n"
        ).encode("utf-8")

        at = AppTest.from_file(APP_PATH, default_timeout=20).run()
        at.file_uploader(key="script_uploader").upload("lesson.srt", srt_bytes).run()
        self.assertFalse(at.exception)
        self.assertEqual(
            at.session_state["script_text"],
            "Welcome to Streamlit.\nThis lesson covers script extraction.",
        )

        at.text_input(key="script_search_input").set_value("extraction").run()
        self.assertFalse(at.exception)
        self.assertTrue(any("Showing 1 matching line(s)" in c.value for c in at.caption))


if __name__ == "__main__":
    unittest.main()
