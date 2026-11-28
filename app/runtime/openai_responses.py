from __future__ import annotations

from importlib.metadata import version
from threading import Lock
from typing import Any
import json
import logging
from time import monotonic

import httpx

from openai import APIConnectionError, APIStatusError, APITimeoutError

from app.contracts import Invocation, SkillPackage, RuntimeCallError
from app.agent.learning_brief import assemble_skill_prompt


RESULT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["student_visible_text", "teaching_status", "teaching_progress"],
    "properties": {
        "student_visible_text": {"type": "string"},
        "teaching_status": {"type": "string", "enum": ["continue", "natural_end", "boundary_stop"]},
        "teaching_progress": {
            "type": "object",
            "additionalProperties": False,
            "required": ["checkpoint"],
            "properties": {
                "checkpoint": {
                    "type": "string",
                    "enum": [
                        "clarifying",
                        "examining",
                        "error_cause",
                        "prevention_rule",
                        "transfer_checkpoint",
                        "finished",
                        "boundary",
                    ],
                }
            },
        },
    },
}


class OpenAIResponsesRuntime:
    """Submit teaching requests through Responses or Chat Completions."""

    def __init__(
        self,
        *,
        client: Any,
        model: str,
        package: SkillPackage | None = None,
        timeout_seconds: int = 90,
        use_chat_completions: bool = False,
    ) -> None:
        self._client = client
        self._model = model
        self._package = package
        self._timeout_seconds = timeout_seconds
        self._use_chat_completions = use_chat_completions
        self._metadata_lock = Lock()
        self._metadata: dict[str, dict[str, str | None]] = {}

    def take_metadata(self, request_id: str) -> dict[str, str | None] | None:
        with self._metadata_lock:
            return self._metadata.pop(request_id, None)

    def _chat_completion(
        self, content: str, schema: dict[str, Any], *, instructions: str = "",
    ) -> Any:
        schema_instruction = (
            "Return exactly one JSON object conforming to this schema. "
            "Do not wrap it in Markdown.\n" + json.dumps(schema, ensure_ascii=False)
        )
        return self._client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": (instructions + "\n\n" + schema_instruction).strip()},
                {"role": "user", "content": content},
            ],
            timeout=self._timeout_seconds,
        )

    @staticmethod
    def _chat_output(response: Any) -> str:
        if response.choices:
            choice = response.choices[0]
            content = choice.message.content
            if (
                choice.finish_reason == "stop"
                and isinstance(content, str)
                and content.strip()
                and not getattr(choice.message, "refusal", None)
            ):
                return content
        raise RuntimeCallError("invalid_runtime_output", retryable=False)

    def review(self, instructions: str, context: str, schema: dict[str, Any]) -> str:
        provider_options: dict[str, Any] = {}
        if str(getattr(self._client, "base_url", "")).rstrip("/") == "https://api.deepseek.com":
            provider_options["reasoning"] = {"effort": "low"}
        try:
            if self._use_chat_completions:
                response = self._chat_completion(context, schema, instructions=instructions)
                return self._chat_output(response)
            response = self._client.responses.create(
                model=self._model,
                input=[
                    {"role": "developer", "content": instructions},
                    {"role": "user", "content": context},
                ],
                store=False,
                timeout=self._timeout_seconds,
                text={"format": {"type": "json_schema", "name": "peabody_review", "strict": True, "schema": schema}},
                **provider_options,
            )
        except (APIConnectionError, APIStatusError) as error:
            raise RuntimeCallError("review_unavailable") from error
        if response.status != "completed" or not response.output_text:
            raise RuntimeCallError("review_unavailable")
        return response.output_text

    def check_review_connection(self) -> bool:
        protocol = "chat_completions" if self._use_chat_completions else "responses"
        return self.diagnose_connection(protocol, review_probe=True)["state"] == "completed"

    def diagnose_connection(self, protocol: str, *, review_probe: bool = False) -> dict[str, Any]:
        """Fixed operator probes: no student context, key, or generated text returned."""
        if protocol not in {"responses", "structured_responses", "chat_completions", "models"}:
            raise ValueError("unsupported diagnostic protocol")
        started = monotonic()
        report: dict[str, Any] = {"protocol": protocol}
        timeout = httpx.Timeout(15.0, connect=6.0)
        try:
            if protocol == "models":
                response = self._client.models.list(timeout=timeout)
                report.update(state="completed", models=[item.id for item in response.data])
            elif protocol == "chat_completions":
                response = self._client.chat.completions.create(
                    model=self._model,
                    messages=[{"role": "user", "content": 'Return only this JSON: {"ok":true}'}],
                    timeout=timeout,
                )
                report["state"] = "completed" if response.choices else "empty_output"
            else:
                options: dict[str, Any] = {}
                prompt = "Reply with the word READY."
                if protocol == "structured_responses":
                    prompt = "Diagnostic only. Return student_visible_text READY, teaching_status continue, teaching_progress checkpoint clarifying."
                    options["text"] = {"format": {"type": "json_schema", "name": "sk01_result", "strict": True, "schema": RESULT_SCHEMA}}
                if not review_probe:
                    options.update(reasoning={"effort": "none"}, max_output_tokens=128)
                response = self._client.responses.create(
                    model=self._model, input=prompt, store=False,
                    timeout=timeout, **options,
                )
                report["state"] = getattr(response, "status", "unknown")
        except APITimeoutError as error:
            report.update(state="timeout", transport=type(error.__cause__).__name__)
        except APIConnectionError as error:
            report.update(state="connection_error", transport=type(error.__cause__).__name__)
        except APIStatusError as error:
            report.update(state="http_error", http_status=error.status_code)
            report["content_type"] = error.response.headers.get("content-type", "")
            body = error.body if isinstance(error.body, dict) else {}
            details = body.get("error", body)
            key = getattr(self._client, "api_key", "")
            if isinstance(details, dict):
                for source, target in (("code", "provider_code"), ("message", "provider_message")):
                    value = str(details.get(source) or "")
                    if key:
                        value = value.replace(key, "[redacted]")
                    report[target] = value[:512]
            if not report.get("provider_message"):
                value = str(error.body or error.response.text or "Empty response body")
                if key:
                    value = value.replace(key, "[redacted]")
                report["provider_message"] = value[:2048]
        except Exception as error:
            report.update(state="adapter_error", error_type=type(error).__name__)
        report["elapsed_seconds"] = round(monotonic() - started, 2)
        return report

    def invoke(self, invocation: Invocation, package: SkillPackage | None = None) -> object:
        package = package or self._package
        if package is None:
            raise RuntimeError("a locked Skill package is required")
        prompt = assemble_skill_prompt(invocation, package)
        provider_options: dict[str, Any] = {}
        if str(getattr(self._client, "base_url", "")).rstrip("/") == "https://api.deepseek.com":
            provider_options["reasoning"] = {"effort": "low"}
        try:
            if self._use_chat_completions:
                response = self._chat_completion(prompt, RESULT_SCHEMA)
            else:
                response = self._client.responses.create(
                    model=self._model,
                    input=prompt,
                    store=False,
                    timeout=self._timeout_seconds,
                    text={
                        "format": {
                            "type": "json_schema",
                            "name": "sk01_result",
                            "strict": True,
                            "schema": RESULT_SCHEMA,
                        }
                    },
                    **provider_options,
                )
        except APITimeoutError as error:
            logging.getLogger(__name__).warning("SK-01 provider timeout: transport=%s", type(error.__cause__).__name__)
            raise RuntimeCallError("runtime_timeout") from None
        except APIConnectionError as error:
            logging.getLogger(__name__).warning("SK-01 provider connection failed: transport=%s", type(error.__cause__).__name__)
            raise RuntimeCallError("provider_connection") from None
        except APIStatusError as error:
            code = {
                400: "provider_configuration", 401: "provider_authentication",
                402: "provider_balance", 403: "provider_authentication",
                404: "provider_configuration", 422: "provider_configuration",
                429: "provider_rate_limit",
            }.get(error.status_code, "runtime_failure")
            logging.getLogger(__name__).warning("SK-01 provider request failed: category=%s status=%s", code, error.status_code)
            raise RuntimeCallError(code) from None
        with self._metadata_lock:
            self._metadata[invocation.request_id] = {
                "response_id": getattr(response, "id", None),
                "returned_model": getattr(response, "model", None),
                "sdk_version": version("openai"),
            }
        if self._use_chat_completions:
            return self._chat_output(response)
        if getattr(response, "status", None) != "completed":
            raise RuntimeError("Responses request was not completed")
        if getattr(response, "error", None) is not None:
            raise RuntimeError("Responses request reported an error")
        for item in getattr(response, "output", []) or []:
            for content in getattr(item, "content", []) or []:
                if getattr(content, "type", None) == "refusal":
                    raise RuntimeError("Responses request returned a refusal")
        output_text = getattr(response, "output_text", None)
        if output_text is None:
            raise RuntimeError("Responses output_text is unavailable")
        return output_text
