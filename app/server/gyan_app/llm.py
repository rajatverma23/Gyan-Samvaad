"""The answer-writing model, behind an OpenAI-style API (vLLM)."""

import re

import httpx2


class LLMUnavailable(Exception):
    """The model server did not give a usable answer."""


class LLM:
    def __init__(self, base_url: str, model: str, timeout: float = 30):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def complete(self, messages: list[dict]) -> str:
        """The model's final answer. Its reasoning is never returned."""
        request = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.2,
            "max_tokens": 2000,  # includes the reasoning
            "reasoning_effort": "low",
        }
        try:
            response = httpx2.post(f"{self.base_url}/chat/completions", json=request, timeout=self.timeout)
            response.raise_for_status()
            choice = response.json()["choices"][0]
            text = choice["message"]["content"] or ""
            cut_off = choice.get("finish_reason") == "length"
        except (httpx2.HTTPError, httpx2.InvalidURL, KeyError, IndexError, TypeError, ValueError) as error:
            raise LLMUnavailable(f"{type(error).__name__}: {error}") from error
        # Some models put their reasoning in the answer itself
        text = re.sub(r"<think>.*?(</think>|$)", "", text, flags=re.S)
        text = text.rsplit("</think>", 1)[-1].strip()
        if cut_off or not text:
            raise LLMUnavailable("the answer was cut off" if cut_off else "the answer was empty")
        return text
