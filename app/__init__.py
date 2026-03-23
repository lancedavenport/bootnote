"""
bootnote — app factory.
"""
import app.dotenv  # loads .env before any module reads os.environ

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

from app.db import init_db
from app.auth import get_current_user, is_public_path, user_count

init_db()

app = FastAPI()
templates = Jinja2Templates(directory="templates")
app.mount("/static", StaticFiles(directory="static"), name="static")


class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if is_public_path(request.url.path):
            return await call_next(request)

        user = get_current_user(request)
        if user is None:
            if request.url.path.startswith("/api/"):
                return JSONResponse({"error": "Not authenticated"}, status_code=401)
            dest = "/register" if user_count() == 0 else "/login"
            if request.url.path not in ("/register", "/login"):
                return RedirectResponse(dest, 302)

        request.state.user = user
        return await call_next(request)


app.add_middleware(AuthMiddleware)

from app.auth import register_auth_routes    # noqa: E402
from app.routes import register_routes       # noqa: E402

register_auth_routes(app, templates)
register_routes(app, templates)