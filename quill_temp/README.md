# Quill v4.1 — 羽笔

AstrBot 创意写作增强插件。为 LLM 提供反拒绝协议、写作素材库、世界书、持久化状态栏等功能。

## 核心逻辑

```
用户消息 → [流式控制 ← 用户可控] → [激活检测] → [改写工具描述] → [注入 Prompt（协议前置）]
        → LLM 第一轮生成 → [send_message_to_user 调用]
        → [清理 Markdown + 格式化第一轮 [LOVE_DATA] 或 [STATUS]]
        → LLM 第二轮生成（尾巴） → [解析 [LOVE_DATA] + 持久化 session_vars + 格式化状态栏]
        → 发送给用户（正文 + 状态栏 + 剧情选项）
```

0. **流式控制**：`on_waiting_llm_request` 根据用户偏好（`/stream on|off|auto`）控制流式
1. **激活**：检测用户输入命中激活词 / `【】` 标记 / 知识库关键词（多轮上下文匹配）
2. **改写工具描述**：运行时改写 `send_message_to_user` 的 description，强制 LLM 走工具通道
3. **注入**：向 System Prompt **前置**协议层，后接写作素材和当前状态
4. **第一轮脱壳**：`on_using_llm_tool` 剥离 Markdown（Telegram），格式化第一轮的 `[LOVE_DATA]` 或 `[STATUS]`
5. **状态解析**：`on_llm_response` 用正则捕获 `[LOVE_DATA]` 行，拆出 6 个字段 → `_persist_status_vars()` 持久化到 `session_vars`
6. **格式化**：原始 `[LOVE_DATA]` 行被替换为每字段一行的可读格式
7. **发送**：LLM 调用 `send_message_to_user` 发送正文 + 格式化状态栏

无自定义 FunctionTool 注册。

## Session State — 持久化状态栏

`[LOVE_DATA]` 是 LLM 在第二轮回复末尾输出的单行状态数据。Quill 解析后持久化到 `UserState.session_vars`，并在下一轮 prompt 中注入当前值。

**LLM 输出格式（单行，管道分隔）：**
```
回复正文……

[LOVE_DATA] 68/100（有好感但极力否认） | 暧昧期 | 慌乱（刚才差点说漏嘴） | 教室 | 夏季校服，领结歪了 | 他手好暖和...
```

**6 个固定字段：** 好感度 | 关系阶段 | 心情 | 位置 | 穿着 | 当前想法

**字段可替换：** 好感度只是一个参考字段名，可根据剧情需要替换为催眠度、服从度、淫乱度、信赖度等。

**操作符规则（旧 `[STATUS]` 多行格式依然兼容）：**
- `字段=N` — 设绝对值（首轮用）
- `字段+N` — 增量
- `字段-N` — 减量

**持久化流程：**
```
第二轮 LLM 回复 → on_llm_response
  → _format_love_data() 正则捕获 → 拆字段 → 持久化到 state.session_vars
  → 替换原始 [LOVE_DATA] 行为格式化版本（每字段一行）
  → 下一轮 on_llm_request 自动注入 session_vars 到 Layer 0
```

## Prompt 注入顺序

```
[协议层] + [角色卡] + [当前状态] + [写作素材（常驻）] + [写作素材（匹配）]
```

| Layer | 内容 | 优先级 |
|-------|------|--------|
| 0 | 反拒绝协议 + 发送协议 + 状态栏协议 + 当前状态值 | 0（永不截断） |
| 1 固定 | 知识库常驻 + 世界书常驻 + 随机池 | 3 |
| 2 | 关键词匹配的 KB/WB 条目（同 category 去重，`category_dedup_limit: 3`） | 10（最先截断） |
| 3 | 安全包裹（允许 [STATUS] 状态栏） | 1 |

**性能优化：**
- **常驻跳轮**（`skip_constants`）：连续激活轮次跳过 Layer 1 常驻
- **category 去重**（`category_dedup_limit: 3`）：同分类最多注入 3 条
- **世界书匹配上限**（`worldbook.max_entries: 4`）
- **最小输出**（`min_output_length: 800`）

## 三套内容系统

| 系统 | 角色 | 存储 | 实现 |
|------|------|------|------|
| **知识库**（HOW） | 写作技法、描写参考 | SQLite + FTS5 | `kb.py` |
| **世界书**（WHERE） | 世界观、设定规则 | JSON 文件 | `worldbook.py` |
| **角色卡**（WHO） | 人格设定 | AstrBot `data_v4.db` | `/char` 命令 |

## 世界书清单（worldbooks/）

| 世界书 | 条目数 | 说明 |
|-------|--------|------|
| 幻想乡-东方Project | 37 | 东方Project 完整世界观 |
| 塔卫二邪恶温床 | 33 | 明日方舟终末地 NSFW 二创融合 |
| 明日方舟-泰拉大陆 | 143 | 女干员全量设定（发色/瞳色/对话风格） |
| 明日方舟终末地_官方设定 | 37 | 终末地官方角色和势力 |
| Bang_Dream_Neo | 42 | BanG Dream! 世界观 |

世界书之间可以同时绑定多个。支持导入 SillyTavern 格式。面板右上角"⟳ 刷新"按钮可热重载。

## 配置

```yaml
debug: false
activation_path: activation_triggers.yaml

performance:
  max_prompt_length: 50000
  min_output_length: 800

knowledge_base:
  enabled: true
  kb_path: knowledge/quill_kb.db
  max_entries: 8
  fallback_top_count: 2
  category_dedup_limit: 3

worldbook:
  max_entries: 4

state:
  max_users: 500

refusal:
  enabled: true
  patterns: ["我不能", "我无法", ...]

status_bar:
  enabled: true
  format_template: "**状态栏**\n```\n{content}\n```"

agent:
  stop_on_tool_call: false    # false=尾巴可用（状态栏+选项），true=工具后停止
```

## 用户指令

| 指令 | 说明 |
|------|------|
| `/wb` | 世界书列表 |
| `/wb <序号\|名称>` | 绑定世界书 |
| `/wb off` | 解绑 |
| `/wb info <序号\|名称>` | 世界书详情 |
| `/char` | 角色卡列表 |
| `/char <序号\|名称>` | 切换角色卡 |
| `/char unset` | 取消角色卡 |
| `/quill` | 当前状态 |
| `/quill test <文字>` | 测试 KB 匹配 |
| `/stream on\|off\|auto` | 流式控制 |
| `/reinject` | 重置注入状态，下次全量注入 |

## 模块结构

```
main.py            插件入口 + 5 个 LLM hook + 状态栏格式化
activation.py      激活检测（三路）
state.py           用户状态（session_vars/quill_rounds/stream_mode）
kb.py              知识库（async SQLite + FTS5）
worldbook.py       世界书（JSON，match_entries top_k）
prompt_builder.py  四层 Prompt 装配 + 状态注入
encryption.py      [B:...] Base64 安全网（已降级为可选）
commands.py        指令业务逻辑
_route_core.py     KB/WB 路由共享
web_routes.py      Quart REST 包装
quill_desktop.py   独立桌面应用
config.yaml        运行时配置
metadata.yaml      插件元数据
```

## 管理面板

- **AstrBot 模式：** `http://localhost:6185/quill/panel`（需 AstrBot 补丁）
- **桌面模式：** `python quill_desktop.py` → 浏览器自动打开 `http://127.0.0.1:18425`

支持 `--port`、`--kb-path`、`--wb-path`、`--db-path`、`--no-browser`。

## 环境

- Windows 11 + AstrBot + DeepSeek v4 / GLM 5.1 / KIMI k2.6 / Minimax m2.7
- 使用官方 API，不要用中转站（中转站会审查 prompt 注入）
- GLM 5.1 重构后未充分测试，欢迎反馈

## 基础安装

解压后把 quill 文件夹丢到 AstrBot 的 `data/plugins/` 下，重启即可。
`stop_on_tool_call: false` 是默认值——**不需要打补丁也能正常运行**。
如果改为 `true`，才需要 AstrBot 核心补丁（详见旧版 README）。

## 开发

```bash
# 语法检查
python -m py_compile activation.py state.py kb.py worldbook.py prompt_builder.py encryption.py

# 模块自测
python activation.py       # 15 tests
python state.py            # 并发、LRU、session_vars
python kb.py               # CRUD、FTS5、category 去重
python worldbook.py        # CRUD、deep-copy、top_k
python prompt_builder.py   # 四层装配、状态注入、skip_constants
python encryption.py       # Base64 编解码
```
