import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class DebugApp:
    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            headers = {k.decode("utf-8", "ignore"): v.decode("utf-8", "ignore") for k, v in scope.get("headers", [])}
            body = json.dumps({
                "path": scope.get("path"),
                "raw_path": (scope.get("raw_path") or b"").decode("utf-8", "ignore"),
                "method": scope.get("method"),
                "headers": headers,
            }).encode()
            await send({"type": "http.response.start", "status": 200,
                        "headers": [(b"content-type", b"application/json"),
                                    (b"content-length", str(len(body)).encode())]})
            await send({"type": "http.response.body", "body": body})
            return
        await self.inner(scope, receive, send)


from app.main import app  # noqa: E402
app = DebugApp(app)
