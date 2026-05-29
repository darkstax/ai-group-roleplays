# -*- coding: utf-8 -*-
"""Worldbook keyword matching — extracted from Quill's worldbook.py."""

from typing import List


def get_constant_entries(entries: list) -> list:
    return [e for e in entries if e.get("enabled", True) and e.get("is_constant", False)]


def match_entries(entries: list, user_input: str, top_k: int = 0) -> list:
    """Keyword matching (substring, case-insensitive). Returns matched entries sorted by score."""
    msg_lower = user_input.lower()
    results = []

    for entry in entries:
        if not entry.get("enabled", True):
            continue
        if entry.get("is_constant", False):
            continue
        keys = entry.get("keys", [])
        score = 0
        matched = []
        for key in keys:
            if not isinstance(key, str) or not key:
                continue
            if key.lower() in msg_lower:
                score += 1
                matched.append(key)
        if score > 0:
            e = {**entry, "_match_score": score, "_matched_keys": matched}
            results.append(e)

    results.sort(key=lambda x: x.get("_match_score", 0), reverse=True)
    if top_k > 0:
        return results[:top_k]
    return results
