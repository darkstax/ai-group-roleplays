import json
import asyncio
from typing import AsyncIterator
from app.services.ai_client import call_ai_stream


def build_system_prompt(room_config: dict, character_id: str) -> str:
    """Build the system prompt for a specific character."""
    base = room_config.get("system_prompt", "")

    # Character card from DB
    character_cards = room_config.get("character_cards", {})
    char_card = character_cards.get(character_id)
    if char_card:
        base = char_card["card_text"]
    else:
        char = next((c for c in room_config.get("characters", []) if c["id"] == character_id), None)
        if char:
            base = f"{base}\n\n你扮演：{char['name']}\n角色设定：{char['card']}"

    # World book content
    matched_wb = room_config.get("matched_worldbook", [])
    if matched_wb:
        wb_text = "\n\n".join(
            f"【{e.get('title', '世界观')}】\n{e.get('content', '')}"
            for e in matched_wb if e.get("content")
        )
        if wb_text:
            base = f"{base}\n\n## 参考世界观设定\n\n{wb_text}"

    # Multi-character relay constraint
    character_cards = room_config.get("character_cards", {})
    relay_order = room_config.get("relay_order", []) or room_config.get("character_ids", [])
    if len(character_cards) > 1 and len(relay_order) > 1:
        other_names = []
        for cid in relay_order:
            cid = str(cid)
            if cid != character_id and cid in character_cards:
                other_names.append(character_cards[cid]["name"])
        if other_names:
            base += (
                f"\n\n## 接力模式约束\n"
                f"当前是多角色接力对话。你只需要扮演 {get_character_name(room_config, character_id)}。\n"
                f"- 只写自己的台词、动作、心理活动，绝对不要替其他角色说话或行动\n"
                f"- 不要写出其他角色（{', '.join(other_names)}）的台词、反应或回应\n"
                f"- 对其他角色的话语做出反应时，用自己的视角和行为来回应，不要替他们补充台词\n"
                f"- 对话对象的言行已经由系统提供在消息历史中，你只需要负责自己角色的输出"
            )

    return base


def get_character_name(room_config: dict, character_id: str) -> str:
    character_cards = room_config.get("character_cards", {})
    char_card = character_cards.get(character_id)
    if char_card:
        return char_card["name"]
    chars = room_config.get("characters", [])
    char = next((c for c in chars if c["id"] == character_id), None)
    if char:
        return char["name"]
    return "AI"


def build_character_messages(
    room_config: dict,
    character_id: str,
    history: list[dict],
    max_history: int = 4,
) -> list[dict]:
    system = build_system_prompt(room_config, character_id)
    messages = [{"role": "system", "content": system}]
    char_name = get_character_name(room_config, character_id)

    own_history = []
    for msg in history:
        if msg.get("role") == "assistant" and msg.get("speaker") == char_name:
            own_history.append({"role": "assistant", "content": msg.get("content", "")})
    if len(own_history) > max_history:
        own_history = own_history[-max_history:]
    messages.extend(own_history)

    # Non-self messages (other characters + user) — also cap to avoid context overflow
    non_self_msgs = []
    for msg in history:
        if msg.get("speaker") == char_name:
            continue
        speaker = msg.get("speaker", "未知")
        non_self_msgs.append({"role": "user", "content": f"【{speaker}】：{msg.get('content', '')}"})
    if len(non_self_msgs) > max_history * 2:
        non_self_msgs = non_self_msgs[-(max_history * 2):]
    messages.extend(non_self_msgs)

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
    character_cards = room_config.get("character_cards", {})
    max_history = room_config.get("history_depth", 4)
    default_model = room_config.get("model", "deepseek-chat")
    thinking = room_config.get("thinking", False)
    thinking_budget = room_config.get("thinking_budget", 4096)
    new_messages = []

    if not relay_order:
        relay_order = room_config.get("character_ids", [])
    if not relay_order and room_config.get("character_id"):
        relay_order = [str(room_config["character_id"])]

    for char_id in relay_order:
        char_id = str(char_id)
        char_card = character_cards.get(char_id, {})
        display_name = get_character_name(room_config, char_id)

        # Per-character model/temperature override
        model = char_card.get("model") or default_model
        temperature = char_card.get("temperature", 0.7)

        messages = build_character_messages(room_config, char_id, history + new_messages, max_history)

        full_content = ""
        try:
            async for delta in call_ai_stream(
                provider_base_url, api_key, model, messages,
                temperature=temperature,
                thinking=thinking, thinking_budget=thinking_budget,
            ):
                full_content += delta
                await on_token({"speaker": display_name, "delta": delta})

            new_msg = {
                "role": "assistant",
                "speaker": display_name,
                "content": full_content,
            }
            new_messages.append(new_msg)
            await on_turn_done({"speaker": display_name})

        except Exception as e:
            await on_error({"speaker": display_name, "error": f"{type(e).__name__}: {e}"})
            break

    return new_messages
