"""Unit tests for Groq Q&A and quiz generation logic."""

from __future__ import annotations

import json
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

from videoscriptprocessing.llm_service import (
    build_qa_messages,
    generate_quiz,
    grade_short_answer,
    parse_quiz_payload,
    quiz_to_json,
    quiz_to_markdown,
    stream_script_answer,
)


class LlmServiceTests(unittest.TestCase):
    def test_parse_quiz_payload_handles_fences_and_normalization(self) -> None:
        raw = """```json
        {
          "title": "RAG Basics Quiz",
          "questions": [
            {
              "id": 1,
              "question_type": "mcq",
              "question": "What does RAG stand for?",
              "options": [
                "Retrieval-Augmented Generation",
                "Random Answer Generator",
                "Rapid API Gateway",
                "Recursive Agent Graph"
              ],
              "correct_answer": "retrieval-augmented generation",
              "explanation": "RAG stands for Retrieval-Augmented Generation.",
              "source_quote": "breaking down Retrieval-Augmented Generation, or RAG"
            },
            {
              "id": 2,
              "question_type": "boolean",
              "question": "RAG requires retraining the model.",
              "options": [],
              "correct_answer": "false",
              "explanation": "It grounds responses without retraining."
            }
          ]
        }
        ```"""
        quiz = parse_quiz_payload(raw)
        self.assertEqual(quiz.title, "RAG Basics Quiz")
        self.assertEqual(len(quiz.questions), 2)
        self.assertEqual(quiz.questions[0].question_type, "multiple_choice")
        self.assertEqual(quiz.questions[0].correct_answer, "Retrieval-Augmented Generation")
        self.assertEqual(quiz.questions[1].question_type, "true_false")
        self.assertEqual(quiz.questions[1].options, ["True", "False"])
        self.assertEqual(quiz.questions[1].correct_answer, "False")

    def test_parse_quiz_payload_rejects_invalid_json(self) -> None:
        with self.assertRaises(ValueError):
            parse_quiz_payload("not json at all")

    def test_build_qa_messages_includes_script_and_history(self) -> None:
        msgs = build_qa_messages(
            "Script body here.",
            [{"role": "user", "content": "Hi"}, {"role": "assistant", "content": "Hello"}],
            "What is this about?",
        )
        self.assertEqual(msgs[0]["role"], "system")
        self.assertIn("Script body here.", msgs[0]["content"])
        self.assertEqual(msgs[-1], {"role": "user", "content": "What is this about?"})

    def test_stream_script_answer_yields_deltas(self) -> None:
        chunk1 = SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content="Hello "))])
        chunk2 = SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content="world"))])
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = iter([chunk1, chunk2])

        tokens = list(
            stream_script_answer(
                mock_client,
                "llama-3.3-70b-versatile",
                "Sample script",
                [],
                "Say hi",
            )
        )
        self.assertEqual("".join(tokens), "Hello world")

    def test_generate_quiz_and_export(self) -> None:
        payload = {
            "title": "Test Quiz",
            "questions": [
                {
                    "id": 1,
                    "question_type": "multiple_choice",
                    "question": "Which step embeds chunks?",
                    "options": ["Indexing", "Printing", "Compressing", "Deleting"],
                    "correct_answer": "Indexing",
                    "explanation": "Indexing converts chunks to vector embeddings.",
                    "source_quote": "Indexing: You split your documents",
                }
            ],
        }
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))]
        )

        quiz = generate_quiz(mock_client, "llama-3.3-70b-versatile", "Indexing script")
        self.assertEqual(quiz.title, "Test Quiz")
        md_no_ans = quiz_to_markdown(quiz, include_answers=False)
        self.assertNotIn("**Answer:**", md_no_ans)
        md_with_ans = quiz_to_markdown(quiz, include_answers=True)
        self.assertIn("**Answer:** Indexing", md_with_ans)
        self.assertIn('"title": "Test Quiz"', quiz_to_json(quiz))

    def test_grade_short_answer_with_mock_and_fallback(self) -> None:
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content='{"is_correct": true, "feedback": "Accurate summary."}'
                    )
                )
            ]
        )
        ok, fb = grade_short_answer(
            mock_client,
            "llama-3.3-70b-versatile",
            question="What is RAG?",
            expected_answer="Retrieval-Augmented Generation",
            user_answer="Retrieval-Augmented Generation",
            script_text="RAG stands for Retrieval-Augmented Generation.",
        )
        self.assertTrue(ok)
        self.assertEqual(fb, "Accurate summary.")

        mock_client.chat.completions.create.side_effect = RuntimeError("network down")
        ok_fb, msg_fb = grade_short_answer(
            mock_client,
            "llama-3.3-70b-versatile",
            question="What is RAG?",
            expected_answer="Retrieval-Augmented Generation",
            user_answer="Retrieval-Augmented Generation",
            script_text="RAG",
        )
        self.assertTrue(ok_fb)
        self.assertIn("Reference answer:", msg_fb)


if __name__ == "__main__":
    unittest.main()
