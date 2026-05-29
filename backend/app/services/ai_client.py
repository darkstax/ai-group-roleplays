import httpx
import json
from typing import AsyncIterator, Optional


def build_request_body(model: str, messages: list[dict], stream: bool = True,
                       temperature: float = 0.7,
                       thinking: bool = False, thinking_budget: int = 4096) -> dict:
    body = {
        "model": model,
        "messages": messages,
        "stream": stream,
        "temperature": temperature,
    }
    if thinking:
        body["thinking"] = {
            "type": "enabled",
            "budget": thinking_budget,
        }
        body.pop("temperature", None)  # thinking mode doesn't support custom temperature
    return body


async def call_ai_stream(
    base_url: str,
    api_key: str,
    model: str,
    messages: list[dict],
    timeout: float = 30.0,
    temperature: float = 0.7,
    thinking: bool = False,
    thinking_budget: int = 4096,
) -> AsyncIterator[str]:
    """Call OpenAI-compatible API with streaming. Yields content deltas."""
    url = f"{base_url.rstrip('/')}/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    body = build_request_body(model, messages, stream=True,
                               temperature=temperature,
                               thinking=thinking, thinking_budget=thinking_budget)

    async with httpx.AsyncClient(timeout=timeout) as client:
        async with client.stream("POST", url, headers=headers, json=body) as response:
            if response.status_code != 200:
                error_body = await response.aread()
                error_text = error_body.decode("utf-8", errors="replace")[:500]
                raise httpx.HTTPStatusError(
                    f"AI API error {response.status_code}: {error_text}",
                    request=response.request,
                    response=response,
                )
            async for line in response.aiter_lines():
                if not line.startswith("data: "):
                    continue
                data = line[6:]
                if data.strip() == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                    choices = chunk.get("choices", [])
                    if not choices:
                        continue
                    delta = choices[0].get("delta", {})
                    content = delta.get("content", "")
                    if content:
                        yield content
                except json.JSONDecodeError:
                    continue


async def call_ai_sync(
    base_url: str,
    api_key: str,
    model: str,
    messages: list[dict],
    timeout: float = 30.0,
    temperature: float = 0.7,
    thinking: bool = False,
    thinking_budget: int = 4096,
) -> str:
    """Call OpenAI-compatible API without streaming. Returns full response."""
    url = f"{base_url.rstrip('/')}/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    body = build_request_body(model, messages, stream=False,
                               temperature=temperature,
                               thinking=thinking, thinking_budget=thinking_budget)

    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(url, headers=headers, json=body)
        resp.raise_for_status()
        data = resp.json()
        choices = data.get("choices", [])
        if not choices:
            return ""
        return choices[0].get("message", {}).get("content", "")
