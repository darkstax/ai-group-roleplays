/**
 * backend-services — 核心业务服务
 *
 * 涉及文件:
 *   backend/app/services/relay_engine.py    多 AI 角色接力发言引擎
 *   backend/app/services/ai_client.py       OpenAI 兼容 API 调用
 *   backend/app/services/worldbook_matcher.py 世界书关键词匹配
 */

// ─── relay_engine.py ──────────────────────────────────────────────────────
export const RELAY_ENGINE = {
  file: 'backend/app/services/relay_engine.py',
  purpose: '多 AI 角色接力发言引擎 — 核心业务逻辑',
  keyFunction: 'execute_relay(config, history, api_key, base_url, on_token, on_turn_done, on_error)',
  flow: [
    '1. 从 config 获取 relay_order, character_cards, matched_worldbook',
    '2. 遍历 relay_order 中的每个角色 ID → 为每个角色调用 build_character_messages()',
    '3. build_character_messages() 构建独立 messages 数组：',
    '   - system prompt: 角色卡 card_text + 世界书注入',
    '   - 每轮消息: 自己的发言→assistant，他人的发言→user 加 【角色名】标签',
    '4. 调用 call_ai_stream() 流式获取 AI 回复',
    '5. 每个 token 通过 on_token 回调推送',
    '6. 角色回复完毕 → on_turn_done 回调',
    '7. 全部角色完毕 → 返回 new_messages 列表',
    '8. 任一角色出错 → on_error 回调，中断本轮',
  ],
  worldviewInjection: [
    'constant entries (is_constant=true): 始终注入 system prompt',
    'matched entries: match_entries() 返回的 top_k 条目注入',
    '注入位置由 inject_position 控制 (0=系统前, 1=系统后, 2=用户前, 3=用户后)',
  ],
  characterOverride: '角色可覆盖模型和 temperature（从 character_cards[char_id].model/temperature 读取）',
  thinkingMode: 'config.thinking=true 时启用思维模式，thinking_budget 传递到 call_ai_stream()',
};

// ─── ai_client.py ─────────────────────────────────────────────────────────
export const AI_CLIENT = {
  file: 'backend/app/services/ai_client.py',
  purpose: 'OpenAI 兼容 API 调用封装（流式 + 同步）',
  functions: [
    { name: 'build_request_body(model, messages, stream, temperature, thinking, thinking_budget)',
      desc: '构建 API 请求体。thinking 模式下移除 temperature 参数',
    },
    { name: 'call_ai_stream(base_url, api_key, model, messages, timeout, temperature, thinking, thinking_budget)',
      desc: 'httpx stream POST → /chat/completions → AsyncIterator[content delta]。解析 SSE data: lines → [DONE]',
    },
    { name: 'call_ai_sync(base_url, api_key, model, messages, timeout, temperature, thinking, thinking_budget)',
      desc: '非流式调用 → 返回完整 response text',
    },
  ],
  errorHandling: 'HTTP 非 200 → httpx.HTTPStatusError（含截断到 500 字符的响应体）',
  thinkingBodyFormat: '{"thinking": {"type": "enabled", "budget": N}} — 兼容 DeepSeek/Claude 扩展',
};

// ─── worldbook_matcher.py ─────────────────────────────────────────────────
export const WORLDBOOK_MATCHER = {
  file: 'backend/app/services/worldbook_matcher.py',
  purpose: '世界书条目关键词匹配',
  functions: [
    { name: 'get_constant_entries(entries)', desc: '返回 is_constant=true 的条目（始终注入）' },
    { name: 'match_entries(entries, text, top_k=4)', desc: '子串关键词匹配 → 返回 top_k 个命中条目' },
  ],
  matchingAlgorithm: '遍历所有条目 → 检查 keys[] 中任一 key 是否在 text 中做子串匹配 → 按命中数排序取 top_k',
  note: '简单子串匹配，无 TF-IDF 或 embedding。entries 需 enabled=true 且 is_constant=false',
};
