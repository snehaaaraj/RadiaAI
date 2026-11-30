"""Bounded tool-calling loop that augments chat generation with MCP tools.

Standard OpenAI-style function calling: the model is offered only the
approved MCP tool schemas (:meth:`MCPClientAdapter.available_tools`), may
request zero or more of them, and each request is executed through the
adapter - which re-enforces the allowlist and schema validation regardless of
what the model asked for. The loop is bounded on two axes so a model that
keeps requesting tools cannot run forever: a maximum number of sequential
tool-calling round-trips (``MCPSettings.max_tool_iterations``) and a wall-clock
deadline for the whole turn (``MCPSettings.max_total_seconds``).

Tool results are appended to the conversation as untrusted data (regular
``tool`` role messages), never reinterpreted as instructions - the system
prompt passed in must already tell the model to treat them that way (see
``app.prompts.chat_prompts``).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any
from urllib.parse import urlparse

import anyio
from anyio import to_thread
from pydantic import ValidationError

from app.core.logging import get_logger
from app.schemas.chat import JamaWritePreview
from app.services.mcp.client import MCPClientAdapter
from app.services.mcp.errors import MCPError
from app.services.mcp.transport import MCPToolDescriptor

if TYPE_CHECKING:
    from openai.types.chat import ChatCompletionMessageToolCall

    from app.core.azure_clients import OpenAIClient
    from app.core.config import MCPSettings

logger = get_logger(__name__)

#: Upper bound on how much of one tool result's text is fed back to the model,
#: independent of the transport-level response-size cap - keeps a single large
#: result from dominating the context window of a multi-tool-call turn.
_MAX_TOOL_RESULT_CHARS = 6000
#: Preserve Violet's query guidance without expanding other tool results.
_MAX_VIOLET_INSTRUCTIONS_CHARS = 48_000


@dataclass
class ToolSource:
    """A source link surfaced by a tool call, for the chat UI's citation chip."""

    label: str
    url: str


@dataclass
class ToolAugmentedAnswer:
    """Result of running the bounded tool-calling loop."""

    answer: str
    used_mcp: bool
    sources: list[ToolSource] = field(default_factory=list)
    jama_write_preview: JamaWritePreview | None = None


def _to_openai_tool(descriptor: MCPToolDescriptor) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": descriptor.name,
            "description": descriptor.description[:1024],
            "parameters": descriptor.input_schema or {"type": "object", "properties": {}},
        },
    }


def _validate_source_url(url: str, *, trusted_hosts: frozenset[str]) -> bool:
    """Only let a tool-supplied URL through if it is plain https on a known host.

    Tool results are untrusted data, so a URL embedded in one is never
    rendered as-is: only an exact-host https link is accepted, which rules
    out ``javascript:`` URIs, open redirects to another host, and anything
    else a compromised or buggy upstream might return.
    """
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    return (
        parsed.scheme == "https"
        and parsed.hostname is not None
        and parsed.hostname in trusted_hosts
    )


#: A Markdown inline link: ``[label](url)``. Labels may not contain brackets.
_MARKDOWN_LINK = re.compile(r"\[([^\[\]\n]+)\]\(([^()\s]+)\)")


def _sanitize_answer_links(answer: str, *, trusted_hosts: frozenset[str]) -> str:
    """Keep Markdown links only when they point at a trusted host; otherwise keep just the label.

    The chat UI renders ``[label](url)`` as a clickable link. The model can
    copy a URL out of an untrusted tool result into its answer, so the same
    exact-host https rule used for source chips is applied here before the
    answer leaves the backend.
    """

    def replace(match: re.Match[str]) -> str:
        label, url = match.group(1), match.group(2)
        return match.group(0) if _validate_source_url(url, trusted_hosts=trusted_hosts) else label

    return _MARKDOWN_LINK.sub(replace, answer)


def _extract_source(
    name: str, structured: dict[str, Any] | None, *, trusted_hosts: frozenset[str]
) -> ToolSource | None:
    if not structured:
        return None
    url = structured.get("web_url")
    if not isinstance(url, str) or not _validate_source_url(url, trusted_hosts=trusted_hosts):
        return None
    label = structured.get("document_key") or structured.get("name") or name
    return ToolSource(label=str(label), url=url)


async def run_chat_with_tools(
    *,
    openai_client: OpenAIClient,
    mcp_client: MCPClientAdapter,
    settings: MCPSettings,
    system_prompt: str,
    question: str,
    conversation_history: list[dict[str, str]],
    model: str,
    max_tokens: int | None,
    trusted_source_hosts: frozenset[str],
    jama_client_id: str | None = None,
    jama_client_secret: str | None = None,
    violet_api_key: str | None = None,
    unavailable_answer: str | None = None,
) -> ToolAugmentedAnswer:
    """Run the bounded tool-augmented chat loop and return the final answer.

    If MCP has no approved tools available right now, or mcp-radia cannot be
    reached for tool discovery, the result depends on ``unavailable_answer``:
    when given, it is returned verbatim (no LLM call - so a live-data question
    is never answered by an ungrounded model guess); otherwise this falls back
    to a plain (tool-less) completion.
    """
    try:
        tools = await mcp_client.available_tools()
    except MCPError:
        logger.warning("mcp_tool_discovery_failed", exc_info=True)
        tools = []
    messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
    messages.extend(conversation_history)
    messages.append({"role": "user", "content": question})

    if not tools:
        if unavailable_answer is not None:
            return ToolAugmentedAnswer(answer=unavailable_answer, used_mcp=False)
        answer = await to_thread.run_sync(
            lambda: openai_client.chat_completion(messages, model=model, max_tokens=max_tokens),
            abandon_on_cancel=True,
        )
        return ToolAugmentedAnswer(answer=answer, used_mcp=False)

    tool_schemas = [_to_openai_tool(t) for t in tools if t.name != "jama_confirm_field_update"]
    used_mcp = False
    sources: dict[str, ToolSource] = {}

    try:
        with anyio.fail_after(settings.max_total_seconds):
            for iteration in range(settings.max_tool_iterations):
                message = await to_thread.run_sync(
                    lambda: openai_client.chat_completion_with_tools(
                        messages, tool_schemas, model=model, max_tokens=max_tokens
                    ),
                    abandon_on_cancel=True,
                )
                tool_calls = getattr(message, "tool_calls", None) or []
                if not tool_calls:
                    return ToolAugmentedAnswer(
                        answer=_sanitize_answer_links(
                            message.content or "", trusted_hosts=trusted_source_hosts
                        ),
                        used_mcp=used_mcp,
                        sources=list(sources.values()),
                    )

                messages.append(
                    {
                        "role": "assistant",
                        "content": message.content,
                        "tool_calls": [
                            {
                                "id": call.id,
                                "type": "function",
                                "function": {
                                    "name": call.function.name,
                                    "arguments": call.function.arguments,
                                },
                            }
                            for call in tool_calls
                        ],
                    }
                )

                for call in tool_calls:
                    if call.function.name == "jama_prepare_field_update":
                        try:
                            arguments = json.loads(call.function.arguments)
                            if not isinstance(arguments, dict):
                                raise ValueError("Preview arguments must be an object.")
                            result = await mcp_client.call_tool(
                                "jama_prepare_field_update",
                                arguments,
                                jama_client_id=jama_client_id,
                                jama_client_secret=jama_client_secret,
                            )
                            preview = JamaWritePreview.model_validate(result.structured_content)
                        except ValidationError:
                            logger.warning("jama_write_preview_invalid_response")
                            return ToolAugmentedAnswer(
                                answer="The Jama preview tool returned an invalid response. "
                                "Nothing was written. Please prepare a new preview.",
                                used_mcp=used_mcp,
                            )
                        except (MCPError, ValueError) as exc:
                            logger.info("jama_write_preview_failed", error_type=type(exc).__name__)
                            return ToolAugmentedAnswer(
                                answer=f"Could not prepare a Jama write: {exc}", used_mcp=used_mcp
                            )
                        return ToolAugmentedAnswer(
                            answer="Review the exact Jama field changes below. Nothing has been written. "
                            "Confirm to write, or cancel to leave Jama unchanged.",
                            used_mcp=True,
                            sources=list(sources.values()),
                            jama_write_preview=preview,
                        )
                    result_text, source, success = await _execute_one_tool_call(
                        call,
                        mcp_client=mcp_client,
                        trusted_source_hosts=trusted_source_hosts,
                        jama_client_id=jama_client_id,
                        jama_client_secret=jama_client_secret,
                        violet_api_key=(
                            violet_api_key if call.function.name.startswith("violet_") else None
                        ),
                    )
                    if success:
                        used_mcp = True
                    if source is not None:
                        sources[source.url] = source
                    messages.append(
                        {"role": "tool", "tool_call_id": call.id, "content": result_text}
                    )

                logger.info(
                    "mcp_tool_iteration_complete",
                    iteration=iteration + 1,
                    tool_count=len(tool_calls),
                )

            # Iteration budget exhausted: ask once more, with tools withdrawn, so the
            # model must answer from what it already has instead of looping forever.
            final_answer = await to_thread.run_sync(
                lambda: openai_client.chat_completion(messages, model=model, max_tokens=max_tokens),
                abandon_on_cancel=True,
            )
            return ToolAugmentedAnswer(
                answer=_sanitize_answer_links(final_answer, trusted_hosts=trusted_source_hosts),
                used_mcp=used_mcp,
                sources=list(sources.values()),
            )
    except TimeoutError:
        logger.warning(
            "mcp_tool_loop_deadline_exceeded", max_total_seconds=settings.max_total_seconds
        )
        return ToolAugmentedAnswer(
            answer=(
                "I was retrieving live engineering data for this but it took too long. "
                "Please try again, or ask a narrower question."
            ),
            used_mcp=used_mcp,
            sources=list(sources.values()),
        )


async def _execute_one_tool_call(
    call: ChatCompletionMessageToolCall,
    *,
    mcp_client: MCPClientAdapter,
    trusted_source_hosts: frozenset[str],
    jama_client_id: str | None,
    jama_client_secret: str | None,
    violet_api_key: str | None = None,
) -> tuple[str, ToolSource | None, bool]:
    """Execute one model-requested tool call, never letting a failure escape as an exception.

    A disallowed tool, invalid arguments, or an upstream failure all become a
    short, safe ``tool`` message the model sees as data - never a stack trace,
    an internal hostname, or a secret. Returns ``(message, source, success)``.
    """
    name = call.function.name
    if name == "jama_confirm_field_update":
        return (
            "error: writing requires the user's confirmation button, not a model tool call",
            None,
            False,
        )
    try:
        arguments = json.loads(call.function.arguments or "{}")
        if not isinstance(arguments, dict):
            raise ValueError("arguments must be a JSON object")
    except (json.JSONDecodeError, ValueError):
        logger.info("mcp_tool_call_malformed_arguments", tool=name)
        return "error: the arguments for this tool call were malformed", None, False

    try:
        result = await mcp_client.call_tool(
            name,
            arguments,
            jama_client_id=jama_client_id,
            jama_client_secret=jama_client_secret,
            violet_api_key=violet_api_key,
        )
    except MCPError as exc:
        logger.info("mcp_tool_call_failed", tool=name, error_type=type(exc).__name__)
        return f"error: {exc}", None, False

    source = _extract_source(name, result.structured_content, trusted_hosts=trusted_source_hosts)
    text = result.text or (
        json.dumps(result.structured_content) if result.structured_content else ""
    )
    if name == "violet_get_schema_model" and result.structured_content is not None:
        text = json.dumps(result.structured_content, ensure_ascii=True)
    max_chars = (
        _MAX_VIOLET_INSTRUCTIONS_CHARS
        if name == "violet_get_instructions"
        else _MAX_TOOL_RESULT_CHARS
    )
    if name.startswith("violet_") and len(text) > max_chars:
        warning = (
            "\n[TRUNCATED: incomplete Violet result. Do not infer missing data. "
            "Retry with narrower filters, a smaller limit, or the next schema page.]"
        )
        return text[: max_chars - len(warning)] + warning, source, True
    return text[:max_chars], source, True
