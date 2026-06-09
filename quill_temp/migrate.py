#!/usr/bin/env python3
"""Quill v4.1 Data Migration — copies intimate_send data to quill format.

Usage:
    python migrate.py

Copies from intimate_send to quill (v4.1):
    - KB database (intimate_kb.db -> quill_kb.db)
    - Worldbooks (*.json + bindings.json)
    - Activation triggers (activation_triggers.yaml)

Source data is NEVER modified. Read-only on source.
"""

import os
import sys
import shutil
import sqlite3
import json
import glob

OLD_PLUGIN_DIR = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "intimate_send"))
NEW_PLUGIN_DIR = os.path.dirname(__file__)


def copy_kb(old_dir: str, new_dir: str) -> int:
    """Copy KB database. Returns entry count, or -1 if skipped."""
    src = os.path.join(old_dir, "knowledge", "intimate_kb.db")
    dst_dir = os.path.join(new_dir, "knowledge")
    dst = os.path.join(dst_dir, "quill_kb.db")

    if not os.path.isfile(src):
        print(f"  [WARN] KB not found: {src}")
        print("  [WARN] Skipping KB migration.")
        return -1

    os.makedirs(dst_dir, exist_ok=True)
    shutil.copy2(src, dst)
    print(f"  [OK] Copied {src}")
    print(f"       -> {dst}")

    # Verify and count entries
    try:
        conn = sqlite3.connect(dst)
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM knowledge_base")
        count = cur.fetchone()[0]
        conn.close()
        print(f"  [OK] Verified: {count} KB entries")
        return count
    except Exception as e:
        print(f"  [WARN] Could not verify KB entries: {e}")
        return -1


def copy_worldbooks(old_dir: str, new_dir: str) -> int:
    """Copy worldbook JSON files + bindings.json. Returns count of worldbooks copied."""
    src_dir = os.path.join(old_dir, "worldbooks")
    dst_dir = os.path.join(new_dir, "worldbooks")

    if not os.path.isdir(src_dir):
        print(f"  [WARN] Worldbooks dir not found: {src_dir}")
        print("  [WARN] Skipping worldbook migration.")
        return 0

    os.makedirs(dst_dir, exist_ok=True)

    # Copy worldbook JSON files (skip bindings.json here, handle separately)
    wb_files = glob.glob(os.path.join(src_dir, "*.json"))
    bindings_copied = False
    wb_count = 0

    for f in wb_files:
        fname = os.path.basename(f)
        if fname == "bindings.json":
            continue
        dst = os.path.join(dst_dir, fname)
        try:
            shutil.copy2(f, dst)
            print(f"  [OK] Copied worldbook: {fname}")
            wb_count += 1
        except Exception as e:
            print(f"  [ERR] Failed to copy {fname}: {e}")

    # Copy bindings.json
    bindings_src = os.path.join(src_dir, "bindings.json")
    if os.path.isfile(bindings_src):
        try:
            shutil.copy2(bindings_src, os.path.join(dst_dir, "bindings.json"))
            print("  [OK] Copied bindings.json")
            bindings_copied = True
        except Exception as e:
            print(f"  [ERR] Failed to copy bindings.json: {e}")
    else:
        print("  [WARN] bindings.json not found, skipping.")

    # Report binding count
    if bindings_copied:
        try:
            with open(os.path.join(dst_dir, "bindings.json"), "r", encoding="utf-8") as fp:
                bindings = json.load(fp)
            user_bindings = len(bindings.get("user_bindings", {}))
            persona_bindings = len(bindings.get("persona_bindings", {}))
            print(f"  [OK] Bindings: {user_bindings} user, {persona_bindings} persona")
        except Exception as e:
            print(f"  [WARN] Could not parse bindings.json: {e}")

    return wb_count


def copy_activation_triggers(old_dir: str, new_dir: str) -> bool:
    """Copy activation_triggers.yaml. Returns True if copied."""
    src = os.path.join(old_dir, "activation_triggers.yaml")
    dst = os.path.join(new_dir, "activation_triggers.yaml")

    if not os.path.isfile(src):
        print(f"  [WARN] activation_triggers.yaml not found: {src}")
        print("  [WARN] Skipping activation triggers migration.")
        return False

    try:
        shutil.copy2(src, dst)
        print(f"  [OK] Copied activation_triggers.yaml")
        return True
    except Exception as e:
        print(f"  [ERR] Failed to copy activation_triggers.yaml: {e}")
        return False


def main():
    print("=" * 50)
    print("Quill v4.1 Data Migration (intimate_send -> quill)")
    print("=" * 50)
    print(f"  Source: {OLD_PLUGIN_DIR}")
    print(f"  Target: {NEW_PLUGIN_DIR}")
    print()

    # Check source exists
    if not os.path.isdir(OLD_PLUGIN_DIR):
        print(f"[ERROR] Source plugin directory not found:")
        print(f"  {OLD_PLUGIN_DIR}")
        print()
        print("Make sure the intimate_send plugin exists in the parent plugins directory.")
        sys.exit(1)

    # Ensure target exists
    os.makedirs(NEW_PLUGIN_DIR, exist_ok=True)

    kb_count = -1
    wb_count = 0
    triggers_ok = False

    # 1. KB
    print("[1/3] Migrating knowledge base...")
    kb_count = copy_kb(OLD_PLUGIN_DIR, NEW_PLUGIN_DIR)
    print()

    # 2. Worldbooks
    print("[2/3] Migrating worldbooks...")
    wb_count = copy_worldbooks(OLD_PLUGIN_DIR, NEW_PLUGIN_DIR)
    print()

    # 3. Activation triggers
    print("[3/3] Migrating activation triggers...")
    triggers_ok = copy_activation_triggers(OLD_PLUGIN_DIR, NEW_PLUGIN_DIR)
    print()

    # Summary
    print("=" * 50)
    print("Migration complete!")
    parts = []
    if kb_count >= 0:
        parts.append(f"{kb_count} KB entries")
    else:
        parts.append("KB: skipped")
    parts.append(f"{wb_count} worldbooks")
    parts.append(f"activation triggers: {'yes' if triggers_ok else 'skipped'}")
    print(f"  {', '.join(parts)}")
    print("=" * 50)


if __name__ == "__main__":
    main()
