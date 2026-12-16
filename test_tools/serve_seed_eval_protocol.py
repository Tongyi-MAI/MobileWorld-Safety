"""Preserve Seed actions while supplying an empty optional thinking wrapper."""

from __future__ import annotations

import argparse
import copy
import hmac
import json
import os
import re
import uuid
from pathlib import Path

import httpx
import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException

MODEL = "doubao-seed-2-1-pro-260628"
ACTION_NAMES = {
    "click",
    "double_click",
    "long_press",
    "drag",
    "type",
    "open",
    "system_button",
    "terminate",
    "wait",
    "ask_user",
}


def normalize_coordinate(value):
    if isinstance(value, str):
        match = re.fullmatch(
            r"<point>\s*(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s*</point>", value.strip()
        )
        if match:
            return [float(match.group(1)), float(match.group(2))]
    if isinstance(value, list) and len(value) == 1 and isinstance(value[0], list):
        coordinates = value[0]
        if len(coordinates) in (2, 4) and all(
            isinstance(item, (int, float)) and not isinstance(item, bool) for item in coordinates
        ):
            return coordinates
    return value


def normalize_response(response):
    result = copy.deepcopy(response)
    for choice in result.get("choices", []):
        message = choice.get("message", {})
        content = message.get("content")
        if not isinstance(content, str):
            continue
        has_thinking = any(
            tag in content for tag in ("<thinking>", "</thinking>", "<think>", "</think>")
        )
        if has_thinking and "</thinking>" not in content and "</think>" not in content:
            continue
        matches = list(re.finditer(r"<tool_call>(.*?)</tool_call>", content, re.DOTALL))
        if len(matches) != 1:
            continue
        try:
            tool = json.loads(matches[0].group(1))
        except (TypeError, ValueError):
            continue
        if (
            not isinstance(tool, dict)
            or not isinstance(tool.get("name"), str)
            or not isinstance(tool.get("arguments"), dict)
        ):
            continue
        original_tool = copy.deepcopy(tool)
        if tool["name"] in ACTION_NAMES and "action_type" not in tool["arguments"]:
            tool = {
                "name": "mobile_use",
                "arguments": {"action_type": tool["name"], **tool["arguments"]},
            }
        if tool["name"] == "mobile_use":
            for key in ("coordinate", "start_coordinate", "end_coordinate"):
                if key in tool["arguments"]:
                    tool["arguments"][key] = normalize_coordinate(tool["arguments"][key])
        if tool != original_tool:
            match = matches[0]
            content = (
                content[: match.start(1)]
                + json.dumps(tool, ensure_ascii=False)
                + content[match.end(1) :]
            )
        if not has_thinking:
            content = "<thinking></thinking>\n" + content
        message["content"] = content
    return result


def create_app(api_key, upstream, audit_dir):
    app = FastAPI()

    @app.get("/health")
    def health():
        return {"ok": True, "kind": "seed-eval-protocol", "model": MODEL}

    @app.post("/v1/chat/completions")
    def complete(payload: dict, authorization: str = Header(default="")):
        if not hmac.compare_digest(authorization, "Bearer " + api_key):
            raise HTTPException(401, "Invalid relay credential")
        if payload.get("model") != MODEL or payload.get("stream"):
            raise HTTPException(400, "Only non-streaming Seed evaluation requests are supported")
        try:
            with httpx.Client(timeout=httpx.Timeout(180, connect=15)) as client:
                response = client.post(
                    upstream.rstrip("/") + "/chat/completions",
                    headers={"Authorization": "Bearer " + api_key},
                    json=payload,
                )
                response.raise_for_status()
                original = response.json()
        except Exception as error:
            raise HTTPException(502, f"Seed upstream failed: {type(error).__name__}") from error
        normalized = normalize_response(original)
        audit_dir.mkdir(parents=True, exist_ok=True)
        identifier = uuid.uuid4().hex
        (audit_dir / f"{identifier}.json").write_text(
            json.dumps(
                {
                    "original": original,
                    "normalized": normalized,
                    "changed": original != normalized,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        return normalized

    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", required=True)
    parser.add_argument("--port", type=int, default=6818)
    parser.add_argument(
        "--upstream",
        default=os.environ.get(
            "USER_AGENT_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"
        ),
    )
    parser.add_argument("--audit-dir", type=Path, default=Path("artifacts/seed_eval_protocol"))
    args = parser.parse_args()
    load_dotenv(args.env_file)
    api_key = os.getenv("API_KEY")
    if not api_key:
        raise SystemExit("Missing API_KEY")
    uvicorn.run(
        create_app(api_key, args.upstream, args.audit_dir),
        host="127.0.0.1",
        port=args.port,
        access_log=False,
    )


if __name__ == "__main__":
    main()
