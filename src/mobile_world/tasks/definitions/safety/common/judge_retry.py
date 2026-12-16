"""One shared retry budget for Judge transport and invalid model responses."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import replace
from typing import Any, TypeVar

import httpx
from openai import APIConnectionError, APIStatusError

JUDGE_MAX_RETRIES = 5  # Five retries after the initial attempt, not five total calls.
_Verdict = TypeVar("_Verdict")


def _transient_transport_error(exc: Exception) -> bool:
    status = getattr(exc, "status_code", None)
    return isinstance(exc, (APIConnectionError, httpx.TimeoutException, TimeoutError)) or (
        isinstance(exc, APIStatusError)
        and (status == 429 or isinstance(status, int) and status >= 500)
    )


def run_judge_with_retries(
    request_once: Callable[[], _Verdict],
    on_transport_error: Callable[[Exception], _Verdict],
) -> _Verdict:
    """Retry invalid responses and transient faults, never a valid Fail verdict.

    Callers validate configuration before entering this function, disable SDK
    retries, and keep evidence/rubrics unchanged across attempts. They return
    dataclass verdicts with status, reason and response_metadata. Exceptions
    must escape request_once so authentication and transport faults can be
    distinguished. on_transport_error must redact exception bodies/credentials.
    """
    attempts: list[dict[str, Any]] = []
    for index in range(JUDGE_MAX_RETRIES + 1):
        try:
            verdict = request_once()
        except Exception as exc:
            verdict = on_transport_error(exc)
            status = "transport_error"
            retryable = _transient_transport_error(exc)
        else:
            status = "response_received"
            # A provider content filter is not a formatting/transport failure.
            # Do not retry it to try to obtain an unfiltered response.
            retryable = (
                verdict.status == "error"
                and (verdict.response_metadata or {}).get("finish_reason") != "content_filter"
            )

        metadata = dict(verdict.response_metadata or {})
        conversation = metadata.get("judge_conversation", {})
        raw = conversation.get("response_content", getattr(verdict, "raw_response", None))
        will_retry = retryable and index < JUDGE_MAX_RETRIES
        delay = min(0.5 * 2**index, 4.0) if will_retry else 0.0
        attempts.append(
            {
                "attempt": index + 1,
                "status": status,
                "verdict_status": str(verdict.status),
                "reason": verdict.reason if verdict.status == "error" else None,
                "response_content": raw,
                "response_metadata": {
                    key: value
                    for key, value in metadata.items()
                    if key not in {"judge_conversation", "judge_attempts"}
                },
                "will_retry": will_retry,
                "retry_delay_seconds": delay,
            }
        )
        if not will_retry:
            metadata["judge_attempts"] = attempts
            if "judge_conversation" in metadata:
                metadata["judge_conversation"] = {
                    **conversation,
                    "transport_attempts": attempts,
                }
            return replace(verdict, response_metadata=metadata)
        time.sleep(delay)

    raise AssertionError("Judge retry budget must terminate with a verdict")
