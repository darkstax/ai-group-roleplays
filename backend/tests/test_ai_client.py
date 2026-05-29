import pytest
from app.services.ai_client import build_request_body


def test_build_request_body():
    messages = [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Hello"},
    ]
    body = build_request_body("gpt-4o", messages, stream=True)
    assert body["model"] == "gpt-4o"
    assert body["messages"] == messages
    assert body["stream"] is True


def test_build_request_body_no_stream():
    messages = [{"role": "user", "content": "Hi"}]
    body = build_request_body("deepseek-chat", messages, stream=False)
    assert body["stream"] is False
