"""Shared route handler logic for Quill management API.

Used by both web_routes.py (AstrBot mode) and quill_desktop.py (standalone).
Contains zero HTTP/framework dependencies — pure async handler functions
that receive already-parsed data and return plain dicts.

Each handler returns {"status": "ok", "data": ...} or {"status": "error", "message": "..."}.
"""

import json
import os
import tempfile
import uuid
from typing import Any, Optional

try:
    from .worldbook import _validate_name  # AstrBot mode (package import)
except ImportError:
    from worldbook import _validate_name  # Desktop mode (standalone)


# ── Response helpers ─────────────────────────────────────────────

def ok(data: Any = None, **kw) -> dict:
    result: dict = {"status": "ok"}
    if data is not None:
        result["data"] = data
    if kw:
        result.update(kw)
    return result


def err(msg: str) -> dict:
    return {"status": "error", "message": msg}


# ── KB handlers ──────────────────────────────────────────────────

async def handle_kb_list(kb_manager, category=None, search=None, page=1, per_page=20):
    if not kb_manager:
        return err("Knowledge base not available")
    entries = await kb_manager.get_all_entries(enabled_only=False)
    if category:
        entries = [e for e in entries if e.get("category") == category]
    if search:
        s = search.lower()
        entries = [
            e for e in entries
            if s in (e.get("name") or "").lower()
            or s in (e.get("content") or "").lower()
            or s in (e.get("entry_id") or "").lower()
            or any(s in str(k).lower() for k in (e.get("keywords") or []))
        ]
    total = len(entries)
    items = entries[(page - 1) * per_page: (page - 1) * per_page + per_page]
    return ok({"items": items, "total": total, "page": page, "per_page": per_page})


async def handle_kb_get(kb_manager, entry_id=None):
    if not kb_manager:
        return err("Knowledge base not available")
    if not entry_id:
        return err("entry_id is required")
    entry = await kb_manager.get_entry(entry_id)
    if not entry:
        return err("Entry not found")
    return ok(entry)


async def handle_kb_create(kb_manager, data: dict):
    if not kb_manager:
        return err("Knowledge base not available")
    for field in ("category", "entry_id", "keywords", "content"):
        if field not in data or not data[field]:
            return err(f"Missing required field: {field}")
    success = await kb_manager.add_entry(
        category=data["category"],
        entry_id=data["entry_id"],
        keywords=data["keywords"],
        content=data["content"],
        name=data.get("name"),
        description=data.get("description"),
        aliases=data.get("aliases"),
        secondary_keywords=data.get("secondary_keywords"),
        priority=data.get("priority", 5),
    )
    if not success:
        return err("Failed to create entry (ID may already exist)")
    return ok({"entry_id": data["entry_id"]}, message="Entry created")


async def handle_kb_update(kb_manager, data: dict):
    if not kb_manager:
        return err("Knowledge base not available")
    if not data or "entry_id" not in data:
        return err("entry_id is required")
    allowed = [
        "category", "name", "description", "keywords",
        "secondary_keywords", "aliases", "content", "priority", "enabled",
    ]
    updates = {k: v for k, v in data.items() if k in allowed}
    if not updates:
        return err("No valid fields to update")
    if not await kb_manager.update_entry(data["entry_id"], **updates):
        return err("Failed to update entry")
    return ok({"entry_id": data["entry_id"]}, message="Entry updated")


async def handle_kb_delete(kb_manager, entry_id=None):
    if not kb_manager:
        return err("Knowledge base not available")
    if not entry_id:
        return err("entry_id is required")
    if not await kb_manager.delete_entry(entry_id):
        return err("Failed to delete entry")
    return ok({"entry_id": entry_id}, message="Entry deleted")


async def handle_kb_toggle(kb_manager, entry_id=None, enabled=True):
    if not kb_manager:
        return err("Knowledge base not available")
    if not entry_id:
        return err("entry_id is required")
    if not await kb_manager.enable_entry(entry_id, enabled):
        return err("Failed to toggle entry")
    return ok({"entry_id": entry_id, "enabled": enabled}, message="Entry toggled")


async def handle_kb_export(kb_manager):
    if not kb_manager:
        return err("Knowledge base not available")
    entries = await kb_manager.get_all_entries(enabled_only=False)
    return ok({"entries": entries})


async def handle_kb_import(kb_manager, entries: list):
    if not kb_manager:
        return err("Knowledge base not available")
    imported = 0
    failed = 0
    for entry in entries:
        success = await kb_manager.add_entry(
            category=entry.get("category", "imported"),
            entry_id=entry["entry_id"],
            keywords=entry.get("keywords", []),
            content=entry.get("content", ""),
            name=entry.get("name"),
            description=entry.get("description"),
            aliases=entry.get("aliases"),
            secondary_keywords=entry.get("secondary_keywords"),
            priority=entry.get("priority", 5),
        )
        if success:
            imported += 1
        else:
            failed += 1
    return ok({"imported": imported, "failed": failed},
              message=f"Imported {imported} entries, {failed} failed")


async def handle_kb_test(kb_manager, text=None):
    if not kb_manager:
        return err("Knowledge base not available")
    if not text:
        return err("text is required")
    results = await kb_manager.match(text, top_k=10)
    safe = [
        {"entry_id": r.get("entry_id"), "name": r.get("name"),
         "keywords": r.get("keywords"), "match_score": r.get("match_score")}
        for r in results
    ]
    return ok({"results": safe})


async def handle_kb_categories(kb_manager):
    if not kb_manager:
        return err("Knowledge base not available")
    return ok({"categories": await kb_manager.get_categories()})


# ── WB handlers ──────────────────────────────────────────────────

async def handle_wb_list(wb_manager):
    if not wb_manager:
        return err("Worldbook system not available")
    result = []
    for name in wb_manager.list_worldbooks():
        wb = wb_manager.get_worldbook(name)
        result.append({
            "name": name,
            "description": wb.get("description", "") if wb else "",
            "entry_count": len(wb.get("entries", [])) if wb else 0,
        })
    return ok({"worldbooks": result})


async def handle_wb_get(wb_manager, name=None):
    if not wb_manager:
        return err("Worldbook system not available")
    if not name:
        return err("name is required")
    wb = wb_manager.get_worldbook(name)
    if not wb:
        return err("Worldbook not found")
    return ok(wb)


async def handle_wb_create(wb_manager, name=None, description=""):
    if not wb_manager:
        return err("Worldbook system not available")
    if not name:
        return err("name is required")
    if not wb_manager.create_worldbook(name, description):
        return err("Failed to create worldbook")
    return ok({"name": name}, message="Worldbook created")


async def handle_wb_delete(wb_manager, name=None):
    if not wb_manager:
        return err("Worldbook system not available")
    if not name:
        return err("name is required")
    if not wb_manager.delete_worldbook(name):
        return err("Failed to delete worldbook")
    return ok({"name": name}, message="Worldbook deleted")


async def handle_wb_entry_create(wb_manager, name=None, entry=None):
    if not wb_manager:
        return err("Worldbook system not available")
    if not name:
        return err("name is required")
    wb = wb_manager.get_worldbook(name)
    if not wb:
        return err("Worldbook not found")
    entry_data = entry or {}
    if "id" not in entry_data or not entry_data["id"]:
        entry_data["id"] = str(uuid.uuid4())[:8]
    wb["entries"].append(entry_data)
    save_worldbook(wb_manager, name, wb)
    return ok({"entry": entry_data}, message="Entry created")


async def handle_wb_entry_update(wb_manager, name=None, entry_id=None, entry=None):
    if not wb_manager:
        return err("Worldbook system not available")
    if not name or not entry_id:
        return err("name and entry_id are required")
    wb = wb_manager.get_worldbook(name)
    if not wb:
        return err("Worldbook not found")
    found = False
    for i, entry_item in enumerate(wb["entries"]):
        if entry_item.get("id") == entry_id:
            if entry:
                wb["entries"][i].update(entry)
            found = True
            break
    if not found:
        return err("Entry not found")
    save_worldbook(wb_manager, name, wb)
    return ok({"entry_id": entry_id}, message="Entry updated")


async def handle_wb_entry_delete(wb_manager, name=None, entry_id=None):
    if not wb_manager:
        return err("Worldbook system not available")
    if not name or not entry_id:
        return err("name and entry_id are required")
    wb = wb_manager.get_worldbook(name)
    if not wb:
        return err("Worldbook not found")
    before = len(wb["entries"])
    wb["entries"] = [e for e in wb["entries"] if e.get("id") != entry_id]
    if len(wb["entries"]) == before:
        return err("Entry not found")
    save_worldbook(wb_manager, name, wb)
    return ok({"entry_id": entry_id}, message="Entry deleted")


async def handle_wb_export_st(wb_manager, name=None):
    if not wb_manager:
        return err("Worldbook system not available")
    if not name:
        return err("name parameter is required")
    wb = wb_manager.get_worldbook(name)
    if not wb:
        return err("Worldbook not found")
    st_entries = {}
    for idx, entry in enumerate(wb.get("entries", [])):
        keys = entry.get("keys", [])
        key_str = ",".join(keys) if isinstance(keys, list) else str(keys)
        st_entries[str(idx)] = {
            "uid": idx, "key": key_str, "keysecondary": "",
            "comment": entry.get("title", entry.get("id", "")),
            "content": entry.get("content", ""),
            "constant": entry.get("is_constant", False),
            "selective": False, "selectiveLogic": 0, "addMemo": True,
            "order": entry.get("inject_position", 2),
            "position": entry.get("inject_position", 2),
            "disable": not entry.get("enabled", True),
            "excludeRecursion": False, "preventRecursion": False,
            "delayUntilRecursion": False, "probability": 100,
            "useProbability": True, "depth": 4, "group": "",
            "groupOverride": False, "groupWeight": 100,
            "scanDepth": None, "caseSensitive": None,
            "matchWholeWords": None, "automationId": "",
            "role": None, "vectorized": False, "displayIndex": idx,
        }
    return ok({"entries": st_entries, "name": name})


async def handle_wb_import_st(wb_manager, name=None, upload_data=None):
    """Import ST lorebook from raw bytes data."""
    if not wb_manager:
        return err("Worldbook system not available")
    if not upload_data:
        return err("No file data provided")
    if not name:
        return err("Worldbook name required")
    tmp_fd, tmp_path = tempfile.mkstemp(suffix=".json")
    try:
        with os.fdopen(tmp_fd, "wb") as tmp_f:
            tmp_f.write(upload_data)
        if not wb_manager.import_from_st(tmp_path, name):
            return err("Failed to import ST file")
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
    return ok({"name": name}, message="ST worldbook imported")


async def handle_wb_bindings(wb_manager):
    if not wb_manager:
        return err("Worldbook system not available")
    return ok({"bindings": wb_manager.bindings})


async def handle_wb_bind(wb_manager, bind_type="user", target_id=None, worldbook_name=None):
    if not wb_manager:
        return err("Worldbook system not available")
    if not target_id or not worldbook_name:
        return err("target_id and worldbook_name are required")
    ok_result = False
    if bind_type == "user":
        ok_result = wb_manager.bind_user(target_id, worldbook_name)
    elif bind_type == "persona":
        ok_result = wb_manager.bind_persona(target_id, worldbook_name)
    if not ok_result:
        return err("Failed to bind")
    return ok({"type": bind_type, "target_id": target_id, "worldbook_name": worldbook_name},
              message="Bound")


async def handle_wb_unbind(wb_manager, bind_type="user", target_id=None, worldbook_name=None):
    if not wb_manager:
        return err("Worldbook system not available")
    if not target_id:
        return err("target_id is required")
    ok_result = False
    if bind_type == "user":
        ok_result = wb_manager.unbind_user(target_id, worldbook_name)
    elif bind_type == "persona":
        ok_result = wb_manager.unbind_persona(target_id, worldbook_name)
    if not ok_result:
        return err("Failed to unbind")
    return ok(message="Unbound")


# ── Info handler ─────────────────────────────────────────────────

async def handle_info(kb_manager, wb_manager, persona_count=0):
    kb_count = 0
    categories = {}
    if kb_manager:
        entries = await kb_manager.get_all_entries(enabled_only=False)
        kb_count = len(entries)
        for e in entries:
            c = e.get("category", "未分类")
            categories[c] = categories.get(c, 0) + 1
    wb_count = len(wb_manager.list_worldbooks()) if wb_manager else 0
    return ok({
        "kb_count": kb_count,
        "wb_count": wb_count,
        "persona_count": persona_count,
        "categories": categories,
        "version": "Quill v4.1",
    })


# ── Shared helpers ───────────────────────────────────────────────

def save_worldbook(wb_manager, name: str, wb: dict):
    """写入世界书到磁盘并重新加载。"""
    if not _validate_name(name):
        raise ValueError(f"invalid worldbook name: {name!r}")
    path = os.path.join(wb_manager.worldbooks_dir, name + ".json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(wb, f, ensure_ascii=False, indent=2)
    wb_manager.reload_worldbook(name)
