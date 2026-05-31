# Deploy Frontend CLI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Windows-only single-executable CLI that deploys the AI Group Roleplays frontend by default with `build → SSH-authenticated deploy → server status check`, without requiring a local Python runtime.

**Architecture:** A new Node/TypeScript CLI package lives under `tools/deploy-frontend/`. It implements the deploy workflow in small service modules, exposes a CLI entry with `full/build/deploy/status/restart/verify` commands, and is packaged later into a Windows `.exe` via Node SEA. The CLI reuses the project's existing server-side hot-deploy APIs and SSH admin authentication contract.

**Tech Stack:** Node.js 20+, TypeScript, tsx (dev), Node SEA (packaging), `node:child_process`, `node:fs`, `node:crypto`, Vitest (unit tests), existing `PUT /api/debug/frontend/upload` + `GET /api/debug/frontend/status` + `POST /api/auth/ssh/challenge` + `POST /api/auth/ssh/verify`

**Spec:** `docs/superpowers/specs/2026-05-31-deploy-frontend-design.md`

---

## File Structure

- Create: `tools/deploy-frontend/package.json`
- Create: `tools/deploy-frontend/tsconfig.json`
- Create: `tools/deploy-frontend/vitest.config.ts`
- Create: `tools/deploy-frontend/tests/config.test.ts`
- Create: `tools/deploy-frontend/tests/buildRunner.test.ts`
- Create: `tools/deploy-frontend/tests/tarball.test.ts`
- Create: `tools/deploy-frontend/tests/statusClient.test.ts`
- Create: `tools/deploy-frontend/tests/fullCommand.test.ts`
- Create: `tools/deploy-frontend/src/cli.ts`
- Create: `tools/deploy-frontend/src/index.ts`
- Create: `tools/deploy-frontend/src/config.ts`
- Create: `tools/deploy-frontend/src/logger.ts`
- Create: `tools/deploy-frontend/src/httpClient.ts`
- Create: `tools/deploy-frontend/src/authClient.ts`
- Create: `tools/deploy-frontend/src/statusClient.ts`
- Create: `tools/deploy-frontend/src/deployClient.ts`
- Create: `tools/deploy-frontend/src/buildRunner.ts`
- Create: `tools/deploy-frontend/src/tarball.ts`
- Create: `tools/deploy-frontend/src/restartRunner.ts`
- Create: `tools/deploy-frontend/src/verifier.ts`
- Create: `tools/deploy-frontend/src/commands/full.ts`
- Create: `tools/deploy-frontend/src/commands/build.ts`
- Create: `tools/deploy-frontend/src/commands/deploy.ts`
- Create: `tools/deploy-frontend/src/commands/status.ts`
- Create: `tools/deploy-frontend/src/commands/restart.ts`
- Create: `tools/deploy-frontend/src/commands/verify.ts`
- Modify: `docs/dev-commands.json`
- Modify: `docs/superpowers/specs/2026-05-31-deploy-frontend-design.md` (status → Approved after implementation starts, optional)

---

### Task 1: Create CLI package scaffold

**Files:**
- Create: `tools/deploy-frontend/package.json`
- Create: `tools/deploy-frontend/tsconfig.json`
- Create: `tools/deploy-frontend/src/index.ts`
- Create: `tools/deploy-frontend/src/cli.ts`

- [ ] **Step 1: Write the failing test for default command resolution**

```ts
// tools/deploy-frontend/tests/config.test.ts
import { describe, it, expect } from 'vitest'
import { resolveDefaultCommand } from '../src/config'

describe('resolveDefaultCommand', () => {
  it('returns full when no command provided', () => {
    expect(resolveDefaultCommand(undefined)).toBe('full')
  })

  it('returns provided command when present', () => {
    expect(resolveDefaultCommand('status')).toBe('status')
  })
})
```

- [ ] **Step 2: Run test to verify it fails**

Run:
```bash
cd tools/deploy-frontend && npm run test -- --run tests/config.test.ts
```
Expected: FAIL with missing `config` module / unresolved import

- [ ] **Step 3: Create package.json**

```json
{
  "name": "deploy-frontend",
  "version": "0.1.0",
  "private": true,
  "type": "module",
  "bin": {
    "deploy-frontend": "./src/cli.ts"
  },
  "scripts": {
    "dev": "tsx src/cli.ts",
    "test": "vitest run",
    "typecheck": "tsc -p tsconfig.json --noEmit"
  },
  "dependencies": {},
  "devDependencies": {
    "tsx": "^4.19.4",
    "typescript": "~5.7.3",
    "vitest": "^3.2.1",
    "@types/node": "^22.15.3"
  }
}
```

- [ ] **Step 4: Create tsconfig.json**

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "module": "ESNext",
    "moduleResolution": "Bundler",
    "strict": true,
    "skipLibCheck": true,
    "outDir": "dist",
    "rootDir": "src",
    "types": ["node"]
  },
  "include": ["src"]
}
```

- [ ] **Step 5: Create minimal src/index.ts**

```ts
export { resolveDefaultCommand } from './config'
```

- [ ] **Step 6: Create src/config.ts to satisfy the test**

```ts
export type CommandName = 'full' | 'build' | 'deploy' | 'status' | 'restart' | 'verify'

export function resolveDefaultCommand(input: string | undefined): CommandName {
  if (!input) return 'full'
  const allowed: CommandName[] = ['full', 'build', 'deploy', 'status', 'restart', 'verify']
  if (!allowed.includes(input as CommandName)) {
    throw new Error(`Unknown command: ${input}`)
  }
  return input as CommandName
}
```

- [ ] **Step 7: Run test to verify it passes**

Run:
```bash
cd tools/deploy-frontend && npm run test -- --run tests/config.test.ts
```
Expected: PASS

- [ ] **Step 8: Create minimal CLI entry**

```ts
#!/usr/bin/env node
// tools/deploy-frontend/src/cli.ts
import { resolveDefaultCommand } from './index'

const [, , rawCommand] = process.argv
const command = resolveDefaultCommand(rawCommand)
console.log(`[cli] command=${command}`)
```

- [ ] **Step 9: Verify CLI executes**

Run:
```bash
cd tools/deploy-frontend && npx tsx src/cli.ts
```
Expected:
```text
[cli] command=full
```

- [ ] **Step 10: Commit**

```bash
git add tools/deploy-frontend/package.json tools/deploy-frontend/tsconfig.json tools/deploy-frontend/src tools/deploy-frontend/tests
git commit -m "feat(deploy-frontend): add initial cli scaffold"
```

---

### Task 2: Implement logger and config expansion

**Files:**
- Create: `tools/deploy-frontend/tests/config.test.ts`
- Create: `tools/deploy-frontend/src/logger.ts`
- Modify: `tools/deploy-frontend/src/config.ts`

- [ ] **Step 1: Write the failing config test**

Append to `tools/deploy-frontend/tests/config.test.ts`:

```ts
import { buildConfigFromArgs } from '../src/config'

describe('buildConfigFromArgs', () => {
  it('returns default config for no args', () => {
    const cfg = buildConfigFromArgs([])
    expect(cfg.command).toBe('full')
    expect(cfg.server).toBe('https://chat.stxload.icu')
    expect(cfg.distDir.endsWith('frontend/dist')).toBe(true)
    expect(cfg.skipBuild).toBe(false)
    expect(cfg.json).toBe(false)
  })

  it('supports --skip-build', () => {
    const cfg = buildConfigFromArgs(['full', '--skip-build'])
    expect(cfg.skipBuild).toBe(true)
  })
})
```

- [ ] **Step 2: Run test to verify it fails**

Run:
```bash
cd tools/deploy-frontend && npm run test -- --run tests/config.test.ts
```
Expected: FAIL with missing `buildConfigFromArgs`

- [ ] **Step 3: Add logger module**

```ts
// tools/deploy-frontend/src/logger.ts
export type LogLine = {
  area: string
  message: string
}

export function log(area: string, message: string): void {
  console.log(`[${area}] ${message}`)
}

export function error(area: string, message: string): void {
  console.error(`[error] ${message}`)
}
```

- [ ] **Step 4: Expand src/config.ts**

```ts
import path from 'node:path'

export type CommandName = 'full' | 'build' | 'deploy' | 'status' | 'restart' | 'verify'

export type AppConfig = {
  command: CommandName
  server: string
  keyPath: string
  distDir: string
  token?: string
  skipBuild: boolean
  json: boolean
  verifyUrl: string
  expectStatus: number
  container: string
  remoteDist: string
  remoteTarget: string
}

export function resolveDefaultCommand(input: string | undefined): CommandName {
  if (!input) return 'full'
  const allowed: CommandName[] = ['full', 'build', 'deploy', 'status', 'restart', 'verify']
  if (!allowed.includes(input as CommandName)) {
    throw new Error(`Unknown command: ${input}`)
  }
  return input as CommandName
}

export function buildConfigFromArgs(argv: string[]): AppConfig {
  const rawCommand = argv[0]
  const command = resolveDefaultCommand(rawCommand)
  const args = argv.slice(1)

  const getArg = (name: string): string | undefined => {
    const idx = args.indexOf(name)
    if (idx === -1) return undefined
    return args[idx + 1]
  }

  const hasFlag = (name: string) => args.includes(name)

  const server = getArg('--server') || 'https://chat.stxload.icu'
  const keyPath = getArg('--key') || path.join(process.env.USERPROFILE || process.env.HOME || '.', '.ssh', 'id_ed25519')
  const distDir = path.resolve(getArg('--dist') || './frontend/dist')
  const token = getArg('--token')
  const skipBuild = hasFlag('--skip-build')
  const json = hasFlag('--json')
  const verifyUrl = getArg('--verify-url') || 'https://chat.stxload.icu/'
  const expectStatus = Number(getArg('--expect-status') || '200') || 200
  const container = getArg('--container') || 'ai-group-chat'
  const remoteDist = getArg('--remote-dist') || '/dockerData/ai-group-chat/frontend-dist'
  const remoteTarget = getArg('--remote-target') || '/app/frontend/dist'

  return { command, server, keyPath, distDir, token, skipBuild, json, verifyUrl, expectStatus, container, remoteDist, remoteTarget }
}
```

- [ ] **Step 5: Run test to verify it passes**

Run:
```bash
cd tools/deploy-frontend && npm run test -- --run tests/config.test.ts
```
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add tools/deploy-frontend/src/config.ts tools/deploy-frontend/src/logger.ts tools/deploy-frontend/tests/config.test.ts
git commit -m "feat(deploy-frontend): add config parsing and logger"
```

---

### Task 3: Implement build runner

**Files:**
- Create: `tools/deploy-frontend/tests/buildRunner.test.ts`
- Create: `tools/deploy-frontend/src/buildRunner.ts`

- [ ] **Step 1: Write the failing build test**

```ts
// tools/deploy-frontend/tests/buildRunner.test.ts
import { describe, it, expect } from 'vitest'
import { shouldRunBuild } from '../src/buildRunner'

describe('shouldRunBuild', () => {
  it('returns true when skipBuild is false', () => {
    expect(shouldRunBuild(false)).toBe(true)
  })

  it('returns false when skipBuild is true', () => {
    expect(shouldRunBuild(true)).toBe(false)
  })
})
```

- [ ] **Step 2: Run test to verify it fails**

Run:
```bash
cd tools/deploy-frontend && npm run test -- --run tests/buildRunner.test.ts
```
Expected: FAIL with missing `buildRunner`

- [ ] **Step 3: Implement buildRunner.ts**

```ts
export function shouldRunBuild(skipBuild: boolean): boolean {
  return !skipBuild
}
```

- [ ] **Step 4: Run test to verify it passes**

Run:
```bash
cd tools/deploy-frontend && npm run test -- --run tests/buildRunner.test.ts
```
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add tools/deploy-frontend/src/buildRunner.ts tools/deploy-frontend/tests/buildRunner.test.ts
git commit -m "feat(deploy-frontend): add build runner logic"
```

---

### Task 4: Implement dist validation + tarball packaging

**Files:**
- Create: `tools/deploy-frontend/tests/tarball.test.ts`
- Create: `tools/deploy-frontend/src/tarball.ts`

- [ ] **Step 1: Write the failing tarball test**

```ts
// tools/deploy-frontend/tests/tarball.test.ts
import { describe, it, expect } from 'vitest'
import { ensureDistOrThrow } from '../src/tarball'

describe('ensureDistOrThrow', () => {
  it('throws when directory missing', () => {
    expect(() => ensureDistOrThrow('/no/such/path')).toThrowError('dist/index.html not found')
  })
})
```

- [ ] **Step 2: Run test to verify it fails**

Run:
```bash
cd tools/deploy-frontend && npm run test -- --run tests/tarball.test.ts
```
Expected: FAIL with missing `tarball`

- [ ] **Step 3: Implement tarball.ts**

```ts
import fs from 'node:fs'
import path from 'node:path'

export function ensureDistOrThrow(distDir: string): void {
  const indexFile = path.join(distDir, 'index.html')
  if (!fs.existsSync(indexFile)) {
    throw new Error('dist/index.html not found')
  }
}
```

- [ ] **Step 4: Run test to verify it passes**

Run:
```bash
cd tools/deploy-frontend && npm run test -- --run tests/tarball.test.ts
```
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add tools/deploy-frontend/src/tarball.ts tools/deploy-frontend/tests/tarball.test.ts
git commit -m "feat(deploy-frontend): add dist validation helper"
```

---

### Task 5: Implement status client contract

**Files:**
- Create: `tools/deploy-frontend/tests/statusClient.test.ts`
- Create: `tools/deploy-frontend/src/statusClient.ts`

- [ ] **Step 1: Write the failing test**

```ts
// tools/deploy-frontend/tests/statusClient.test.ts
import { describe, it, expect } from 'vitest'
import { summarizeStatus } from '../src/statusClient'

describe('summarizeStatus', () => {
  it('marks status invalid when index.html missing', () => {
    const summary = summarizeStatus({
      file_count: 0,
      total_size_mb: 0,
      last_modified: null,
      files: []
    })

    expect(summary.hasIndex).toBe(false)
    expect(summary.valid).toBe(false)
  })

  it('marks status valid when index.html present', () => {
    const summary = summarizeStatus({
      file_count: 2,
      total_size_mb: 1.23,
      last_modified: '2026-05-31T00:00:00Z',
      files: ['index.html', 'assets/app.js']
    })

    expect(summary.hasIndex).toBe(true)
    expect(summary.valid).toBe(true)
  })
})
```

- [ ] **Step 2: Run test to verify it fails**

Run:
```bash
cd tools/deploy-frontend && npm run test -- --run tests/statusClient.test.ts
```
Expected: FAIL with missing `statusClient`

- [ ] **Step 3: Implement statusClient.ts**

```ts
export type FrontendStatusResponse = {
  file_count: number
  total_size_mb: number
  last_modified?: string | null
  files?: string[]
}

export type StatusSummary = FrontendStatusResponse & {
  hasIndex: boolean
  valid: boolean
}

export function summarizeStatus(status: FrontendStatusResponse): StatusSummary {
  const hasIndex = Boolean(status.files?.includes('index.html'))
  return {
    ...status,
    files: status.files || [],
    hasIndex,
    valid: hasIndex && status.file_count >= 1
  }
}
```

- [ ] **Step 4: Run test to verify it passes**

Run:
```bash
cd tools/deploy-frontend && npm run test -- --run tests/statusClient.test.ts
```
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add tools/deploy-frontend/src/statusClient.ts tools/deploy-frontend/tests/statusClient.test.ts
git commit -m "feat(deploy-frontend): add frontend status summary logic"
```

---

### Task 6: Implement full pipeline orchestration

**Files:**
- Create: `tools/deploy-frontend/tests/fullCommand.test.ts`
- Create: `tools/deploy-frontend/src/commands/full.ts`

- [ ] **Step 1: Write the failing full command test**

```ts
// tools/deploy-frontend/tests/fullCommand.test.ts
import { describe, it, expect } from 'vitest'
import { buildFullPlan } from '../src/commands/full'

describe('buildFullPlan', () => {
  it('includes build by default', () => {
    const plan = buildFullPlan({ skipBuild: false, hasToken: false, restart: false, verify: false })
    expect(plan.steps).toContain('build')
    expect(plan.steps).toContain('deploy')
    expect(plan.steps).toContain('status')
  })

  it('skips build when requested', () => {
    const plan = buildFullPlan({ skipBuild: true, hasToken: false, restart: false, verify: false })
    expect(plan.steps).not.toContain('build')
  })
})
```

- [ ] **Step 2: Run test to verify it fails**

Run:
```bash
cd tools/deploy-frontend && npm run test -- --run tests/fullCommand.test.ts
```
Expected: FAIL with missing `commands/full`

- [ ] **Step 3: Implement full.ts**

```ts
export type FullPlanInput = {
  skipBuild: boolean
  hasToken: boolean
  restart: boolean
  verify: boolean
}

export type FullPlan = {
  steps: string[]
}

export function buildFullPlan(input: FullPlanInput): FullPlan {
  const steps: string[] = []

  if (!input.skipBuild) steps.push('build')
  steps.push('auth')
  steps.push('deploy')
  steps.push('status')

  if (input.restart) steps.push('restart')
  if (input.verify) steps.push('verify')

  return { steps }
}
```

- [ ] **Step 4: Run test to verify it passes**

Run:
```bash
cd tools/deploy-frontend && npm run test -- --run tests/fullCommand.test.ts
```
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add tools/deploy-frontend/src/commands/full.ts tools/deploy-frontend/tests/fullCommand.test.ts
git commit -m "feat(deploy-frontend): add full command plan orchestration"
```

---

### Task 7: Wire CLI entry to config + dry-run full output

**Files:**
- Modify: `tools/deploy-frontend/src/cli.ts`
- Modify: `tools/deploy-frontend/src/index.ts`

- [ ] **Step 1: Write the failing CLI contract test**

Append to an appropriate existing test or create:

```ts
// tools/deploy-frontend/tests/cli.test.ts
import { describe, it, expect } from 'vitest'
import { buildCliArgs } from '../src/cli'

describe('buildCliArgs', () => {
  it('returns default args when empty', () => {
    const args = buildCliArgs([])
    expect(args.command).toBe('full')
  })
})
```

- [ ] **Step 2: Run test to verify it fails**

Run:
```bash
cd tools/deploy-frontend && npm run test -- --run tests/cli.test.ts
```
Expected: FAIL with missing exported `buildCliArgs`

- [ ] **Step 3: Implement cli.ts helper and import config**

```ts
#!/usr/bin/env node
import { buildConfigFromArgs } from './config'
import { log } from './logger'

export function buildCliArgs(argv: string[]) {
  return buildConfigFromArgs(argv)
}

const config = buildCliArgs(process.argv.slice(2))
log('cli', `command=${config.command}`)
```

- [ ] **Step 4: Run test to verify it passes**

Run:
```bash
cd tools/deploy-frontend && npm run test -- --run tests/cli.test.ts
```
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add tools/deploy-frontend/src/cli.ts tools/deploy-frontend/tests/cli.test.ts
git commit -m "feat(deploy-frontend): wire cli parsing to config"
```

---

### Task 8: Add docs + developer commands for new CLI

**Files:**
- Modify: `docs/dev-commands.json`

- [ ] **Step 1: Add new frontend CLI commands**

Append/edit inside `docs/dev-commands.json`:

```json
"frontendCli": {
  "dev": "cd tools/deploy-frontend && npm install && npm run dev",
  "test": "cd tools/deploy-frontend && npm run test",
  "typecheck": "cd tools/deploy-frontend && npm run typecheck",
  "defaultRun": "cd tools/deploy-frontend && npm run dev -- full"
}
```

- [ ] **Step 2: Verify JSON is valid**

Run:
```bash
node -e "const fs=require('fs'); JSON.parse(fs.readFileSync('docs/dev-commands.json','utf8')); console.log('ok')"
```
Expected:
```text
ok
```

- [ ] **Step 3: Commit**

```bash
git add docs/dev-commands.json
git commit -m "docs: add deploy-frontend cli developer commands"
```

---

## Phase Summary

### Phase 1: CLI core
- Task 1 – Task 7

### Phase 2: real API wiring
- HTTP/auth/deploy/status clients

### Phase 3: productization
- SEA packaging
- restart/verify optional commands

---

## Verification Checklist

### Local verification
- `cd tools/deploy-frontend && npm run test`
- `npm run typecheck`
- `npm run dev -- full --skip-build`

### Backend contract verification
- `GET /api/debug/frontend/status`
- `PUT /api/debug/frontend/upload`

### Windows runtime verification
- default execution resolves to `full`
- missing dist prints `[error] dist/index.html not found`
- `--json` outputs machine-readable JSON

---

## Risks / Notes

- SEA packaging should be done after functional tests pass
- restart/verify should remain optional and explicitly gated
- CLI must not assume Python or backend source tree presence at runtime
