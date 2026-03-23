"""
Page and API routes — notes, settings, import/export, RSS.
"""
import json
from fastapi import Request, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from app.models import Note, NoteRepository, NoteUpdate, build_rss
from app.formats import export_note, import_note
from app.settings import get_settings, save_settings


def register_routes(app, templates):
    """Attach all non-auth routes to the app."""

    def _uid(request: Request) -> int:
        return (getattr(request.state, "user", None) or {}).get("id", 0)

    def _user(request: Request) -> dict:
        return getattr(request.state, "user", None) or {}

    # --- Pages ---

    @app.get("/")
    async def home(request: Request):
        uid = _uid(request)
        note = NoteRepository.get_latest(uid)
        if not note:
            note = Note(user_id=uid)
            note.save()
        return RedirectResponse(f"/note/{note.id}", 302)

    @app.get("/dashboard", response_class=HTMLResponse)
    async def dashboard(request: Request, sort: str | None = None, reverse: bool | None = None):
        uid = _uid(request)
        sort_modes = {"updated": "Updated", "opened": "Opened", "created": "Created", "title": "A-Z"}
        sort = sort if sort in sort_modes else "updated"
        reverse = reverse if reverse is not None else False
        return templates.TemplateResponse("dashboard.html", {
            "request": request, "notes": NoteRepository.get_notes(uid, sort_by=sort, reverse=reverse),
            "current_sort": sort, "reverse": reverse, "sort_modes": sort_modes,
            "current_path": "/dashboard", "user": _user(request),
        })

    @app.get("/settings", response_class=HTMLResponse)
    async def settings_page(request: Request):
        return templates.TemplateResponse("settings.html", {
            "request": request, "current_path": "/settings", "user": _user(request),
        })

    @app.get("/note/{note_id}", response_class=HTMLResponse)
    async def get_note(request: Request, note_id: str):
        uid = _uid(request)
        note = NoteRepository.get(note_id, uid)
        if not note:
            return templates.TemplateResponse("404.html", {"request": request}, status_code=404)
        note.mark_opened()
        return templates.TemplateResponse("note.html", {
            "request": request, "note": note, "note_id": note.id,
            "notes": NoteRepository.get_notes(uid, exclude_ids=[note.id], limit=10, sort_by="opened"),
            "current_path": f"/note/{note_id}", "user": _user(request),
        })

    # --- Notes API ---

    @app.get("/new")
    async def new_note(request: Request, reuse: bool | None = None):
        uid = _uid(request)
        reuse_empty = reuse if reuse is not None else get_settings(uid).get("reuse_empty_notes", True)
        if reuse_empty:
            latest = NoteRepository.get_latest(uid)
            if latest and latest.is_empty():
                return RedirectResponse(f"/note/{latest.id}", 302)
        note = Note(user_id=uid)
        note.save()
        return RedirectResponse(f"/note/{note.id}", 302)

    @app.post("/note/{note_id}")
    async def save_note(request: Request, note_id: str, update: NoteUpdate):
        note = NoteRepository.get(note_id, _uid(request))
        if not note:
            return {"error": "Note not found"}
        note.title, note.ops, note.plaintext = update.title, update.ops, update.plaintext
        note.save()
        return {"status": "ok", "updated_at": note.updated_at}

    @app.delete("/note/{note_id}")
    async def delete_note(request: Request, note_id: str):
        if not NoteRepository.delete(note_id, _uid(request)):
            return {"error": "Note not found"}
        return {"status": "ok"}

    @app.get("/note/{note_id}/meta")
    async def get_note_meta(request: Request, note_id: str):
        meta = NoteRepository.get_meta(note_id, _uid(request))
        return meta if meta else {"error": "Note not found"}

    # --- Import / Export ---

    @app.post("/import")
    async def import_note_route(request: Request, file: UploadFile = File(...)):
        uid = _uid(request)
        ext = (file.filename or "").rsplit(".", 1)[-1].lower() if "." in (file.filename or "") else ""
        fmt = {"json": "json", "txt": "txt", "md": "md", "markdown": "md", "text": "txt"}.get(ext)
        if not fmt:
            return Response(json.dumps({"error": f"Unsupported: .{ext}"}), media_type="application/json", status_code=400)
        content = (await file.read()).decode("utf-8", errors="replace")
        result = import_note(content, fmt)
        if not result:
            return Response(json.dumps({"error": "Failed to parse"}), media_type="application/json", status_code=400)
        note = Note(user_id=uid, title=result["title"], ops=result["ops"], plaintext=result["plaintext"])
        note.save()
        return RedirectResponse(f"/note/{note.id}", 302)

    @app.get("/note/{note_id}/export/{format}")
    async def export_note_route(request: Request, note_id: str, format: str):
        note = NoteRepository.get(note_id, _uid(request))
        if not note:
            return {"error": "Note not found"}
        result = export_note(note, format)
        if not result:
            return {"error": "Unknown format"}
        filename, content, media_type, ext = result
        return Response(content, media_type=media_type, headers={"Content-Disposition": f'attachment; filename="{filename}.{ext}"'})

    # --- Settings API ---

    @app.get("/api/settings")
    async def api_get_settings(request: Request):
        return get_settings(_uid(request))

    @app.post("/api/settings")
    async def api_update_settings(request: Request):
        uid = _uid(request)
        data = await request.json()
        from app.settings import DEFAULTS
        clean = {k: data[k] for k in data if k in DEFAULTS}
        merged = {**get_settings(uid), **clean}
        if save_settings(merged, uid):
            return {"status": "ok", "settings": merged}
        return Response(json.dumps({"error": "Failed to save"}), media_type="application/json", status_code=500)

    # --- RSS ---

    @app.get("/rss.xml")
    async def rss_feed(request: Request):
        uid = _uid(request)
        base_url = str(request.base_url).rstrip("/")
        return Response(
            build_rss(NoteRepository.get_notes(uid, limit=20, sort_by="updated"), base_url),
            media_type="application/rss+xml; charset=utf-8",
        )
