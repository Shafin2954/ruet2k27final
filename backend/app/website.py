"""Serves the built React site. Unknown paths get index.html, so page links survive a refresh."""

from fastapi import HTTPException
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import Response
from starlette.types import Scope


class Website(StaticFiles):
    async def get_response(self, path: str, scope: Scope) -> Response:
        try:
            return await super().get_response(path, scope)
        except (HTTPException, StarletteHTTPException) as error:
            is_page = not scope["path"].startswith("/api/")
            if error.status_code == 404 and is_page:
                return await super().get_response("index.html", scope)
            raise
