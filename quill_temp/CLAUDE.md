# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 知识图谱（code-review-graph）

**本项目已配备代码知识图谱。探索代码时优先使用 MCP 工具。**

| 需求 | 使用 |
|------|------|
| 理解整体架构 | `get_architecture_overview` |
| 查找函数/类 | `semantic_search_nodes` |
| 追踪调用关系 | `query_graph` (callers_of / callees_of) |
| 代码审查 | `detect_changes` + `get_review_context` |
| 影响分析 | `get_impact_radius` + `get_affected_flows` |

图谱覆盖：17 文件 / 276 节点 / 2533 边 / 101 执行流。仅在图谱未覆盖时才回退到 Grep/Glob/Read。

## Quill Plugin (羽笔) v4.1

AstrBot creative writing enhancement plugin. Injects anti-refusal protocol + knowledge base content + status bars into LLM system prompts via the `on_llm_request` hook. Message delivery uses AstrBot's built-in `send_message_to_user` tool — **no custom FunctionTool registration**.

## Request/Response Flow (v4.1 Current)

```
用户消息 → [流式控制 ← 用户可控] → [激活检测] → [改写工具描述] → [注入 Prompt]
        → LLM 第一轮生成 → [send_message_to_user 调用, on_using_llm_tool 拦截]
        → [清理 Markdown + 格式化第一轮 [LOVE_DATA] 或 [STATUS]]
        → LLM 第二轮生成（尾巴） → [on_llm_response: 解析 [LOVE_DATA]/[STATUS] + 持久化 session_vars]
        → 发送给用户
```

0. `on_waiting_llm_request` (priority 100): 根据用户 `/stream on|off|auto` 偏好控制流式，拦截 `/reinject`
1. `on_llm_request` (priority 100): 三路激活检测 + 改写 `send_message_to_user` 描述 + `PromptBuilder` 四层装配 + `inject_prompt()` 注入
2. `on_using_llm_tool` (priority 200, **工具执行前**): 剥离 Markdown + 格式化第一轮消息中的 `[LOVE_DATA]` 或 `[STATUS]`
3. LLM 调用 `send_message_to_user` 发送故事正文
4. `on_llm_tool_respond` (priority 10): 检测工具调用后可选停止 agent loop
5. `on_llm_response` (priority 10): Base64 解密 + 解析 `[LOVE_DATA]` / `[STATUS]` 持久化 session_vars + 格式化状态栏 + 拒绝检测

### 尾巴（第二轮输出）

设置 `agent.stop_on_tool_call: false` 时 agent loop 继续：
- 第一轮：故事正文 → `send_message_to_user`
- 第二轮（尾巴）：`[LOVE_DATA]` + 3个剧情走向选项 → 直接 content 输出
- `on_llm_response` 中的状态栏处理**不依赖** `_quill_activated` 标记（因为第二轮时标记已被重置为 False）

## Status Bar System

**当前使用 `[LOVE_DATA]` 单行管道格式，向后兼容 `[STATUS]` 多行格式。**

LLM 输出格式：
```
[LOVE_DATA] {好感度} | {关系阶段} | {心情} | {位置} | {穿着} | {当前想法}
```

处理流程：
1. `on_llm_response` 用 `_LOVE_DATA_RE` 正则捕获 `[LOVE_DATA]` 行 → 调用 `_format_love_data()` 解析 → `_persist_status_vars()` 持久化 → 替换为格式化版本（每字段一行）
2. 第一轮工具消息中也尝试解析（`on_using_llm_tool` 安全网）
3. 兼容旧 `[STATUS]...[/STATUS]` 格式（`_STATUS_RE` + `_parse_legacy_status()`）

**关键文件：** `main.py` 行 63 `_LOVE_DATA_RE` / 行 296 `_format_love_data()` / 行 314 `_parse_legacy_status()`

## Config

```yaml
performance:
  max_prompt_length: 50000
  min_output_length: 800

status_bar:
  enabled: true
  format_template: "**状态栏**\n```\n{content}\n```"

agent:
  stop_on_tool_call: false         # false=尾巴可用，true=工具后停止
```

## Architecture

**模块：** `main.py` + `activation.py` + `state.py` + `kb.py` + `worldbook.py` + `prompt_builder.py` + `commands.py` + `encryption.py` + `_route_core.py` + `web_routes.py` + `quill_desktop.py`

**三个内容系统：**
- 知识库（HOW）— SQLite + FTS5，`kb.py`
- 世界书（WHERE）— JSON，`worldbook.py`，`worldbooks/` 目录
- 角色卡（WHO）— AstrBot `data_v4.db`

### Prompt 四层

| 层 | 内容 | 优先级 |
|----|------|--------|
| 0 | 反拒绝协议 + 发送协议 + 状态栏协议 + 当前状态值 | 0（永不截断） |
| 1 | 常驻 KB + 世界书常驻 + 随机池 | 3 |
| 2 | 关键词匹配 KB/WB | 10（最先截断） |
| 3 | 安全包裹 | 1 |

`skip_constants`: 连续激活轮次跳过 Layer 1 常驻。`_dedup_by_category()`: 同 category 条目上限控制。

## Worldbooks

当前 `worldbooks/` 目录（JSON，Quill 格式）：

| 文件 | 条目 | 说明 |
|------|------|------|
| `示例世界书.json` | 7 | 教学示例 |
| `幻想乡-东方Project.json` | 37 | 东方Project 世界观 |
| `塔卫二邪恶温床.json` | 33 | 明日方舟终末地 NSFW 二创融合（已增强） |
| `明日方舟-泰拉大陆.json` | 143 | 明日方舟女干员全量（发色/瞳色/对话风格） |
| `明日方舟终末地_官方设定.json` | 37 | 终末地官方设定 |
| `Bang_Dream_Neo.json` | 42 | BanG Dream! 世界观 |

**格式：**
```json
{
  "name": "世界书名称",
  "description": "描述",
  "version": "1.0",
  "entries": [
    {
      "id": "unique_id",
      "title": "条目名称",
      "content": "正文",
      "keys": ["触发词1", "触发词2"],
      "enabled": true,
      "is_constant": false,   # true=常驻注入
      "inject_position": 2    # 1=Layer 1 常驻 2=Layer 2 关键词
    }
  ]
}
```

**绑定：** 聊天中 `/wb <世界书名>` 绑定。

## Testing

```bash
# 语法检查
python -m py_compile activation.py state.py kb.py worldbook.py prompt_builder.py encryption.py

# 模块自测
python activation.py     # 15 tests
python state.py          # 异步并发、LRU 驱逐、session_vars
python kb.py             # CRUD、FTS5、category 去重
python worldbook.py      # CRUD、deep-copy、路径验证
python prompt_builder.py # 四层装配、截断、注入、回退
python encryption.py     # Base64 编解码
```

## Known Issues

- **Python 3.14+ 花引号 SyntaxError**: 用 `chr(0x201c)` / `「」` 替代
- **_validate_name 拒绝全角标点**: 世界书文件名仅允许 `[a-zA-Z0-9_\-一-鿿]`
- **_route_core.py 双模式导入**: try/except `from .worldbook` / `from worldbook`
- **状态栏在第二轮输出而非第一轮消息中**: `on_llm_response` 处理不依赖 `_quill_activated`
