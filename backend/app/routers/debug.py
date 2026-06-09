"""Debug API endpoints for admin troubleshooting.
Provides REST for plaintext data access + WebSocket interactive terminal.
All endpoints require elevated admin JWT.
"""
import json
import ast
import io
import sys
import os
import time
import asyncio
import logging
import shutil
import tarfile
import tempfile
import traceback
from pathlib import Path
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, Request, UploadFile, File, Query
from app.deps import require_admin_elevated
from app.database import get_db
from app.models import FrontendStatusResponse
import aiosqlite

logger = logging.getLogger("uvicorn.error")
router = APIRouter()

# --- REST: Plaintext data access ---

@router.get("/data/characters")
async def debug_characters(admin: dict = Depends(require_admin_elevated), db: aiosqlite.Connection = Depends(get_db)):
    """List all characters with plaintext card_text (cross-user debug access)."""
    logger.warning("Admin %s accessing debug /data/characters (all users)", admin.get("id"))
    rows = await db.execute_fetchall(
        "SELECT id, user_id, name, card_text, model, temperature, avatar_url, created_at FROM characters"
    )
    return [dict(r) for r in rows]

@router.get("/data/worldbooks")
async def debug_worldbooks(admin: dict = Depends(require_admin_elevated), db: aiosqlite.Connection = Depends(get_db)):
    """List all world books with plaintext entries_json (cross-user debug access)."""
    logger.warning("Admin %s accessing debug /data/worldbooks (all users)", admin.get("id"))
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

_DANGER_NAMES = {"os", "subprocess", "sys", "shutil", "socket", "importlib", "ctypes", "builtins", "pickle", "tempfile", "_io", "io", "code", "codeop", "compilecommand"}
_DANGER_FUNCS = {"system", "popen", "exec", "eval", "compile", "__import__", "open", "unlink", "rmdir", "mro", "__subclasses__", "__init_subclass__"}

# Strictly limited builtins for exec context — introspection-capable builtins removed
_SAFE_BUILTINS = {
    "print": print, "len": len, "range": range, "int": int, "str": str,
    "float": float, "bool": bool, "list": list, "dict": dict, "set": set,
    "tuple": tuple, "enumerate": enumerate, "zip": zip, "map": map,
    "filter": filter, "sorted": sorted, "reversed": reversed, "sum": sum,
    "min": min, "max": max, "abs": abs, "round": round, "pow": pow,
    "isinstance": isinstance, "hasattr": hasattr,
    "repr": repr,
    "bytes": bytes, "bytearray": bytearray, "chr": chr, "ord": ord, "hex": hex,
    "True": True, "False": False, "None": None, "Exception": Exception,
    "json": json, "time": time, "base64": __import__("base64"),
    "__name__": "__main__",
    # Removed: type, getattr, dir, vars, callable — introspection attack vectors
}

def _check_code_safety(code: str) -> str | None:
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return f"Syntax error: {e}"
    for node in ast.walk(tree):
        # Block imports of dangerous modules
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in _DANGER_NAMES:
                    return f"Blocked: import of '{alias.name.split('.')[0]}' module"
        elif isinstance(node, ast.ImportFrom):
            if node.module and node.module.split(".")[0] in _DANGER_NAMES:
                return f"Blocked: import from '{node.module.split('.')[0]}' module"
        # Block calls to dangerous functions
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in _DANGER_FUNCS:
                return f"Blocked: call to '{node.func.id}'"
            elif isinstance(node.func, ast.Attribute) and node.func.attr in _DANGER_FUNCS:
                return f"Blocked: call to '.{node.func.attr}'"
            # Block chained attribute calls like x.mro().__subclasses__()
            elif isinstance(node.func, ast.Attribute):
                inner = node.func.value
                if isinstance(inner, ast.Call) and isinstance(inner.func, ast.Attribute):
                    if inner.func.attr in ("mro", "__subclasses__", "__init_subclass__", "__globals__"):
                        return f"Blocked: chained call to '.{inner.func.attr}()'"
        # Block subscript access to __builtins__ (bypass vector: __builtins__["__import__"])
        elif isinstance(node, ast.Subscript):
            if isinstance(node.value, ast.Name) and node.value.id == "__builtins__":
                return "Blocked: access to __builtins__ via subscript"
    return None

def _execute_python(code: str, local_vars: dict) -> tuple[str, bool]:
    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()
    try:
        # Compile as "single" mode — handles both expressions and statements
        compiled = compile(code, "<debug>", "single")
        with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
            exec(compiled, {"__builtins__": _SAFE_BUILTINS}, local_vars)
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
            try:
                user_id = int(arg)
            except ValueError:
                await websocket.send_json({"type": "error", "text": f"Invalid user_id: '{arg}' (must be a number)"})
                return
            rows = await db.execute_fetchall("SELECT id, user_id, name, created_at FROM rooms WHERE user_id = ?", (user_id,))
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


# --- Frontend hot-deploy ---

def _get_frontend_dist() -> Path:
    override = os.environ.get("FRONTEND_DIST")
    if override:
        return Path(override)
    return Path(__file__).parent.parent / "frontend" / "dist"


def _validate_dist_path(dist_dir: Path, subpath: str) -> Path:
    resolved = (dist_dir / subpath).resolve()
    if not str(resolved).startswith(str(dist_dir.resolve())):
        raise HTTPException(400, "Path traversal denied")
    if ".." in subpath.replace("\\", "/").split("/"):
        raise HTTPException(400, "Path traversal denied")
    return resolved


@router.get("/frontend/status")
async def frontend_status(admin: dict = Depends(require_admin_elevated)):
    dist_dir = _get_frontend_dist()
    if not dist_dir.exists():
        return FrontendStatusResponse(file_count=0, total_size_mb=0, files=[])

    files = []
    total_size = 0
    newest_mtime = 0
    for f in sorted(dist_dir.rglob("*")):
        if f.is_file():
            rel = str(f.relative_to(dist_dir)).replace("\\", "/")
            files.append(rel)
            st = f.stat()
            total_size += st.st_size
            if st.st_mtime > newest_mtime:
                newest_mtime = st.st_mtime

    last_modified = datetime.fromtimestamp(newest_mtime, tz=timezone.utc).isoformat() if files else None
    logger.warning("Admin %s checking frontend status: %d files, %.2f MB", admin.get("id"), len(files), total_size / 1e6)

    return FrontendStatusResponse(
        file_count=len(files), total_size_mb=round(total_size / 1e6, 2),
        last_modified=last_modified, files=files,
    )


@router.put("/frontend/file")
async def frontend_put_file(
    request: Request,
    path: str = Query(..., description="Relative path within frontend/dist"),
    admin: dict = Depends(require_admin_elevated),
):
    dist_dir = _get_frontend_dist()
    target = _validate_dist_path(dist_dir, path)
    target.parent.mkdir(parents=True, exist_ok=True)

    body = await request.body()
    if len(body) > 10 * 1024 * 1024:
        raise HTTPException(400, "File too large (max 10 MB)")

    target.write_bytes(body)
    logger.warning("Admin %s uploaded frontend file %s (%d bytes)", admin.get("id"), path, len(body))
    return {"ok": True, "path": path, "size": len(body)}


@router.put("/frontend/upload")
async def frontend_upload(
    file: UploadFile = File(...),
    admin: dict = Depends(require_admin_elevated),
):
    if not file.filename or not file.filename.endswith((".tar.gz", ".tgz")):
        raise HTTPException(400, "Expected .tar.gz or .tgz file")

    dist_dir = _get_frontend_dist()
    bak_dir = dist_dir.parent / "dist.bak"

    content = await file.read()
    if len(content) > 50 * 1024 * 1024:
        raise HTTPException(400, "Archive too large (max 50 MB)")

    with tempfile.NamedTemporaryFile(suffix=".tar.gz", delete=False) as tmp:
        tmp.write(content)
        tmp_path = tmp.name

    try:
        with tarfile.open(tmp_path, "r:gz") as tar:
            file_count = 0
            for member in tar.getmembers():
                if member.name.startswith("/") or ".." in member.name:
                    raise HTTPException(400, f"Unsafe path in archive: {member.name}")
                file_count += 1
                if file_count > 200:
                    raise HTTPException(400, "Too many files in archive (max 200)")

            if dist_dir.exists():
                if bak_dir.exists():
                    shutil.rmtree(bak_dir)
                shutil.move(str(dist_dir), str(bak_dir))

            dist_dir.mkdir(parents=True, exist_ok=True)
            tar.extractall(str(dist_dir))

        if not (dist_dir / "index.html").exists():
            if bak_dir.exists():
                if dist_dir.exists():
                    shutil.rmtree(str(dist_dir))
                shutil.move(str(bak_dir), str(dist_dir))
            raise HTTPException(400, "Archive must contain index.html at root")

        logger.warning("Admin %s deployed frontend: %d files (%.1f MB)", admin.get("id"), file_count, len(content) / 1e6)
        return {"ok": True, "file_count": file_count, "size_mb": round(len(content) / 1e6, 2)}
    finally:
        try:
            os.unlink(tmp_path)
        except Exception:
            pass
