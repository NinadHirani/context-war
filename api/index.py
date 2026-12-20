import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.main import app  # noqa: E402  (ASGI app for the serverless runtime)


class VercelPathFix:
    """Vercel rewrites every path to /api/index before the function runs, so the
    ASGI scope no longer carries the path the user asked for. Restore it from the
    headers Vercel sets, falling back to / for the UI entry point."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            headers = {k.lower(): v for k, v in scope.get("headers", [])}
            original = headers.get(b"x-matched-path") or headers.get(b"x-forwarded-path")
            path = scope.get("path", "")
            if original:
                p = original.decode("utf-8", "ignore").split("?", 1)[0]
                if p and p not in ("/api/index", "/api/index/"):
                    scope = dict(scope)
                    scope["path"] = p
                    scope["raw_path"] = p.encode()
            elif path in ("/api/index", "/api/index/"):
                scope = dict(scope)
                scope["path"] = "/"
                scope["raw_path"] = b"/"
        await self.inner(scope, receive, send)


app = VercelPathFix(app)
