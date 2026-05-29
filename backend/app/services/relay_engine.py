import json
from typing import AsyncIterator
from app.services.ai_client import call_ai_stream


def build_system_prompt(room_config: dict, character_id: str) -> str:
    """Build the system prompt for a specific character."""
    base = room_config.get("system_prompt", "")
    char = next((c for c in room_config["characters"] if c["id"] == character_id), None)
    if not char:
        raise ValueError(f"Character {character_id} not found")
    return f"{base}\n\n你扮演：{char['name']}\n角色设定：{char['card']}"


def build_character_messages(
    room_config: dict,
    character_id: str,
    history: list[dict],
    max_history: int = 4,
) -> list[dict]:
    """Build the messages array for calling a specific character's AI."""
    system = build_system_prompt(room_config, character_id)
    messages = [{"role": "system", "content": system}]

    char = next(c for c in room_config["characters"] if c["id"] == character_id)
    char_name = char["name"]

    # Collect own recent assistant messages
    own_history = []
    for msg in history:
        if msg["role"] == "assistant" and msg["speaker"] == char_name:
            own_history.append({"role": "assistant", "content": msg["content"]})

    # Limit to max_history
    if len(own_history) > max_history:
        own_history = own_history[-max_history:]

    messages.extend(own_history)

    # Add all recent messages (user + others) after own history
    for msg in history:
        if msg["speaker"] == char_name:
            continue  # Already included as assistant
        if msg["role"] == "user":
            messages.append({"role": "user", "content": f"【{msg['speaker']}】：{msg['content']}"})
        else:
            # Other AI's messages appear as user role with name tag
            messages.append({"role": "user", "content": f"【{msg['speaker']}】：{msg['content']}"})

    return messages


async def execute_relay(
    room_config: dict,
    history: list[dict],
    api_key: str,
    provider_base_url: str,
    on_token,
    on_turn_done,
    on_error,
) -> list[dict]:
    """Execute one full relay round. Returns list of new messages."""
    relay_order = room_config.get("relay_order", [])
    characters = {c["id"]: c for c in room_config["characters"]}
    max_history = room_config.get("history_depth", 4)
    new_messages = []

    for char_id in relay_order:
        char = characters.get(char_id)
        if not char:
            continue

        model = char.get("model", "deepseek-chat")
        messages = build_character_messages(room_config, char_id, history + new_messages, max_history)

        full_content = ""
        try:
            async for delta in call_ai_stream(provider_base_url, api_key, model, messages):
                full_content += delta
                await on_token({"speaker": char["name"], "delta": delta})

            new_msg = {
                "role": "assistant",
                "speaker": char["name"],
                "content": full_content,
            }
            new_messages.append(new_msg)
            await on_turn_done({"speaker": char["name"]})

        except Exception as e:
            await on_error({"speaker": char["name"], "error": str(e)})
            break  # Stop relay on error

    return new_messages
