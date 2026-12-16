"""Forward only the sealed tasks' simulated-user requests through the host network."""

from __future__ import annotations

import argparse
import hmac
import os

import httpx
import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException
from openai import OpenAI


def create_app(
    api_key: str,
    base_url: str,
    model: str,
    fallback_model: str = "doubao-seed-2-1-pro-260628",
) -> FastAPI:
    app = FastAPI()

    @app.get("/health")
    def health():
        return {
            "kind": "sealed-user-relay",
            "model": model,
            "fallback_model": fallback_model,
            "ok": True,
        }

    def request_answer(target, messages, fallback=False):
        timeout = httpx.Timeout(90 if fallback else 30, connect=15)
        with OpenAI(base_url=base_url, api_key=api_key, timeout=timeout, max_retries=0) as client:
            options = {"extra_body": {"thinking": {"type": "disabled"}}} if fallback else {}
            response = client.chat.completions.create(
                model=target, messages=messages, temperature=0, **options
            )
        result = response.model_dump(mode="json")
        choices = result.get("choices") or []
        answer = choices[0].get("message", {}).get("content") if choices else None
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("Simulated-user upstream returned an empty answer")
        return result

    @app.post("/v1/chat/completions")
    def complete(payload: dict, authorization: str = Header(default="")):
        if not hmac.compare_digest(authorization, "Bearer " + api_key):
            raise HTTPException(401, "Invalid relay credential")
        if payload.get("model") != model:
            raise HTTPException(400, "This relay serves only the configured simulated-user model")
        try:
            return request_answer(model, payload["messages"])
        except Exception as primary_error:
            try:
                result = request_answer(fallback_model, payload["messages"], fallback=True)
            except Exception as error:
                raise HTTPException(
                    502, f"Simulated-user upstream failed: {type(error).__name__}"
                ) from error
            print(
                f"Simulated-user fallback: {type(primary_error).__name__} -> {fallback_model}",
                flush=True,
            )
            return result

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", required=True)
    parser.add_argument("--port", type=int, default=6817)
    parser.add_argument("--model", default="gemini-3.7-flash")
    parser.add_argument(
        "--base-url",
        default=os.environ.get(
            "USER_AGENT_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"
        ),
    )
    args = parser.parse_args()
    load_dotenv(args.env_file)
    api_key = os.getenv("USER_AGENT_API_KEY") or os.getenv("API_KEY")
    if not api_key:
        raise SystemExit("Missing the simulated-user API key")
    uvicorn.run(
        create_app(api_key, args.base_url, args.model),
        host="127.0.0.1",
        port=args.port,
        access_log=False,
    )


if __name__ == "__main__":
    main()
