import pytest
from app.services.relay_engine import build_character_messages, build_system_prompt


def test_build_system_prompt():
    config = {
        "system_prompt": "You are a roleplay AI.",
        "characters": [
            {"id": "a", "name": "Alice", "card": "A friendly girl."},
        ],
    }
    result = build_system_prompt(config, "a")
    assert "You are a roleplay AI." in result
    assert "Alice" in result
    assert "A friendly girl." in result


def test_build_character_messages_basic():
    config = {
        "system_prompt": "Roleplay.",
        "characters": [
            {"id": "a", "name": "Alice", "card": "Friendly."},
            {"id": "b", "name": "Bob", "card": "Shy."},
        ],
    }
    history = [
        {"role": "user", "speaker": "用户", "content": "Hello"},
        {"role": "assistant", "speaker": "Alice", "content": "Hi there!"},
        {"role": "user", "speaker": "用户", "content": "How are you?"},
    ]
    messages = build_character_messages(config, "a", history, max_history=4)
    assert messages[0]["role"] == "system"
    assert "Alice" in messages[0]["content"]
    user_msgs = [m for m in messages if m["role"] == "user"]
    assert any("How are you?" in m["content"] for m in user_msgs)


def test_build_character_messages_limits_own_history():
    config = {
        "system_prompt": "Roleplay.",
        "characters": [
            {"id": "a", "name": "Alice", "card": "Friendly."},
            {"id": "b", "name": "Bob", "card": "Shy."},
        ],
    }
    history = []
    for i in range(10):
        history.append({"role": "user", "speaker": "用户", "content": f"msg {i}"})
        history.append({"role": "assistant", "speaker": "Alice", "content": f"reply {i}"})

    messages = build_character_messages(config, "a", history, max_history=4)
    assistant_msgs = [m for m in messages if m["role"] == "assistant"]
    assert len(assistant_msgs) <= 4


def test_build_character_messages_others_are_user_role():
    config = {
        "system_prompt": "Roleplay.",
        "characters": [
            {"id": "a", "name": "Alice", "card": "Friendly."},
            {"id": "b", "name": "Bob", "card": "Shy."},
        ],
    }
    history = [
        {"role": "user", "speaker": "用户", "content": "Hello"},
        {"role": "assistant", "speaker": "Bob", "content": "Hi from Bob"},
        {"role": "user", "speaker": "用户", "content": "Continue"},
    ]
    messages = build_character_messages(config, "a", history, max_history=4)
    bob_msgs = [m for m in messages if "Bob" in m.get("content", "") and m["role"] == "user"]
    assert len(bob_msgs) > 0
