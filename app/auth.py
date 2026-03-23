"""
Authentication — users, sessions, cookie helpers, and auth routes.
"""
import os
import secrets
import bcrypt
from fastapi import Request
from fastapi.responses import RedirectResponse

from app.db import get_db, now_ms

SESSION_COOKIE = "bootnote_session"
SESSION_MAX_AGE = 30 * 24 * 60 * 60  # 30 days (seconds)

PUBLIC_PATHS = {"/login", "/register", "/static"}


# -----------
# Password
# -----------
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())


# -----------
# Users
# -----------
def create_user(username: str, password: str) -> dict | None:
    username = username.strip().lower()
    try:
        with get_db() as db:
            db.execute(
                "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
                (username, hash_password(password), now_ms()),
            )
            row = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
            return dict(row) if row else None
    except Exception:
        return None


def get_user_by_username(username: str) -> dict | None:
    with get_db() as db:
        row = db.execute("SELECT * FROM users WHERE username = ?", (username.strip().lower(),)).fetchone()
        return dict(row) if row else None


def user_count() -> int:
    with get_db() as db:
        return db.execute("SELECT COUNT(*) FROM users").fetchone()[0]


# -----------
# Sessions
# -----------
def create_session(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    ts = now_ms()
    with get_db() as db:
        db.execute(
            "INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
            (token, user_id, ts, ts + SESSION_MAX_AGE * 1000),
        )
    return token


def get_session_user(token: str) -> dict | None:
    if not token:
        return None
    with get_db() as db:
        row = db.execute(
            "SELECT u.* FROM sessions s JOIN users u ON s.user_id = u.id WHERE s.token = ? AND s.expires_at > ?",
            (token, now_ms()),
        ).fetchone()
        return dict(row) if row else None


def delete_session(token: str):
    with get_db() as db:
        db.execute("DELETE FROM sessions WHERE token = ?", (token,))


# -----------
# Request helpers
# -----------
def get_current_user(request: Request) -> dict | None:
    return get_session_user(request.cookies.get(SESSION_COOKIE, ""))


def set_session_cookie(response, token: str):
    response.set_cookie(key=SESSION_COOKIE, value=token, max_age=SESSION_MAX_AGE, httponly=True, samesite="strict")
    return response


def clear_session_cookie(response):
    response.delete_cookie(key=SESSION_COOKIE)
    return response


def is_public_path(path: str) -> bool:
    return any(path == p or path.startswith(p + "/") for p in PUBLIC_PATHS)


def registration_allowed() -> bool:
    if user_count() == 0:
        return True
    return os.environ.get("ALLOW_REGISTRATION", "false").lower() in ("true", "1", "yes")


# -----------
# Route handlers (called from __init__.py)
# -----------
def register_auth_routes(app, templates):
    """Attach /login, /register, /logout and account API routes to the app."""

    @app.get("/login")
    async def login_page(request: Request):
        if get_current_user(request):
            return RedirectResponse("/", 302)
        if user_count() == 0:
            return RedirectResponse("/register", 302)
        return templates.TemplateResponse("login.html", {
            "request": request, "mode": "login", "error": None,
            "registration_allowed": registration_allowed(),
        })

    @app.post("/login")
    async def login_submit(request: Request):
        form = await request.form()
        username = str(form.get("username", ""))
        password = str(form.get("password", ""))
        user = get_user_by_username(username)
        if not user or not verify_password(password, user["password_hash"]):
            return templates.TemplateResponse("login.html", {
                "request": request, "mode": "login",
                "error": "Invalid username or password",
                "registration_allowed": registration_allowed(),
            })
        resp = RedirectResponse("/", 302)
        return set_session_cookie(resp, create_session(user["id"]))

    @app.get("/register")
    async def register_page(request: Request):
        if get_current_user(request):
            return RedirectResponse("/", 302)
        if not registration_allowed():
            return RedirectResponse("/login", 302)
        return templates.TemplateResponse("login.html", {
            "request": request, "mode": "register", "error": None,
            "is_first_user": user_count() == 0,
        })

    @app.post("/register")
    async def register_submit(request: Request):
        if not registration_allowed():
            return RedirectResponse("/login", 302)
        form = await request.form()
        username = str(form.get("username", "")).strip()
        password = str(form.get("password", ""))
        confirm = str(form.get("confirm", ""))

        error = None
        if len(username) < 2:
            error = "Username must be at least 2 characters"
        elif not password:
            error = "Password is required"
        elif password != confirm:
            error = "Passwords don't match"
        if error:
            return templates.TemplateResponse("login.html", {
                "request": request, "mode": "register", "error": error,
                "is_first_user": user_count() == 0,
            })

        user = create_user(username, password)
        if not user:
            return templates.TemplateResponse("login.html", {
                "request": request, "mode": "register",
                "error": "Username already taken", "is_first_user": user_count() == 0,
            })
        resp = RedirectResponse("/", 302)
        return set_session_cookie(resp, create_session(user["id"]))

    @app.get("/logout")
    async def logout(request: Request):
        token = request.cookies.get(SESSION_COOKIE)
        if token:
            delete_session(token)
        resp = RedirectResponse("/login", 302)
        return clear_session_cookie(resp)

    # --- Account API ---
    import json
    from fastapi.responses import Response

    def _json_error(msg: str, status: int = 400):
        return Response(json.dumps({"error": msg}), media_type="application/json", status_code=status)

    @app.get("/api/account")
    async def api_get_account(request: Request):
        u = request.state.user
        return {"username": u["username"], "created_at": u["created_at"]}

    @app.post("/api/account/password")
    async def api_change_password(request: Request):
        u = request.state.user
        data = await request.json()
        if not verify_password(data.get("current_password", ""), u["password_hash"]):
            return _json_error("Current password is incorrect")
        if not data.get("new_password"):
            return _json_error("New password is required")
        with get_db() as db:
            db.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                       (hash_password(data["new_password"]), u["id"]))
        return {"status": "ok"}

    @app.post("/api/account/username")
    async def api_change_username(request: Request):
        u = request.state.user
        data = await request.json()
        new = data.get("username", "").strip().lower()
        if len(new) < 2:
            return _json_error("Username must be at least 2 characters")
        try:
            with get_db() as db:
                db.execute("UPDATE users SET username = ? WHERE id = ?", (new, u["id"]))
        except Exception:
            return _json_error("Username already taken")
        return {"status": "ok", "username": new}

    @app.post("/api/account/delete")
    async def api_delete_account(request: Request):
        u = request.state.user
        data = await request.json()
        if not verify_password(data.get("password", ""), u["password_hash"]):
            return _json_error("Incorrect password")
        uid = u["id"]
        with get_db() as db:
            for tbl in ("notes", "settings", "sessions"):
                db.execute(f"DELETE FROM {tbl} WHERE user_id = ?", (uid,))
            db.execute("DELETE FROM users WHERE id = ?", (uid,))
        resp = RedirectResponse("/login", 302)
        return clear_session_cookie(resp)