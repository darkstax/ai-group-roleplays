"""Debug API endpoints for admin troubleshooting.
Provides REST for plaintext data access + WebSocket interactive terminal.
All endpoints require elevated admin JWT.
"""
import json
import ast
import io
import sys
import time
import asyncio
import logging
import traceback
from contextlib import redirect_stdout, redirect_stderr
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from app.deps import require_admin_elevated
from app.database import get_db
import aiosqlite

logger = logging.getLogger("uvicorn.error")
router = APIRouter()

# --- REST: Plaintext data access ---

@router.get("/data/characters")
async def debug_characters(admin: dict = Depends(require_admin_elevated), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall(
        "SELECT id, user_id, name, card_text, model, temperature, avatar_url, created_at FROM characters"
    )
    return [dict(r) for r in rows]

@router.get("/data/worldbooks")
async def debug_worldbooks(admin: dict = Depends(require_admin_elevated), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall("SELECT id, user_id, name, description, entries_json FROM world_books")
    return [dict(r) for r in rows]

@router.get("/data/rooms")
async def debug_rooms(admin: dict = Depends(require_admin_elevated), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall(
        "SELECT id, user_id, name, encrypted_config, config_iv, created_at, updated_at FROM rooms"
    )
    return [dict(r) for r in rows]

@router.get("/data/rooms/{room_id}/messages")
async def debug_messages(room_id: int, admin: dict = Depends(require_admin_elevated), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall(
        "SELECT id, room_id, role, speaker, content, iv, created_at FROM messages WHERE room_id = ? ORDER BY id", (room_id,)
    )
    return [dict(r) for r in rows]

@router.get("/data/users")
async def debug_users(admin: dict = Depends(require_admin_elevated), db: aiosqlite.Connection = Depends(get_db)):
    rows = await db.execute_fetchall(
        "SELECT id, username, role, totp_enabled, passkey_enabled, passkey_only_enabled, created_at FROM users"
    )
    return [dict(r) for r in rows]

@router.get("/data/state")
async def debug_state(admin: dict = Depends(require_admin_elevated), db: aiosqlite.Connection = Depends(get_db)):
    user_count = (await db.execute_fetchall("SELECT COUNT(*) FROM users"))[0][0]
    room_count = (await db.execute_fetchall("SELECT COUNT(*) FROM rooms"))[0][0]
    msg_count = (await db.execute_fetchall("SELECT COUNT(*) FROM messages"))[0][0]
    char_count = (await db.execute_fetchall("SELECT COUNT(*) FROM characters"))[0][0]
    return {"users": user_count, "rooms": room_count, "messages": msg_count, "characters": char_count}


# --- WebSocket: Interactive terminal ---

_DANGER_NAMES = {"os", "subprocess", "sys", "shutil", "socket", "importlib"}
_DANGER_FUNCS = {"system", "popen", "exec", "eval", "compile", "__import__", "open"}

def _check_code_safety(code: str) -> str | None:
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return f"Syntax error: {e}"
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in _DANGER_NAMES:
                    return f"Blocked: import of '{alias.name.split('.')[0]}' module"
        elif isinstance(node, ast.ImportFrom):
            if node.module and node.module.split(".")[0] in _DANGER_NAMES:
                return f"Blocked: import from '{node.module.split('.')[0]}' module"
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in _DANGER_FUNCS:
                return f"Blocked: call to '{node.func.id}'"
            elif isinstance(node.func, ast.Attribute) and node.func.attr in _DANGER_FUNCS:
                return f"Blocked: call to '.{node.func.attr}'"
    return None

def _execute_python(code: str, local_vars: dict) -> tuple[str, bool]:
    try:
        result = eval(code, {"__builtins__": __builtins__}, local_vars)
        return str(result), False
    except SyntaxError:
        pass
    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()
    try:
        with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
            exec(code, {"__builtins__": __builtins__}, local_vars)
        output = stdout_buf.getvalue()
        err = stderr_buf.getvalue()
        if err:
            return output + err, True
        return output or "(ok)", False
    except Exception:
        return traceback.format_exc(), True

@router.websocket("/terminal")
async def debug_terminal(websocket: WebSocket):
    token = websocket.query_params.get("token", "")
    if not token:
        await websocket.close(code=4001, reason="Missing token")
        return
    from app.crypto import decode_jwt
    try:
        payload = decode_jwt(token)
    except Exception:
        await websocket.close(code=4001, reason="Invalid token")
        return
    if payload.get("role") != "admin" or payload.get("auth_level") != "elevated":
        await websocket.close(code=4003, reason="Elevated admin required")
        return

    await websocket.accept()
    await websocket.send_json({"type": "system", "text": "Debug terminal connected. Type /help for commands.\n"})
    local_vars: dict = {}

    from app.database import get_db_connection
    db = await get_db_connection()

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await websocket.send_json({"type": "error", "text": "Invalid JSON"})
                continue
            code = msg.get("code", "").strip()
            if not code:
                continue
            if code.startswith("/"):
                await _handle_command(websocket, db, code, local_vars)
                continue
            danger = _check_code_safety(code)
            if danger:
                await websocket.send_json({"type": "error", "text": danger})
                continue
            try:
                output, is_error = await asyncio.wait_for(
                    asyncio.to_thread(_execute_python, code, local_vars), timeout=30
                )
            except asyncio.TimeoutError:
                await websocket.send_json({"type": "error", "text": "Execution timed out (30s limit)"})
                continue
            await websocket.send_json({"type": "error" if is_error else "output", "text": output})
    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.error("Debug terminal error: %s", e)
    finally:
        await db.close()

async def _handle_command(websocket: WebSocket, db: aiosqlite.Connection, code: str, local_vars: dict):
    parts = code.split(maxsplit=1)
    cmd = parts[0].lower()
    arg = parts[1] if len(parts) > 1 else ""

    if cmd == "/help":
        await websocket.send_json({"type": "system", "text": (
            "Available commands:\n"
            "  /sql <query>       -- Execute raw SQL\n"
            "  /state             -- Show system state\n"
            "  /rooms [user_id]   -- List rooms\n"
            "  /users             -- List users\n"
            "  /help              -- This message\n"
            "\nAny other input is executed as Python code.\n"
        )})
    elif cmd == "/sql":
        if not arg:
            await websocket.send_json({"type": "error", "text": "Usage: /sql <query>"})
            return
        upper = arg.strip().upper()
        if any(upper.startswith(kw) for kw in ("DROP", "DELETE", "UPDATE", "INSERT", "ALTER", "CREATE")):
            await websocket.send_json({"type": "error", "text": "Blocked: destructive SQL not allowed"})
            return
        try:
            rows = await db.execute_fetchall(arg)
            if not rows:
                await websocket.send_json({"type": "output", "text": "(0 rows)"})
            else:
                cols = rows[0].keys() if hasattr(rows[0], "keys") else range(len(rows[0]))
                lines = ["\t".join(str(c) for c in cols), "-" * 60]
                for row in rows:
                    lines.append("\t".join(str(row[c]) for c in cols))
                await websocket.send_json({"type": "output", "text": "\n".join(lines)})
        except Exception as e:
            await websocket.send_json({"type": "error", "text": f"SQL error: {e}"})
    elif cmd == "/state":
        user_count = (await db.execute_fetchall("SELECT COUNT(*) FROM users"))[0][0]
        room_count = (await db.execute_fetchall("SELECT COUNT(*) FROM rooms"))[0][0]
        msg_count = (await db.execute_fetchall("SELECT COUNT(*) FROM messages"))[0][0]
        await websocket.send_json({"type": "output", "text": f"Users: {user_count}\nRooms: {room_count}\nMessages: {msg_count}\n"})
    elif cmd == "/users":
        rows = await db.execute_fetchall("SELECT id, username, role, totp_enabled, passkey_enabled FROM users")
        lines = ["ID\tUsername\tRole\tTOTP\tPasskey", "-" * 50]
        for r in rows:
            lines.append(f"{r['id']}\t{r['username']}\t{r['role']}\t{r['totp_enabled']}\t{r['passkey_enabled']}")
        await websocket.send_json({"type": "output", "text": "\n".join(lines)})
    elif cmd == "/rooms":
        if arg:
            rows = await db.execute_fetchall("SELECT id, user_id, name, created_at FROM rooms WHERE user_id = ?", (int(arg),))
        else:
            rows = await db.execute_fetchall("SELECT id, user_id, name, created_at FROM rooms")
        if not rows:
            await websocket.send_json({"type": "output", "text": "(no rooms)"})
        else:
            lines = ["ID\tUser\tName\tCreated", "-" * 50]
            for r in rows:
                lines.append(f"{r['id']}\t{r['user_id']}\t{r['name']}\t{r['created_at']}")
            await websocket.send_json({"type": "output", "text": "\n".join(lines)})
    else:
        await websocket.send_json({"type": "error", "text": f"Unknown command: {cmd}. Type /help"})
