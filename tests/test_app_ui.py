"""UI behavior tests using Streamlit AppTest."""

from __future__ import annotations

import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from streamlit.testing.v1 import AppTest

from videoscriptprocessing.llm_service import Quiz, QuizQuestion

APP_PATH = str(Path(__file__).resolve().parents[1] / "streamlit_app.py")


class StreamlitAppTests(unittest.TestCase):
    def test_initial_load_renders_without_errors(self) -> None:
        at = AppTest.from_file(APP_PATH, default_timeout=10).run()
        self.assertFalse(at.exception)
        self.assertTrue(any("Script Q&A" in h.value for h in at.header))

    def test_load_sample_script_and_switch_modes(self) -> None:
        at = AppTest.from_file(APP_PATH, default_timeout=10).run()
        at.button(key="load_sample_btn").click().run()
        self.assertFalse(at.exception)
        self.assertTrue(len(at.chat_input) == 1)

        at.segmented_control(key="workspace_mode").set_value("Script preview").run()
        self.assertFalse(at.exception)
        self.assertTrue(any(m.label == "Words" for m in at.metric))

    def test_upload_script_and_generate_and_grade_quiz(self) -> None:
        sample_quiz = Quiz(
            title="Uploaded Script Quiz",
            questions=[
                QuizQuestion(
                    id=1,
                    question_type="multiple_choice",
                    question="What is the topic of the script?",
                    options=["Streamlit", "Databases", "Networking", "Compilers"],
                    correct_answer="Streamlit",
                    explanation="The script explains Streamlit.",
                    source_quote="This script is about Streamlit.",
                ),
                QuizQuestion(
                    id=2,
                    question_type="true_false",
                    question="The script mentions Python.",
                    options=["True", "False"],
                    correct_answer="True",
                    explanation="Python is mentioned.",
                    source_quote="Built with Python.",
                ),
            ],
        )

        with (
            patch("streamlit_app.resolve_api_key", return_value="gsk_test_key"),
            patch("streamlit_app.get_cached_groq_client", return_value=MagicMock()),
            patch("streamlit_app.generate_quiz", return_value=sample_quiz),
        ):
            at = AppTest.from_file(APP_PATH, default_timeout=10).run()
            at.file_uploader(key="script_uploader").upload(
                "demo.txt",
                b"This script is about Streamlit. Built with Python.",
            ).run()
            self.assertFalse(at.exception)

            at.segmented_control(key="workspace_mode").set_value("Quiz studio").run()
            self.assertFalse(at.exception)

            at.button(key="quiz_generator_form" if False else "FormSubmitter:quiz_generator_form-Generate quiz").click().run()
            self.assertFalse(at.exception)
            self.assertTrue(any("Uploaded Script Quiz" in s.value for s in at.subheader))

            version = at.session_state["quiz_version"]
            at.radio(key=f"quiz_ans_{version}_1").set_value("Streamlit").run()
            at.radio(key=f"quiz_ans_{version}_2").set_value("True").run()
            at.button(key="grade_quiz_btn").click().run()
            self.assertFalse(at.exception)
            self.assertTrue(any(m.label == "Score" and m.value == "2 / 2" for m in at.metric))


if __name__ == "__main__":
    unittest.main()
