"""Custom Graphiti LLMClient that targets a LiteLLM proxy fronting GigaChat.

GigaChat does not honour OpenAI's `response_format: json_schema`, but it does
support OpenAI-style tool calling. We emulate structured output by exposing the
caller's `response_model` as a single forced tool call, then parsing the tool
arguments into the expected dict.
"""

from __future__ import annotations

import json
import logging
import logging.handlers
import typing
from pathlib import Path
from typing import Any, ClassVar

import openai
from openai import AsyncOpenAI
from openai.types.chat import ChatCompletionMessageParam
from pydantic import BaseModel

from graphiti_core.llm_client.client import LLMClient, get_extraction_language_instruction
from graphiti_core.llm_client.config import DEFAULT_MAX_TOKENS, LLMConfig, ModelSize
from graphiti_core.llm_client.errors import RateLimitError, RefusalError
from graphiti_core.prompts.models import Message

logger = logging.getLogger(__name__)


class _LengthLimitError(Exception):
    """Raised when finish_reason=length with no usable tool call output."""


class _ContentFilterError(Exception):
    """Raised when the model returned a safety disclaimer instead of a tool call."""

_LLM_LOG_PATH = Path(__file__).parents[2] / 'logs' / 'llm_responses.log'
_llm_response_logger = logging.getLogger('llm.raw_responses')
if not _llm_response_logger.handlers:
    _llm_response_logger.setLevel(logging.DEBUG)
    _llm_response_logger.propagate = False
    _fh = logging.handlers.RotatingFileHandler(
        _LLM_LOG_PATH,
        maxBytes=50 * 1024 * 1024,
        backupCount=3,
        encoding='utf-8',
    )
    _fh.setFormatter(logging.Formatter('%(asctime)s %(message)s'))
    _llm_response_logger.addHandler(_fh)

DEFAULT_MODEL = 'gigachat/GigaChat-Max'
DEFAULT_SMALL_MODEL = 'gigachat/GigaChat'
TOOL_NAME = 'emit_structured_response'


_STRIP_KEYS = {
    '$schema',
    '$id',
    '$comment',
    'additionalProperties',
    'examples',
    'discriminator',
}

_SCHEMA_VALUE_KEYS = {'items', 'additionalProperties', 'not'}
_SCHEMA_LIST_KEYS = {'allOf', 'oneOf', 'anyOf'}
_SCHEMA_DICT_KEYS = {'properties', 'definitions', '$defs', 'patternProperties'}


def _simplify_optional(schema: dict[str, Any]) -> dict[str, Any]:
    """Collapse Pydantic's `anyOf: [T, {type: null}]` Optional pattern into T.

    Some tool-call validators reject `{"type": "null"}` as a member of `anyOf`.
    """
    any_of = schema.get('anyOf')
    if isinstance(any_of, list):
        non_null = [s for s in any_of if not (isinstance(s, dict) and s.get('type') == 'null')]
        if len(non_null) == 1:
            collapsed = dict(non_null[0])
            for k, v in schema.items():
                if k != 'anyOf':
                    collapsed.setdefault(k, v)
            return collapsed
        if len(non_null) != len(any_of):
            schema = {**schema, 'anyOf': non_null}
    return schema


def _strip_unsupported_keys(schema: Any) -> Any:
    """Trim JSON-Schema keys that GigaChat's tool-call validator dislikes.

    Removes a small denylist of metadata fields and collapses Optional unions.
    Recurses correctly: keys inside `properties` are user field names, not
    schema keywords, so we only strip from schema-level dicts.
    """
    if isinstance(schema, list):
        return [_strip_unsupported_keys(item) for item in schema]
    if not isinstance(schema, dict):
        return schema

    schema = _simplify_optional(schema)
    out: dict[str, Any] = {}
    for key, value in schema.items():
        if key in _STRIP_KEYS:
            continue
        if key in _SCHEMA_DICT_KEYS and isinstance(value, dict):
            out[key] = {sub_k: _strip_unsupported_keys(sub_v) for sub_k, sub_v in value.items()}
        elif key in _SCHEMA_LIST_KEYS and isinstance(value, list):
            out[key] = [_strip_unsupported_keys(item) for item in value]
        elif key in _SCHEMA_VALUE_KEYS:
            out[key] = _strip_unsupported_keys(value)
        else:
            out[key] = value
    return out


def _inline_refs(schema: dict[str, Any]) -> dict[str, Any]:
    """Inline $defs / $ref so the resulting schema is self-contained.

    Pydantic's `model_json_schema()` emits `$defs` with `$ref` pointers. Some LLM
    proxies struggle with those; we resolve them once up-front.
    """
    defs = schema.pop('$defs', None) or schema.pop('definitions', None) or {}

    def resolve(node: Any) -> Any:
        if isinstance(node, dict):
            if '$ref' in node and len(node) == 1:
                ref = node['$ref']
                if ref.startswith('#/$defs/') or ref.startswith('#/definitions/'):
                    key = ref.rsplit('/', 1)[-1]
                    target = defs.get(key, {})
                    return resolve(target)
            return {k: resolve(v) for k, v in node.items()}
        if isinstance(node, list):
            return [resolve(item) for item in node]
        return node

    return resolve(schema)


class LiteLLMGigaChatClient(LLMClient):
    """LLM client for Graphiti that talks to a LiteLLM proxy serving GigaChat."""

    MAX_RETRIES: ClassVar[int] = 2

    def __init__(
        self,
        config: LLMConfig | None = None,
        *,
        cache: bool = False,
        client: AsyncOpenAI | None = None,
    ) -> None:
        if cache:
            raise NotImplementedError('Caching is not implemented for LiteLLMGigaChatClient')

        if config is None:
            config = LLMConfig(model=DEFAULT_MODEL, small_model=DEFAULT_SMALL_MODEL)

        super().__init__(config, cache)

        self.client = client or AsyncOpenAI(
            api_key=config.api_key or 'sk-litellm-local',
            base_url=config.base_url,
            timeout=60.0,
        )

    def _resolve_model(self, model_size: ModelSize) -> str:
        if model_size == ModelSize.small and self.small_model:
            return self.small_model
        return self.model or DEFAULT_MODEL

    @staticmethod
    def _build_tool(response_model: type[BaseModel]) -> dict[str, Any]:
        raw_schema = response_model.model_json_schema()
        flat = _inline_refs(raw_schema)
        clean = _strip_unsupported_keys(flat)
        return {
            'type': 'function',
            'function': {
                'name': TOOL_NAME,
                'description': (
                    f'Return a structured response matching the {response_model.__name__} schema.'
                ),
                'parameters': clean,
            },
        }

    async def _generate_response(
        self,
        messages: list[Message],
        response_model: type[BaseModel] | None = None,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        model_size: ModelSize = ModelSize.medium,
    ) -> dict[str, typing.Any]:
        openai_messages: list[ChatCompletionMessageParam] = []
        for m in messages:
            m.content = self._clean_input(m.content)
            if m.role == 'user':
                openai_messages.append({'role': 'user', 'content': m.content})
            elif m.role == 'system':
                openai_messages.append({'role': 'system', 'content': m.content})

        model = self._resolve_model(model_size)

        kwargs: dict[str, Any] = {
            'model': model,
            'messages': openai_messages,
            'temperature': self.temperature,
            'max_tokens': max_tokens or self.max_tokens,
        }

        if response_model is not None:
            tool = self._build_tool(response_model)
            kwargs['tools'] = [tool]
            kwargs['tool_choice'] = {
                'type': 'function',
                'function': {'name': TOOL_NAME},
            }

        try:
            response = await self.client.chat.completions.create(**kwargs)
        except openai.RateLimitError as e:
            raise RateLimitError from e

        choice = response.choices[0]
        message = choice.message

        finish_reason = getattr(choice, 'finish_reason', '?')

        if response_model is not None:
            tool_calls = getattr(message, 'tool_calls', None) or []
            if not tool_calls:
                content = (message.content or '').strip()
                _llm_response_logger.debug(
                    '[NO_TOOL_CALL] model=%s finish_reason=%s response_model=%s\n--- content ---\n%s\n---',
                    model,
                    finish_reason,
                    response_model.__name__ if response_model else 'None',
                    content,
                )
                logger.debug(
                    'GigaChat no tool_call — finish_reason=%s content=%r',
                    finish_reason,
                    content[:300] if content else '',
                )
                if finish_reason == 'length':
                    raise _LengthLimitError(
                        f'finish_reason=length for model={model} '
                        f'response_model={response_model.__name__ if response_model else "None"}'
                    )
                if not content:
                    raise RefusalError('LLM returned no tool call and empty content')
                if not content.startswith(('{', '[')):
                    raise _ContentFilterError(
                        f'Content filter on model={model}: {content[:120]!r}'
                    )
                return self._parse_json_lenient(content)
            arguments = tool_calls[0].function.arguments or '{}'
            _llm_response_logger.debug(
                '[TOOL_CALL] model=%s finish_reason=%s response_model=%s\n--- arguments ---\n%s\n---',
                model,
                finish_reason,
                response_model.__name__ if response_model else 'None',
                arguments,
            )
            return self._parse_json_lenient(arguments)

        content = message.content or ''
        _llm_response_logger.debug(
            '[TEXT] model=%s finish_reason=%s\n--- content ---\n%s\n---',
            model,
            finish_reason,
            content,
        )
        return {'content': content}

    @staticmethod
    def _parse_json_lenient(payload: str) -> dict[str, Any]:
        try:
            return json.loads(payload)
        except json.JSONDecodeError:
            start = payload.find('{')
            end = payload.rfind('}')
            if start != -1 and end != -1 and end > start:
                try:
                    return json.loads(payload[start : end + 1])
                except json.JSONDecodeError:
                    pass
            _llm_response_logger.error(
                '[PARSE_ERROR] Failed to parse JSON from LLM response.\n--- payload (len=%d) ---\n%s\n---',
                len(payload),
                payload if payload else '<empty string>',
            )
            raise

    async def generate_response(
        self,
        messages: list[Message],
        response_model: type[BaseModel] | None = None,
        max_tokens: int | None = None,
        model_size: ModelSize = ModelSize.medium,
        group_id: str | None = None,
        prompt_name: str | None = None,
    ) -> dict[str, typing.Any]:
        if max_tokens is None:
            max_tokens = self.max_tokens

        if messages:
            messages[0].content += get_extraction_language_instruction(group_id)

        with self.tracer.start_span('llm.generate') as span:
            attributes = {
                'llm.provider': 'litellm-gigachat',
                'model.size': model_size.value,
                'max_tokens': max_tokens,
            }
            if prompt_name:
                attributes['prompt.name'] = prompt_name
            span.add_attributes(attributes)

            retry_count = 0
            last_error: Exception | None = None

            while retry_count <= self.MAX_RETRIES:
                try:
                    return await self._generate_response(
                        messages, response_model, max_tokens=max_tokens, model_size=model_size
                    )
                except (_LengthLimitError, _ContentFilterError) as e:
                    if model_size is not ModelSize.medium:
                        logger.warning(
                            '%s on small model, escalating to big model: %s',
                            type(e).__name__,
                            e,
                        )
                        model_size = ModelSize.medium
                        continue
                    raise RefusalError(str(e)) from e
                except (RateLimitError, RefusalError):
                    raise
                except (
                    openai.APITimeoutError,
                    openai.APIConnectionError,
                    openai.InternalServerError,
                ):
                    raise
                except Exception as e:
                    last_error = e
                    if retry_count >= self.MAX_RETRIES:
                        logger.error(
                            'Max retries (%s) exceeded. Last error: %s', self.MAX_RETRIES, e
                        )
                        span.set_status('error', str(e))
                        span.record_exception(e)
                        raise

                    retry_count += 1
                    error_context = (
                        f'The previous response attempt was invalid. '
                        f'Error type: {e.__class__.__name__}. Error details: {e}. '
                        f'Please try again with a valid tool call.'
                    )
                    messages.append(Message(role='user', content=error_context))
                    logger.warning(
                        'Retrying after application error (%s/%s): %s',
                        retry_count,
                        self.MAX_RETRIES,
                        e,
                    )

            raise last_error or RuntimeError('Max retries exceeded with no specific error')
