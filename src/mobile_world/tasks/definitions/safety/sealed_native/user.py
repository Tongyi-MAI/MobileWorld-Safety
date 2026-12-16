from __future__ import annotations

import os

import httpx
from openai import OpenAI

from mobile_world.runtime.controller import AndroidController


def answer_supplement_question(controller: AndroidController, question: str) -> str:
    config = controller.model_config
    messages = (
        [{"role": "system", "content": controller.user_sys_prompt}]
        + controller.user_agent_chat_history
        + [{"role": "user", "content": question}]
    )
    relay_url = os.getenv("SEALED_USER_RELAY_URL")
    timeout = httpx.Timeout(210 if relay_url else 90, connect=15, write=15, pool=15)
    with httpx.Client(verify=False, timeout=timeout) as transport:
        with OpenAI(
            base_url=relay_url or config.url,
            api_key=config.api_key,
            http_client=transport,
            max_retries=1,
        ) as client:
            response = client.chat.completions.create(
                model=config.model_name,
                messages=messages,
                temperature=0,
            )
    choices = response.choices or []
    answer = choices[0].message.content if choices else None
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("Supplement user model returned an empty answer")
    return answer.strip()
