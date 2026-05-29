# UI Style Refresh Design Spec

**Project:** AI Group Roleplays
**Date:** 2026-05-29
**Scope:** Frontend visual refresh — no backend changes, no new features

## Goals

Modernize the frontend UI while preserving all existing functionality. The current design uses Element Plus defaults with ad-hoc Tailwind utilities and no design system.

## Design Decisions

### 1. Dual Theme System

**Dark mode ("Night"):** Deep immersive — `#0f172a` base, `#1e293b` surfaces, blue-purple neon accents with glow effects.

**Light mode ("Day"):** Clean white — `#f8fafc` base, white cards, Indigo/Violet purple accents, subtle borders.

**Switching:** Auto-detect `prefers-color-scheme` on first visit. Manual toggle in header overrides and persists to localStorage. Default fallback: dark.

### 2. Accent Color Palette

```
Primary:   #3b82f6 → #6366f1 (blue-indigo gradient)
Secondary: #6366f1 → #a855f7 (indigo-purple gradient)
Success:   #10b981
Warning:   #f59e0b
Danger:    #ef4444
```

Dark mode accents get `box-shadow: 0 0 20px rgba(color, 0.4)` glow.
Light mode accents use flat colors, no glow.

### 3. Layout — Collapsible Sidebar

Two states, user-togglable via a button in the sidebar:

| State | Width | Content |
|-------|-------|---------|
| Full sidebar | 220px | Icon + label text for each nav item |
| Icon sidebar | 48px | Icon only, tooltip on hover, expand animation |

Preference persists to localStorage. Header bar always spans full width.

### 4. Typography

```css
font-family: 'Inter', 'Sarasa Gothic UI SC', system-ui, sans-serif;
```

- English: Inter (Google Fonts CDN)
- Chinese: Sarasa Gothic UI SC (更纱黑体 UI SC) — local or CDN fallback to system sans-serif
- Monospace (code blocks, if any): JetBrains Mono

Scale:
- H1: 24px / font-bold
- H2: 20px / font-semibold
- Body: 14px / font-normal
- Small/meta: 12px / text-secondary

### 5. Card & Surface Styling

```
Border radius: 6px
Border: 1px solid (theme-aware: #334155 dark / #e2e8f0 light)
Shadow: none
Hover: border-color lightens
```

No box-shadow, no glass-morphism on management cards. Clean and flat.

### 6. Chat Interface (B — Side Bar Style)

```
┌─────────────────────────────────────┐
│  [U]  你                  14:32     │
│  │ 城门守卫是谁？我想和他对话       │
│  │ (紫色右边条)                     │
├─────────────────────────────────────┤
│  [艾] 艾莉丝              14:32     │
│  │ 城门守卫是老骑士加文，他靠在... │
│  │ (角色专属左边条，紫色)           │
├─────────────────────────────────────┤
│  [加] 加文                14:32     │
│  │ "嗯？什么事？" 老骑士揉了揉...   │
│  │ (角色专属左边条，琥珀色)         │
└─────────────────────────────────────┘
```

- User messages: right-aligned, indigo right border
- AI messages: left-aligned, character-specific left border color
- Character avatar: 32px circle with gradient background (character-specific)
- Character name: colored label above message
- Timestamp: small gray text next to name
- Message card: 6px radius, 1px border, no shadow, theme background
- Streaming cursor: blinking `▌` at end of content

### 7. Element Plus Theme Override

Override Element Plus CSS variables to match the theme rather than restyling individual components:

- `--el-color-primary`: mapped to accent blue
- `--el-bg-color`: mapped to theme surface
- `--el-text-color-primary`: mapped to theme text
- `--el-border-color`: mapped to theme border
- Button, input, dialog, table, card all inherit from these variables

### 8. Implementation Approach

**CSS architecture:**
- Tailwind CSS 4 `@theme` directive for design tokens (colors, spacing, border-radius)
- CSS custom properties (`--theme-bg`, `--theme-text`, etc.) toggled via `[data-theme="dark"]` / `[data-theme="light"]` on `<html>`
- Element Plus theme override via `@element-plus/theme-chalk` variable overrides

**Files to modify:**
- `src/style.css` — theme tokens, global resets, font imports
- `src/App.vue` — theme class/data-attribute on root
- `src/components/AppLayout.vue` — sidebar collapse toggle, header theme toggle
- `src/components/ChatBubble.vue` — side-bar chat style
- `src/views/ChatView.vue` — chat area styling
- All views — update Tailwind classes from hardcoded colors to theme tokens

**Files to add:**
- `src/composables/useTheme.ts` — theme state, auto-detect, toggle, persist
- `src/composables/useSidebar.ts` — sidebar state, toggle, persist

**Not changing:**
- No backend changes
- No new features or routes
- No Element Plus component replacement
- No layout structure change (aside + header + main stays)

## Out of Scope

- Mobile responsive redesign
- Animation/transition overhaul
- Custom component library (keep using Element Plus)
- New pages or features
