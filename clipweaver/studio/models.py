"""The language models that can write effects: Claude and everything with an OpenAI style API."""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING, Any, Protocol

import jsonschema
import openai

if TYPE_CHECKING:
    from collections.abc import Callable

    import anthropic

    # Gets the token usage and the cost in dollars of every answered call, usable or not.
    OnUsage = Callable[[dict[str, int], float], None]

CLAUDE = "claude-opus-5-6"
EFFORT = "medium"
MAX_TOKENS = 32_000
# A long conversation with pictures.
MAX_INPUT_TOKENS = 20_000
# Dollars per token for CLAUDE: input, 5-minute cache write, cache read, output.
PRICES = {
    "input_tokens": 4e-6,
    "cache_creation_input_tokens": 5e-6,
    "cache_read_input_tokens": 0.2e-6,
    "output_tokens": 20e-6,
}


class AiError(RuntimeError):
    """Raised when a call gave no usable answer."""


class Model(Protocol):
    name: str
    # The most one call is expected to cost, in dollars.
    reserve: float

    def ask(
        self, system: str, messages: list[dict[str, Any]], schema: dict[str, Any], on_usage: OnUsage
    ) -> tuple[Any, dict[str, Any]]:
        """Returns the content to append as the assistant's turn, and the answer as JSON.

        Messages use the Claude format: text, or a list of text and image blocks.
        """


class ClaudeModel:
    name = CLAUDE
    reserve = (
        MAX_TOKENS * PRICES["output_tokens"]
        + MAX_INPUT_TOKENS * PRICES["cache_creation_input_tokens"]
    )

    def __init__(self, client: anthropic.Anthropic) -> None:
        self.client = client

    def ask(
        self, system: str, messages: list[dict[str, Any]], schema: dict[str, Any], on_usage: OnUsage
    ) -> tuple[Any, dict[str, Any]]:
        with self.client.messages.stream(
            model=CLAUDE,
            max_tokens=MAX_TOKENS,
            system=system,
            messages=messages,
            cache_control={"type": "ephemeral"},
            output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": schema}},
        ) as stream:
            message = stream.get_final_message()
        usage = {name: getattr(message.usage, name) or 0 for name in PRICES}
        on_usage(usage, sum(usage[name] * price for name, price in PRICES.items()))
        if message.stop_reason != "end_turn":
            raise AiError(f"No usable answer: {message.stop_reason}")
        text = next((b.text for b in reversed(message.content) if b.type == "text"), "")
        return message.content, _parse(text, schema)


class OpenAiModel:
    """Any server with the chat completions API of OpenAI, such as OpenRouter or Ollama."""

    def __init__(
        self,
        client: openai.OpenAI,
        name: str,
        input_price: float,
        output_price: float,
        openrouter: bool = False,
    ) -> None:
        """Prices are dollars per token; OpenRouter reports the real cost instead."""
        self.client = client
        self.name = name
        self.input_price = input_price
        self.output_price = output_price
        self.reserve = MAX_TOKENS * output_price + MAX_INPUT_TOKENS * input_price
        self.openrouter = openrouter
        self.knows_schemas = True

    def ask(
        self, system: str, messages: list[dict[str, Any]], schema: dict[str, Any], on_usage: OnUsage
    ) -> tuple[Any, dict[str, Any]]:
        chat = [{"role": m["role"], "content": _openai_content(m["content"])} for m in messages]
        if self.knows_schemas:
            try:
                text = self._stream(system, chat, schema, on_usage)
                return text, _parse(text, schema)
            except (
                openai.BadRequestError,
                openai.NotFoundError,
                openai.UnprocessableEntityError,
            ) as exc:
                refusal = exc
            # Many servers do not know response_format. If something else is wrong,
            # such as the model name, the second request fails with the same message.
            try:
                text = self._stream(_with_schema(system, schema), chat, None, on_usage)
            except openai.APIStatusError as exc:
                raise exc from refusal
            self.knows_schemas = False
        else:
            text = self._stream(_with_schema(system, schema), chat, None, on_usage)
        return text, _parse(text, schema)

    def _stream(
        self,
        system: str,
        chat: list[dict[str, Any]],
        schema: dict[str, Any] | None,
        on_usage: OnUsage,
    ) -> str:
        options: dict[str, Any] = {}
        if schema:
            json_schema = {"name": "reply", "strict": True, "schema": schema}
            options["response_format"] = {"type": "json_schema", "json_schema": json_schema}
        if self.openrouter:
            # Other servers disagree about the name of this option, so they use their own limit.
            options["max_tokens"] = MAX_TOKENS
            if schema:
                options["extra_body"] = {"provider": {"require_parameters": True}}
        parts: list[str] = []
        finish = None
        with self.client.chat.completions.create(
            model=self.name,
            messages=[{"role": "system", "content": system}, *chat],
            stream=True,
            stream_options={"include_usage": True},
            **options,
        ) as stream:
            for chunk in stream:
                for choice in chunk.choices:
                    parts.append(choice.delta.content or "")
                    finish = choice.finish_reason or finish
                if chunk.usage:
                    on_usage(*self._usage(chunk.usage))
        if finish not in ("stop", None):
            raise AiError(f"No usable answer: {finish}")
        return "".join(parts)

    def _usage(self, usage: Any) -> tuple[dict[str, int], float]:
        tokens = {
            "input_tokens": usage.prompt_tokens or 0,
            "output_tokens": usage.completion_tokens or 0,
        }
        extra = usage.model_extra or {}
        if self.openrouter and extra.get("cost") is not None:
            cost = float(extra["cost"])
            if extra.get("is_byok"):  # with an own provider key, "cost" is only the fee
                details = extra.get("cost_details") or {}
                cost += float(details.get("upstream_inference_cost") or 0)
            return tokens, cost
        cost = (
            tokens["input_tokens"] * self.input_price + tokens["output_tokens"] * self.output_price
        )
        return tokens, cost


def _openai_content(content: Any) -> Any:
    if isinstance(content, str):
        return content
    blocks = []
    for block in content:
        if block["type"] == "text":
            blocks.append({"type": "text", "text": block["text"]})
        else:
            source = block["source"]
            url = f"data:{source['media_type']};base64,{source['data']}"
            blocks.append({"type": "image_url", "image_url": {"url": url}})
    return blocks


def _with_schema(system: str, schema: dict[str, Any]) -> str:
    return (
        f"{system}\n\nReply with one JSON object and nothing else. It has to match this "
        f"JSON schema:\n{json.dumps(schema)}"
    )


def _parse(text: str, schema: dict[str, Any]) -> dict[str, Any]:
    # Without a schema, models like to think aloud or wrap the JSON in a code block.
    text = re.sub(r"^\s*<think>.*?</think>", "", text, flags=re.DOTALL).strip()
    fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, flags=re.DOTALL)
    try:
        data = json.loads(fenced.group(1) if fenced else text)
        jsonschema.validate(data, schema)
    except json.JSONDecodeError as exc:
        raise AiError("No usable answer: invalid JSON") from exc
    except jsonschema.ValidationError as exc:
        raise AiError(f"No usable answer: {exc.json_path}: {exc.message[:300]}") from exc
    return data
