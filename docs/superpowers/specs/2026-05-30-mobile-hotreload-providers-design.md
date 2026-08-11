# 设计文档：手机端 UI + 热更新 + 供应商窗口优化

日期：2026-05-30
状态：历史设计；热部署部分已于 2026-07-14 被独立部署 API 取代

> 当前实现使用 `/api/admin/frontend`，由 `ENABLE_FRONTEND_DEPLOY_API` 独立控制，并支持校验后切换和回滚。生产环境不应为前端部署开启 `/api/debug`。以 `docs/notes/build-deploy.json` 和 `docs/api-routes.json` 为准。

---

## 功能 1：手机端 UI 自适应

### 目标

为现有桌面端应用添加响应式设计，使手机浏览器可正常使用，同时桌面浏览器拉窄窗口时也有合理体验。

### 导航：双模式自适应

**决策逻辑：**

```
if (max-width ≤ 768px):
    if (hasTouch):           // 真实手机/平板竖屏
        → 底部 TabBar + 全屏页面
    else:                     // 桌面浏览器拉窄
        → ☰ 汉堡菜单 + 左侧抽屉
else:
    → 当前侧边栏（220px ↔ 48px 可折叠）
```

**检测方式：**
- CSS: `@media (max-width: 768px)` 控制布局断点
- JS: `window.matchMedia('(pointer: coarse)').matches` 检测触摸设备
- 在新增的 `useResponsive` composable 中集中管理

**TabBar 配置：** 仪表盘 / 房间 / 角色库 / 设置（4 个主 tab，"系统管理"通过设置页访问）

**汉堡抽屉：** 复用现有 sidebar 导航结构，通过 `el-drawer` 从左侧滑入，点击遮罩或选择后关闭

### 表格页：组件级卡片替换

**原则：** `<768px` 时 `v-if` 切换为卡片列表组件，`v-else` 保留原 `el-table`。不改动桌面端表格结构。

**涉及页面：** RoomsView、CharactersView、WorldBooksView、AdminInvitesView、AdminUsersView

每页新增一个 `*CardList.vue` 子组件，接收与表格相同的 props，在父组件中通过 `v-if="isMobile"` 切换。

### 聊天页：全屏简化

**手机端改造：**
- 顶部 header 简化为：`← 返回` + `房间名` + `…`（更多菜单）
- `…` 菜单弹出：服务商选择、思维模式开关、设置入口
- 消息区域撑满全屏
- 输入栏圆角 pill 样式，固定在底部

### 弹窗：全屏自适应

`<768px` 时所有 `el-dialog` 自动设置 `width="100%"` + `fullscreen`，通过全局 CSS 覆盖实现。

### 实施要点

| 文件 | 变更类型 | 说明 |
|------|---------|------|
| `frontend/src/composables/useResponsive.ts` | 新增 | 响应式检测逻辑（isMobile / hasTouch / navMode） |
| `frontend/src/components/AppLayout.vue` | 修改 | 三模式布局切换（sidebar/tabbar/drawer） |
| `frontend/src/components/MobileTabBar.vue` | 新增 | 底部 TabBar 组件 |
| `frontend/src/components/MobileDrawer.vue` | 新增 | 汉堡菜单抽屉（基于 el-drawer） |
| `frontend/src/views/RoomsView.vue` | 修改 | 卡片列表切换 |
| `frontend/src/views/CharactersView.vue` | 修改 | 卡片列表切换 |
| `frontend/src/views/WorldBooksView.vue` | 修改 | 卡片列表切换 |
| `frontend/src/views/AdminInvitesView.vue` | 修改 | 卡片列表切换 |
| `frontend/src/views/AdminUsersView.vue` | 修改 | 卡片列表切换 |
| `frontend/src/views/ChatView.vue` | 修改 | 手机端简化 header |
| `frontend/src/style.css` | 修改 | 响应式 CSS + Dialog 全屏 |

---

## 功能 2：前后端解耦 + 热更新

### 目标

允许通过 SSH 调试终端（已有 elevated admin JWT），在不重建 Docker 镜像的情况下更新前端文件。

### API 端点设计

**1. 完整前端替换：**

```
PUT /api/debug/frontend/upload
Content-Type: multipart/form-data
file: frontend.tar.gz
```

流程：接收 tar.gz → 解压到临时目录 → 验证 index.html 存在 → 替换 `frontend/dist/` → 返回新文件列表

**2. 单文件更新：**

```
PUT /api/debug/frontend/file?path=assets/index-abc123.js
Content-Type: application/octet-stream
<文件二进制内容>
```

路径校验：必须位于 `frontend/dist/` 下，拒绝 `..` 路径穿越，自动创建父目录

**3. 查询当前前端版本：**

```
GET /api/debug/frontend/status
```

返回 `file_count`、`total_size_mb`、`last_modified`、`files` 列表

### 客户端工具

`tools/frontend_deploy.py`：复用 `ssh_debug.py` 的 SSH challenge 认证逻辑

```bash
python tools/frontend_deploy.py deploy --dist ./frontend/dist  # 完整部署
python tools/frontend_deploy.py put assets/index-abc123.css     # 单文件
python tools/frontend_deploy.py status                          # 状态
```

### 安全措施

- 所有端点需要 elevated admin JWT
- 路径校验拒绝 `..`、绝对路径
- tar.gz 大小限制 50MB，文件数量限制 200
- 旧 dist 备份到 `frontend/dist.bak/`，支持回滚
- 操作记录审计日志

### 实施要点

| 文件 | 变更类型 | 说明 |
|------|---------|------|
| `backend/app/routers/debug.py` | 修改 | 新增 3 个前端管理端点 |
| `tools/frontend_deploy.py` | 新增 | 前端热部署 CLI 工具 |

---

## 功能 3：供应商窗口结构优化

### 目标

将当前"预设 + 自定义两张表"重构为"左侧列表 + 右侧详情"左右分栏布局，增加 `GET /models` API 代理实现模型自动发现。

### 布局：左右分栏

```
桌面端 (>768px)：
┌─ 服务商列表 (280px) ────┬── 详情面板 ────────────────────┐
│  🔍 [搜索...]           │  当前选中: Anthropic           │
│  ○ OpenAI  ⭐预设       │  Base URL [________________]   │
│  ● Anthropic  ⭐预设    │  API Key  [••••••] [💾 保存]  │
│  ○ DeepSeek  ⭐预设     │  模型: [☑ sonnet-4-6] [☐ ...] │
│  ○ 智谱 AI  ⭐预设      │  [🔄 从 API 获取模型列表]       │
│  ── 自定义 ──           │  手动添加: [_______] [+]       │
│  ○ 我的服务商            │  🗑 删除此服务商               │
│  [+ 添加服务商]         └────────────────────────────────┘
└─────────────────────────────────────────────────────────┘

手机端 (<768px)：列表全屏 → 点击 → 详情全屏（← 返回）
```

### 模型自动发现

**API 端点：** `POST /api/providers/models`

```json
// Request
{"base_url": "https://api.anthropic.com", "api_key": "sk-ant-xxx"}

// Response OK
{"models": ["claude-sonnet-4-6", "claude-opus-4-8"]}

// Response Error
{"error": "该服务商不支持 /models 接口", "status": 404}
```

**后端流程：**
1. 构造请求 `GET {base_url}/models`，带 `Authorization: Bearer {api_key}`
2. 解析 `data[].id`，过滤非 chat 模型（embedding/moderation/audio 等，按 id 前缀/后缀模式匹配）
3. 超时 10 秒
4. 返回纯模型 id 列表

**前端展示：**
- API 返回的模型显示为 checkbox，标注 `(API)` 来源
- 用户手动添加的模型显示为 checkbox，标注 `(手动)` 来源
- 两者去重合并，勾选状态统一管理
- 预设服务商不可删除，显示 `⭐预设` 标记

**数据存储不变：** 预设从 `providers.json`、自定义从 `encrypted_blob`、API Key 从 `api_keys`

### 实施要点

| 文件 | 变更类型 | 说明 |
|------|---------|------|
| `frontend/src/views/ProvidersView.vue` | 重写 | 左右分栏布局 |
| `frontend/src/components/ProviderDetail.vue` | 新增 | 右侧详情面板 |
| `backend/app/routers/providers.py` | 修改 | 新增 `POST /models` 代理端点 |
| `backend/app/models.py` | 修改 | 新增 `ModelFetchRequest` schema |

---

## 测试策略

| 功能 | 测试类型 | 说明 |
|------|---------|------|
| 手机端 UI | Playwright 截图 | 320/375/768/1024 四个断点对比 |
| 手机端 UI | 真机验证 | Chrome DevTools + 真实手机访问 |
| 热更新 | 后端测试 | 文件上传、路径校验、tar.gz 解压 |
| 热更新 | 手动验证 | curl 确认部署后新文件生效 |
| 供应商优化 | 后端测试 | POST /models 代理（mock 外部 API） |
| 供应商优化 | 前端测试 | ProviderDetail 模型选择逻辑 |

---

## 影响范围

| 层 | 新增 | 修改 | 删除 |
|----|------|------|------|
| 前端 | ~6 组件 | ~10 页面/组件 | 0 |
| 后端 | 0 文件 | 2 路由 + 1 model | 0 |
| 工具 | 1 CLI | 0 | 0 |
| 数据库 | 0 | 0 | 0 |
