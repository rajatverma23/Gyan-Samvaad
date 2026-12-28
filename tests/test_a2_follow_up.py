"""A2: the follow-up suggestion must survive the 0.72 threshold."""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

BACKEND = Path(__file__).resolve().parents[1] / "yoga_models" / "yoga_rag_app_no_mongo_ii_eng_hin_latest"


def load(name, stubs):
    with patch.dict(sys.modules, stubs):
        spec = importlib.util.spec_from_file_location(name, BACKEND / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


# No model is needed, so the heavy libraries are replaced while loading.
rag = load(
    "rag_engine_yoga_sutras",
    {name: MagicMock() for name in ("torch", "transformers", "sentence_transformers", "faiss", "ddgs")},
)

engine = object.__new__(rag.YogaSutraRAGEngine)  # skip __init__, which loads models
engine.embedder = SimpleNamespace(encode=lambda texts, **kwargs: np.ones((1, 4)))

messages = ModuleType("langchain.messages")
messages.HumanMessage = messages.AIMessage = SimpleNamespace
messages.AnyMessage = messages.SystemMessage = object
engine_module = ModuleType("rag_engine_yoga_sutras")
engine_module.YogaSutraRAGEngine = lambda: engine

chatbot = load(
    "chatbot_yoga_sutras",
    {
        **{name: MagicMock() for name in ("langchain", "langgraph", "langgraph.graph", "langgraph.checkpoint",
                                          "langgraph.checkpoint.memory", "prompt_yoga_sutras")},
        "langchain.messages": messages,
        "rag_engine_yoga_sutras": engine_module,
    },
)


def entry(name):
    return {
        "question": f"{name} question?",
        "hindi_question": f"{name} प्रश्न?",
        "answer": f"{name} answer",
        "hindi_answer": f"{name} उत्तर",
        "sanskrit": f"{name} संस्कृत",
        "romanised_sanskrit": f"{name} sutram",
        "reference": "https://example.org/x Page Number: 1 Sutra Number: 1.1",
    }


class FakeIndex:
    def __init__(self, score):
        self.score = score

    def search(self, query, k):
        return np.array([[self.score]]), np.array([[0]])


def ask(top_score, second_score, lang="English"):
    """Run retrieval and formatting with one match of the given score in each book."""
    engine.yoga_stores = {"patanjali": FakeIndex(top_score), "hatha": FakeIndex(second_score)}
    engine.yoga_metadata = {"patanjali": [entry("Top")], "hatha": [entry("Second")]}
    state = {"input_msg": "a question", "lang": lang}
    state.update(chatbot.retrieve_yoga_texts(state))
    return chatbot.generate_answer(state)["messages"][0].content


@pytest.mark.parametrize("lang, answer, suggestion", [
    ("English", "Top answer", "You might also want to ask:\nSecond question?"),
    ("Hindi", "Top उत्तर", "आप यह भी पूछ सकते हैं:\nSecond प्रश्न?"),
])
@pytest.mark.parametrize("second_score", [0.60, 0.75])
def test_suggestion_after_answer(lang, answer, suggestion, second_score):
    reply = ask(0.80, second_score, lang)
    assert reply.startswith(answer)
    assert suggestion in reply


def test_suggestion_after_apology():
    reply = ask(0.65, 0.60)
    assert "couldn't find relevant information" in reply
    assert "You might also want to ask:\nSecond question?" in reply


def test_no_answer_below_threshold():
    reply = ask(0.65, 0.60)
    for hidden in ("Top answer", "Top sutram", "Reference:", "example.org"):
        assert hidden not in reply
