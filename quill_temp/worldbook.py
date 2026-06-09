# -*- coding: utf-8 -*-
"""Worldbook manager — JSON file storage with persona/user bindings.

Ported from intimate_send v5.1 with three bug fixes:
  #1: get_worldbook() returns copy.deepcopy() (was direct reference)
  #2: _validate_name() rejects path-traversal / invalid characters
  #3: import_from_st() coerces keys to list (was trusting ST format)
"""

import copy
import json
import logging
import os
import re
import tempfile
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

# ── Name validation ──────────────────────────────────────────────────────────

_VALID_NAME_RE = re.compile(r'[a-zA-Z0-9_\-\u4e00-\u9fff]')


def _validate_name(name: str) -> bool:
    """Return True if *name* is a safe worldbook identifier.

    Rejects empty names, path traversal fragments (``..``, ``/``, ``\\``),
    and any character outside [a-zA-Z0-9_\\-\\u4e00-\\u9fff].
    """
    if not name:
        return False
    if '..' in name or '/' in name or '\\' in name:
        return False
    # After removing allowed chars, nothing should remain
    return not _VALID_NAME_RE.sub('', name)


# ── Manager ──────────────────────────────────────────────────────────────────

class WorldbookManager:
    def __init__(self, worldbooks_dir: str):
        self.worldbooks_dir: str = worldbooks_dir
        os.makedirs(worldbooks_dir, exist_ok=True)
        self.worldbooks: Dict[str, dict] = {}
        self.bindings: dict = {
            "user_bindings": {},
            "persona_bindings": {},
            "global_worldbooks": [],
        }
        self._load_all()

    # ── persistence ──────────────────────────────────────────────────────

    def _load_all(self):
        """Load every ``*.json`` (except bindings) from *worldbooks_dir*."""
        self.worldbooks.clear()
        for f in os.listdir(self.worldbooks_dir):
            if not f.endswith('.json') or f == 'bindings.json':
                continue
            path = os.path.join(self.worldbooks_dir, f)
            try:
                with open(path, 'r', encoding='utf-8') as fh:
                    wb = json.load(fh)
                name = wb.get('name', f.replace('.json', ''))
                # 拒绝包含路径穿越/非法字符的名字 —— 否则后续 delete_worldbook
                # 等基于 name 拼路径的操作会 os.remove 到目录外
                if not _validate_name(name):
                    logger.warning("[WorldbookManager] Skipping %s: invalid name %r", f, name)
                    continue
                self.worldbooks[name] = wb
            except Exception as exc:
                logger.warning("[WorldbookManager] Failed to load %s: %s", f, exc)

        bindings_path = os.path.join(self.worldbooks_dir, 'bindings.json')
        if os.path.exists(bindings_path):
            try:
                with open(bindings_path, 'r', encoding='utf-8') as fh:
                    self.bindings = json.load(fh)
            except Exception:
                pass

    def _save_bindings(self):
        path = os.path.join(self.worldbooks_dir, 'bindings.json')
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(self.bindings, f, ensure_ascii=False, indent=2)

    # ── query ────────────────────────────────────────────────────────────

    def list_worldbooks(self) -> List[str]:
        return list(self.worldbooks.keys())

    def get_worldbook(self, name: str) -> Optional[dict]:
        """Return a **deep copy** of the worldbook (bug-fix #1)."""
        wb = self.worldbooks.get(name)
        if wb is None:
            return None
        return copy.deepcopy(wb)

    def reload_worldbook(self, name: str) -> bool:
        """Re-read a single worldbook file from disk. Returns True on success."""
        if not _validate_name(name):
            return False
        for f in os.listdir(self.worldbooks_dir):
            if not f.endswith('.json') or f == 'bindings.json':
                continue
            path = os.path.join(self.worldbooks_dir, f)
            try:
                with open(path, 'r', encoding='utf-8') as fh:
                    wb = json.load(fh)
                wb_name = wb.get('name', f.replace('.json', ''))
                if wb_name == name:
                    self.worldbooks[name] = wb
                    return True
            except Exception:
                pass
        return False

    # ── active / matching entries ────────────────────────────────────────

    def get_active_worldbooks(self, persona_id: Optional[str] = None,
                              user_id: Optional[str] = None) -> List[dict]:
        active_names: set = set(self.bindings.get('global_worldbooks', []))
        if persona_id:
            for n in self.bindings.get('persona_bindings', {}).get(persona_id, []):
                active_names.add(n)
        if user_id:
            for n in self.bindings.get('user_bindings', {}).get(user_id, []):
                active_names.add(n)
        return [copy.deepcopy(self.worldbooks[n]) for n in active_names
                if n in self.worldbooks]

    def get_constant_entries(self, persona_id: Optional[str] = None,
                             user_id: Optional[str] = None) -> List[dict]:
        entries: List[dict] = []
        for wb in self.get_active_worldbooks(persona_id, user_id):
            for entry in wb.get('entries', []):
                if entry.get('enabled', True) and entry.get('is_constant', False):
                    entries.append(entry)
        return entries

    def match_entries(self, user_input: str,
                      persona_id: Optional[str] = None,
                      user_id: Optional[str] = None,
                      top_k: int = 0) -> List[dict]:
        """Return keyword-matched entries (substring, case-insensitive).

        Entries already marked ``is_constant`` are skipped — those come from
        ``get_constant_entries()`` instead.

        Args:
            user_input: text to match keywords against
            persona_id: optional persona filter
            user_id: optional user filter
            top_k: max entries to return (0 = no limit)
        """
        entries: List[dict] = []
        msg_lower = user_input.lower()
        seen_ids: set = set()

        for wb in self.get_active_worldbooks(persona_id, user_id):
            wb_name = wb.get('name', '')
            for entry in wb.get('entries', []):
                if not entry.get('enabled', True):
                    continue
                if entry.get('is_constant', False):
                    continue
                keys = entry.get('keys', [])
                matched_count = 0
                matched_keys: List[str] = []
                for key in keys:
                    # 容错：导入的世界书可能含有非字符串 key（数字、null 等），跳过
                    if not isinstance(key, str):
                        continue
                    if key.lower() in msg_lower:
                        matched_count += 1
                        matched_keys.append(key)
                if matched_count > 0:
                    entry_id = entry.get('id', '')
                    dup_key = f"{wb_name}:{entry_id}"
                    if dup_key not in seen_ids:
                        seen_ids.add(dup_key)
                        result_entry = entry.copy()
                        result_entry['_match_score'] = matched_count
                        result_entry['_matched_keys'] = matched_keys
                        entries.append(result_entry)

        entries.sort(key=lambda x: x.get('_match_score', 0), reverse=True)
        if top_k > 0:
            return entries[:top_k]
        return entries

    # ── bindings ─────────────────────────────────────────────────────────

    def bind_persona(self, persona_id: str, worldbook_name: str) -> bool:
        if worldbook_name not in self.worldbooks:
            return False
        pb = self.bindings.setdefault('persona_bindings', {})
        if persona_id not in pb:
            pb[persona_id] = []
        if worldbook_name not in pb[persona_id]:
            pb[persona_id].append(worldbook_name)
        self._save_bindings()
        return True

    def unbind_persona(self, persona_id: str, worldbook_name: str) -> bool:
        pb = self.bindings.get('persona_bindings', {})
        if persona_id in pb and worldbook_name in pb.get(persona_id, []):
            pb[persona_id].remove(worldbook_name)
            self._save_bindings()
            return True
        return False

    def bind_user(self, user_id: str, worldbook_name: str) -> bool:
        if worldbook_name not in self.worldbooks:
            return False
        ub = self.bindings.setdefault('user_bindings', {})
        if user_id not in ub:
            ub[user_id] = []
        if worldbook_name not in ub[user_id]:
            ub[user_id].append(worldbook_name)
        self._save_bindings()
        return True

    def unbind_user(self, user_id: str,
                    worldbook_name: Optional[str] = None) -> bool:
        ub = self.bindings.get('user_bindings', {})
        if user_id not in ub:
            return False
        if worldbook_name:
            if worldbook_name in ub[user_id]:
                ub[user_id].remove(worldbook_name)
        else:
            ub[user_id] = []
        self._save_bindings()
        return True

    # ── CRUD ─────────────────────────────────────────────────────────────

    def create_worldbook(self, name: str, description: str = "") -> bool:
        """Create a new worldbook JSON file. Returns False if name is invalid."""
        if not _validate_name(name):
            return False
        wb = {
            "name": name,
            "description": description,
            "version": "1.0",
            "entries": [],
        }
        path = os.path.join(self.worldbooks_dir, name + ".json")
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(wb, f, ensure_ascii=False, indent=2)
        self.worldbooks[name] = wb
        return True

    def delete_worldbook(self, name: str) -> bool:
        if not _validate_name(name):
            return False
        if name not in self.worldbooks:
            return False
        path = os.path.join(self.worldbooks_dir, name + ".json")
        if os.path.exists(path):
            os.remove(path)
        del self.worldbooks[name]
        # clean bindings
        for key in ('persona_bindings', 'user_bindings'):
            for k in list(self.bindings.get(key, {}).keys()):
                bindings_list = self.bindings[key].get(k, [])
                if name in bindings_list:
                    bindings_list.remove(name)
        # clean global
        gw = self.bindings.get('global_worldbooks', [])
        if name in gw:
            gw.remove(name)
        self._save_bindings()
        return True

    # ── ST Lorebook import ───────────────────────────────────────────────

    def import_from_st(self, st_json_path: str, worldbook_name: str) -> bool:
        """Import a SillyTavern lorebook JSON file.

        Bug-fix #3: ``keys`` field is coerced to ``list`` regardless of
        whether ST stored it as a comma-separated string or a proper list.
        """
        if not _validate_name(worldbook_name):
            return False
        try:
            with open(st_json_path, 'r', encoding='utf-8') as f:
                st_data = json.load(f)

            st_entries = st_data.get('entries', {})
            if isinstance(st_entries, dict):
                items = st_entries.values()
            elif isinstance(st_entries, list):
                items = st_entries
            else:
                return False

            entries: List[dict] = []
            for e in items:
                if not isinstance(e, dict):
                    continue

                # ST 主关键词：兼容 key / keys / keysecondary
                raw_keys = e.get('key') or e.get('keys', [])
                if isinstance(raw_keys, list):
                    keys = raw_keys
                elif isinstance(raw_keys, str):
                    keys = [k.strip() for k in raw_keys.split(',') if k.strip()]
                else:
                    keys = []

                # ST 次关键词 → 合并进主关键词（Quill 世界书匹配只走 keys）
                raw_secondary = e.get('keysecondary') or []
                if isinstance(raw_secondary, list):
                    secondary = raw_secondary
                elif isinstance(raw_secondary, str):
                    secondary = [k.strip() for k in raw_secondary.split(',') if k.strip()]
                else:
                    secondary = []
                keys.extend(secondary)

                # id：优先 comment，次选 uid，兜底时间戳
                eid_source = e.get('comment', '') or str(e.get('uid', ''))
                entry_id = eid_source[:50] if eid_source else f"st_import_{len(entries)}"

                entry = {
                    "id": entry_id,
                    "title": e.get('comment', ''),
                    "content": e.get('content', ''),
                    "is_constant": e.get('constant', False),
                    "inject_position": 1 if e.get('position', 2) <= 1 else 2,
                    "keys": keys,
                    "enabled": not e.get('disable', False),
                }
                entries.append(entry)

            wb = {
                "name": worldbook_name,
                "description": "Imported from ST Lorebook",
                "version": "1.0",
                "entries": entries,
            }
            path = os.path.join(self.worldbooks_dir, worldbook_name + ".json")
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(wb, f, ensure_ascii=False, indent=2)
            self.worldbooks[worldbook_name] = wb
            return True
        except Exception as exc:
            logger.warning("[WorldbookManager] Import failed: %s", exc)
            return False


# ── Self-test ─────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys

    passed = 0
    failed = 0

    def _assert(condition: bool, label: str):
        global passed, failed
        if condition:
            passed += 1
            print(f"  [PASS] {label}")
        else:
            failed += 1
            print(f"  [FAIL] {label}")

    with tempfile.TemporaryDirectory(prefix="wb_test_") as tmpdir:
        mgr = WorldbookManager(tmpdir)

        # ── 1. create / list / get ───────────────────────────────────────
        print("\n== CRUD ==")
        _assert(mgr.create_worldbook("test_wb", "A test worldbook"),
                "create_worldbook returns True")
        _assert("test_wb" in mgr.list_worldbooks(), "list_worldbooks contains test_wb")

        wb = mgr.get_worldbook("test_wb")
        _assert(wb is not None, "get_worldbook returns non-None")
        assert wb is not None  # for type checker
        _assert(wb["name"] == "test_wb", "worldbook name matches")

        # ── 2. Bug-fix #1: deep copy ────────────────────────────────────
        print("\n== Bug-fix #1: deep copy ==")
        wb_copy = mgr.get_worldbook("test_wb")
        assert wb_copy is not None
        wb_copy["entries"].append({"id": "hacked", "content": "should not leak"})
        wb_again = mgr.get_worldbook("test_wb")
        assert wb_again is not None
        _assert(len(wb_again["entries"]) == 0,
                "mutating get_worldbook result does NOT affect internal state")

        # ── 3. Bug-fix #2: path-traversal / invalid names ───────────────
        print("\n== Bug-fix #2: name validation ==")
        _assert(not mgr.create_worldbook("../evil", "traversal"),
                "reject ../evil")
        _assert(not mgr.create_worldbook("foo/bar", "slash"),
                "reject foo/bar")
        _assert(not mgr.create_worldbook("bad name!", "special chars"),
                "reject name with !")
        _assert(not mgr.create_worldbook("", "empty"),
                "reject empty name")
        _assert(mgr.create_worldbook("中文书", "chinese name ok"),
                "accept CJK name")
        _assert(mgr.create_worldbook("my-book_v2", "valid ascii"),
                "accept alphanumeric + dash + underscore")

        # ── 4. entries + match ───────────────────────────────────────────
        print("\n== entries & matching ==")
        wb_obj = mgr.worldbooks["test_wb"]
        wb_obj["entries"] = [
            {"id": "e1", "title": "magic", "content": "Magic rule",
             "keys": ["magic", "spell"], "enabled": True, "is_constant": False},
            {"id": "e2", "title": "const", "content": "Always here",
             "keys": [], "enabled": True, "is_constant": True},
            {"id": "e3", "title": "sword", "content": "Sword lore",
             "keys": ["sword", "blade"], "enabled": True, "is_constant": False},
            {"id": "e4", "title": "disabled", "content": "Should not match",
             "keys": ["magic"], "enabled": False, "is_constant": False},
        ]
        # Save to disk so reload works
        path = os.path.join(tmpdir, "test_wb.json")
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(wb_obj, f, ensure_ascii=False, indent=2)

        mgr.bind_user("user1", "test_wb")
        matches = mgr.match_entries("I cast a magic spell", user_id="user1")
        _assert(len(matches) == 1, f"match_entries returns 1 (got {len(matches)})")
        _assert(matches[0]["id"] == "e1", "matched entry is e1")
        _assert(matches[0]["_match_score"] == 2, "match score is 2 (magic+spell)")

        constants = mgr.get_constant_entries(user_id="user1")
        _assert(len(constants) == 1, f"constant entries = 1 (got {len(constants)})")
        _assert(constants[0]["id"] == "e2", "constant entry is e2")

        # ── 5. bindings ──────────────────────────────────────────────────
        print("\n== bindings ==")
        _assert(mgr.bind_persona("p1", "test_wb"), "bind persona succeeds")
        active = mgr.get_active_worldbooks(persona_id="p1", user_id="user1")
        _assert(len(active) == 1, "active worldbooks = 1 (dedup)")
        _assert(mgr.unbind_persona("p1", "test_wb"), "unbind persona succeeds")
        _assert(mgr.unbind_user("user1", "test_wb"), "unbind user succeeds")

        # ── 6. reload ────────────────────────────────────────────────────
        print("\n== reload ==")
        _assert(mgr.reload_worldbook("test_wb"), "reload existing returns True")
        _assert(not mgr.reload_worldbook("nonexistent"), "reload missing returns False")
        _assert(not mgr.reload_worldbook("../evil"), "reload traversal returns False")

        # ── 7. delete ────────────────────────────────────────────────────
        print("\n== delete ==")
        mgr.bind_user("user2", "中文书")
        _assert(mgr.delete_worldbook("中文书"), "delete CJK worldbook succeeds")
        _assert("中文书" not in mgr.list_worldbooks(), "deleted wb not in list")
        # verify binding cleaned
        user2_bindings = mgr.bindings.get('user_bindings', {}).get('user2', [])
        _assert("中文书" not in user2_bindings,
                "binding cleaned after delete")

        # ── 8. Bug-fix #3: ST import keys coercion ──────────────────────
        print("\n== Bug-fix #3: ST import keys ==")
        st_path = os.path.join(tmpdir, "st_lore.json")
        st_data = {
            "entries": {
                "0": {
                    "comment": "test entry",
                    "content": "some lore",
                    "key": "fire,flame",   # string, NOT list
                    "constant": False,
                    "disable": False,
                    "position": 2,
                    "uid": 0,
                }
            }
        }
        with open(st_path, 'w', encoding='utf-8') as f:
            json.dump(st_data, f)

        _assert(mgr.import_from_st(st_path, "st_import"),
                "import_from_st succeeds")
        imported = mgr.get_worldbook("st_import")
        _assert(imported is not None, "imported worldbook exists")
        assert imported is not None  # for type checker
        imported_keys = imported["entries"][0]["keys"]
        _assert(isinstance(imported_keys, list),
                f"keys is list (got {type(imported_keys).__name__})")
        _assert(imported_keys == ["fire", "flame"],
                f"keys parsed correctly: {imported_keys}")

        _assert(not mgr.import_from_st(st_path, "../evil"),
                "import rejects path-traversal name")

    print(f"\n{'='*40}")
    print(f"Results: {passed} passed, {failed} failed")
    sys.exit(1 if failed else 0)
