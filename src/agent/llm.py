"""Thin provider layer: embeddings and one chat turn with tools, for Gemini or OpenAI.

The agent loop (agent.py) only talks to this interface, so switching provider is a
setting, not a rewrite.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field

import numpy as np

from agent.config import Settings


RETRY_WAITS = (5, 15, 30, 60)


def _with_retry(fn):
    """Retry on rate limits and temporary overload (429 / 5xx) with growing waits."""
    for attempt, wait in enumerate((*RETRY_WAITS, None)):
        try:
            return fn()
        except Exception as exc:  # provider SDKs raise different classes for the same HTTP codes
            status = getattr(exc, "code", None) or getattr(exc, "status_code", None)
            if wait is None or status not in (429, 500, 502, 503, 504):
                raise
            time.sleep(wait)


@dataclass
class ToolCall:
    name: str
    arguments: dict
    call_id: str = ""


@dataclass
class ChatTurn:
    text: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    raw: object = None  # provider message, kept to replay the conversation


class LLM:
    def __init__(self, settings: Settings):
        self.settings = settings
        if settings.provider == "gemini":
            from google import genai

            self._client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        else:
            from openai import OpenAI

            self._client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])

    # ------------------------------------------------------------ embeddings

    def embed(self, texts: list[str], is_query: bool = False) -> np.ndarray:
        if self.settings.provider == "gemini":
            from google.genai import types

            task = "RETRIEVAL_QUERY" if is_query else "RETRIEVAL_DOCUMENT"
            vectors = []
            for start in range(0, len(texts), 50):
                result = self._client.models.embed_content(
                    model=self.settings.embedding_model,
                    contents=texts[start:start + 50],
                    config=types.EmbedContentConfig(task_type=task, output_dimensionality=768),
                )
                vectors.extend(e.values for e in result.embeddings)
        else:
            result = self._client.embeddings.create(model=self.settings.embedding_model, input=texts)
            vectors = [d.embedding for d in result.data]
        matrix = np.asarray(vectors, dtype=np.float32)
        return matrix / np.linalg.norm(matrix, axis=1, keepdims=True)

    # ------------------------------------------------------------ chat

    def chat(self, system: str, history: list, tools: list[dict]) -> ChatTurn:
        call = self._chat_gemini if self.settings.provider == "gemini" else self._chat_openai
        return _with_retry(lambda: call(system, history, tools))

    def user_message(self, text: str):
        if self.settings.provider == "gemini":
            from google.genai import types

            return types.Content(role="user", parts=[types.Part.from_text(text=text)])
        return {"role": "user", "content": text}

    def tool_results(self, turn: ChatTurn, results: list[tuple[ToolCall, dict]]) -> list:
        """Messages to append after a turn with tool calls."""
        if self.settings.provider == "gemini":
            from google.genai import types

            parts = [types.Part.from_function_response(name=call.name, response=result) for call, result in results]
            return [turn.raw, types.Content(role="user", parts=parts)]
        messages = [turn.raw]
        for call, result in results:
            messages.append({"role": "tool", "tool_call_id": call.call_id, "content": json.dumps(result, ensure_ascii=False, default=str)})
        return messages

    def _chat_gemini(self, system: str, history: list, tools: list[dict]) -> ChatTurn:
        from google.genai import types

        declarations = [types.FunctionDeclaration(name=t["name"], description=t["description"], parameters=t["parameters"]) for t in tools]
        response = self._client.models.generate_content(
            model=self.settings.chat_model,
            contents=history,
            config=types.GenerateContentConfig(
                system_instruction=system,
                tools=[types.Tool(function_declarations=declarations)],
                automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                temperature=0.1,
            ),
        )
        content = response.candidates[0].content
        calls = [ToolCall(fc.name, dict(fc.args or {})) for fc in (response.function_calls or [])]
        text = "".join(p.text for p in content.parts if getattr(p, "text", None))
        return ChatTurn(text=text, tool_calls=calls, raw=content)

    def _chat_openai(self, system: str, history: list, tools: list[dict]) -> ChatTurn:
        response = self._client.chat.completions.create(
            model=self.settings.chat_model,
            messages=[{"role": "system", "content": system}, *history],
            tools=[{"type": "function", "function": t} for t in tools],
            temperature=0.1,
        )
        message = response.choices[0].message
        calls = [ToolCall(c.function.name, json.loads(c.function.arguments or "{}"), c.id) for c in (message.tool_calls or [])]
        return ChatTurn(text=message.content or "", tool_calls=calls, raw=message.model_dump(exclude_none=True))
