"""Profile image uploads to the existing public avatars bucket."""

from __future__ import annotations

import mimetypes
import uuid
from typing import Any

from services.backend import BackendError, SupabaseBackend


class AccountMediaService:
    def __init__(self, backend: SupabaseBackend):
        self.api = backend

    async def _upload_image(self, user_id: str, file: Any, *, max_bytes: int, label: str) -> str:
        if not user_id:
            raise BackendError("Sign in before changing profile images.")
        if not file or not file.bytes:
            raise BackendError("Choose an image file first.")
        if len(file.bytes) > max_bytes:
            raise BackendError(f"{label} must be {max_bytes // (1024 * 1024)} MB or smaller.")
        mime = mimetypes.guess_type(file.name)[0] or "image/jpeg"
        if not mime.startswith("image/"):
            raise BackendError("Profile images must be image files.")
        safe_name = file.name.replace("/", "_").replace("\\", "_")
        path = f"{user_id}/{uuid.uuid4().hex}-{safe_name}"
        return await self.api.upload("avatars", path, file.bytes, mime)

    async def upload_avatar(self, user_id: str, file: Any) -> str:
        return await self._upload_image(user_id, file, max_bytes=10 * 1024 * 1024, label="Profile photos")

    async def upload_cover(self, user_id: str, file: Any) -> str:
        url = await self._upload_image(user_id, file, max_bytes=15 * 1024 * 1024, label="Cover images")
        # Return the path URL; the state layer persists it to profiles after upload.
        return url
