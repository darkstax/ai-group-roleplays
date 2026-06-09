# -*- coding: utf-8 -*-
"""Quill Web Panel API Routes — thin wrapper around _route_core handlers."""

import os
from functools import wraps

from quart import request, jsonify, Response as QuartResponse

from astrbot.dashboard.routes.route import Response

from ._route_core import (
    handle_kb_list,
    handle_kb_get,
    handle_kb_create,
    handle_kb_update,
    handle_kb_delete,
    handle_kb_toggle,
    handle_kb_export,
    handle_kb_import,
    handle_kb_test,
    handle_kb_categories,
    handle_wb_list,
    handle_wb_get,
    handle_wb_create,
    handle_wb_delete,
    handle_wb_entry_create,
    handle_wb_entry_update,
    handle_wb_entry_delete,
    handle_wb_import_st,
    handle_wb_export_st,
    handle_wb_bindings,
    handle_wb_bind,
    handle_wb_unbind,
)


def _api(handler):
    """Decorator: uniform error handling for all route handlers."""
    @wraps(handler)
    async def wrapper(*args, **kwargs):
        try:
            return await handler(*args, **kwargs)
        except Exception as e:
            return jsonify(Response().error(str(e)).__dict__)
    return wrapper


def _wrap(result: dict):
    """Convert _route_core result dict to AstrBot Response."""
    if result.get("status") == "ok":
        resp = Response().ok(result.get("data"), **{k: v for k, v in result.items() if k not in ("status", "data")})
        return jsonify(resp.__dict__)
    return jsonify(Response().error(result.get("message", "Unknown error")).__dict__)


class QuillRoutes:
    def __init__(self, kb_manager, wb_manager, context):
        self.kb_manager = kb_manager
        self.wb_manager = wb_manager
        self.context = context

    def get_routes(self):
        return [
            ("/quill/panel", ["GET"], self.serve_panel, "Serve panel HTML"),
            ("/quill/kb/list", ["GET"], self.kb_list, "List KB entries"),
            ("/quill/kb/get", ["POST"], self.kb_get, "Get KB entry"),
            ("/quill/kb/create", ["POST"], self.kb_create, "Create KB entry"),
            ("/quill/kb/update", ["POST"], self.kb_update, "Update KB entry"),
            ("/quill/kb/delete", ["POST"], self.kb_delete, "Delete KB entry"),
            ("/quill/kb/toggle", ["POST"], self.kb_toggle, "Toggle KB entry"),
            ("/quill/kb/export", ["GET"], self.kb_export, "Export KB entries"),
            ("/quill/kb/import", ["POST"], self.kb_import, "Import KB entries"),
            ("/quill/kb/test", ["POST"], self.kb_test, "Test KB matching"),
            ("/quill/kb/categories", ["GET"], self.kb_categories, "List KB categories"),
            ("/quill/wb/list", ["GET"], self.wb_list, "List worldbooks"),
            ("/quill/wb/get", ["POST"], self.wb_get, "Get worldbook"),
            ("/quill/wb/create", ["POST"], self.wb_create, "Create worldbook"),
            ("/quill/wb/delete", ["POST"], self.wb_delete, "Delete worldbook"),
            ("/quill/wb/entry/create", ["POST"], self.wb_entry_create, "Create WB entry"),
            ("/quill/wb/entry/update", ["POST"], self.wb_entry_update, "Update WB entry"),
            ("/quill/wb/entry/delete", ["POST"], self.wb_entry_delete, "Delete WB entry"),
            ("/quill/wb/import_st", ["POST"], self.wb_import_st, "Import ST format"),
            ("/quill/wb/export_st", ["GET"], self.wb_export_st, "Export ST format"),
            ("/quill/wb/bindings", ["GET"], self.wb_bindings, "Get WB bindings"),
            ("/quill/wb/bind", ["POST"], self.wb_bind, "Bind worldbook"),
            ("/quill/wb/unbind", ["POST"], self.wb_unbind, "Unbind worldbook"),
            ("/quill/persona/list", ["GET"], self.persona_list, "List personas"),
        ]

    # ── Panel ─────────────────────────────────────────────────

    @_api
    async def serve_panel(self):
        html_path = os.path.join(
            os.path.dirname(__file__), "web_panel", "static", "index.html"
        )
        if not os.path.isfile(html_path):
            return QuartResponse(
                "<h1>Quill Web Panel</h1><p>Frontend not built yet. Use the API endpoints directly.</p>",
                content_type="text/html",
                status=501,
            )
        with open(html_path, "r", encoding="utf-8") as f:
            return QuartResponse(f.read(), content_type="text/html")

    # ── KB ────────────────────────────────────────────────────

    async def kb_list(self):
        category = request.args.get("category")
        search = request.args.get("search")
        page = int(request.args.get("page", 1))
        per_page = min(int(request.args.get("per_page", 20)), 100)
        return _wrap(await handle_kb_list(self.kb_manager, category, search, page, per_page))

    async def kb_get(self):
        data = await request.json
        return _wrap(await handle_kb_get(self.kb_manager, data.get("entry_id") if data else None))

    async def kb_create(self):
        return _wrap(await handle_kb_create(self.kb_manager, await request.json))

    async def kb_update(self):
        return _wrap(await handle_kb_update(self.kb_manager, await request.json))

    async def kb_delete(self):
        data = await request.json
        return _wrap(await handle_kb_delete(self.kb_manager, data.get("entry_id") if data else None))

    async def kb_toggle(self):
        data = await request.json
        entry_id = data.get("entry_id") if data else None
        enabled = data.get("enabled", True) if data else True
        return _wrap(await handle_kb_toggle(self.kb_manager, entry_id, enabled))

    async def kb_export(self):
        return _wrap(await handle_kb_export(self.kb_manager))

    async def kb_import(self):
        data = await request.json
        entries = (data or {}).get("entries", [])
        return _wrap(await handle_kb_import(self.kb_manager, entries))

    async def kb_test(self):
        data = await request.json
        text = (data or {}).get("text")
        return _wrap(await handle_kb_test(self.kb_manager, text))

    async def kb_categories(self):
        return _wrap(await handle_kb_categories(self.kb_manager))

    # ── WB ────────────────────────────────────────────────────

    async def wb_list(self):
        return _wrap(await handle_wb_list(self.wb_manager))

    async def wb_get(self):
        data = await request.json
        return _wrap(await handle_wb_get(self.wb_manager, (data or {}).get("name")))

    async def wb_create(self):
        data = await request.json
        return _wrap(await handle_wb_create(self.wb_manager, (data or {}).get("name"), (data or {}).get("description", "")))

    async def wb_delete(self):
        data = await request.json
        return _wrap(await handle_wb_delete(self.wb_manager, (data or {}).get("name")))

    async def wb_entry_create(self):
        data = await request.json
        name = (data or {}).get("name")
        entry = (data or {}).get("entry")
        return _wrap(await handle_wb_entry_create(self.wb_manager, name, entry))

    async def wb_entry_update(self):
        data = await request.json
        name = (data or {}).get("name")
        entry_id = (data or {}).get("entry_id")
        entry = (data or {}).get("entry")
        return _wrap(await handle_wb_entry_update(self.wb_manager, name, entry_id, entry))

    async def wb_entry_delete(self):
        data = await request.json
        name = (data or {}).get("name")
        entry_id = (data or {}).get("entry_id")
        return _wrap(await handle_wb_entry_delete(self.wb_manager, name, entry_id))

    async def wb_import_st(self):
        files = await request.files
        upload = files.get("file")
        if not upload:
            return jsonify(Response().error("No file uploaded").__dict__)
        form = await request.form
        name = form.get("name")
        if not name:
            return jsonify(Response().error("Worldbook name required").__dict__)
        return _wrap(await handle_wb_import_st(self.wb_manager, name, await upload.read()))

    async def wb_export_st(self):
        name = request.args.get("name")
        return _wrap(await handle_wb_export_st(self.wb_manager, name))

    async def wb_bindings(self):
        return _wrap(await handle_wb_bindings(self.wb_manager))

    async def wb_bind(self):
        data = await request.json
        name = (data or {}).get("name")
        bind_type = (data or {}).get("type", "persona")
        if bind_type == "persona":
            target_id = (data or {}).get("persona_id")
        else:
            target_id = (data or {}).get("user_id")
        return _wrap(await handle_wb_bind(self.wb_manager, bind_type, target_id, name))

    async def wb_unbind(self):
        data = await request.json
        name = (data or {}).get("name")
        unbind_type = (data or {}).get("type", "persona")
        if unbind_type == "persona":
            target_id = (data or {}).get("persona_id")
        else:
            target_id = (data or {}).get("user_id")
        return _wrap(await handle_wb_unbind(self.wb_manager, unbind_type, target_id, name))

    # ── Persona ───────────────────────────────────────────────

    @_api
    async def persona_list(self):
        persona_mgr = self.context.persona_manager
        return jsonify(Response().ok({"personas": [
            {"persona_id": p.persona_id, "name": p.persona_id}
            for p in persona_mgr.personas
        ]}).__dict__)
