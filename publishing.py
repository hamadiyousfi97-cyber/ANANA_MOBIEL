
"""Validate and upload post/story media through existing Supabase Storage buckets."""

from __future__ import annotations

import mimetypes
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from services.backend import BackendError, SupabaseBackend


MAX_MEDIA_BYTES = 20 * 1024 * 1024


class PublishingService:
    def __init__(self, backend: SupabaseBackend):
        self.api = backend

    @staticmethod
    def _file_info(
        file: Any,
        accepted: tuple[str, ...],
        label: str,
    ) -> tuple[bytes, str, str]:

        if not file:
            raise BackendError(f"Choose a {label} file.")

        filename = getattr(file, "name", "") or "media"
        data = getattr(file, "bytes", None)

        if not data:
            raise BackendError(
                f"Could not read {filename}. Choose the file again."
            )

        if not isinstance(data, bytes):
            try:
                data = bytes(data)
            except Exception as exc:
                raise BackendError(
                    f"Could not read {filename}."
                ) from exc

        if len(data) > MAX_MEDIA_BYTES:
            raise BackendError(
                "Media files must be 20 MB or smaller."
            )

        mime = (
            mimetypes.guess_type(filename)[0]
            or "application/octet-stream"
        )

        if not any(mime.startswith(item) for item in accepted):
            raise BackendError(
                f"Choose a valid {label} file."
            )

        return data, mime, filename

    @staticmethod
    def _path(user_id: str, filename: str) -> str:
        safe_name = (
            filename
            .replace("/", "_")
            .replace("\\", "_")
            .replace(" ", "_")
        )

        return f"{user_id}/{uuid.uuid4().hex}-{safe_name}"

    async def _cleanup(
        self,
        bucket: str,
        paths: list[str],
    ) -> None:
        for path in paths:
            try:
                await self.api.remove_storage_object(
                    bucket,
                    path,
                )
            except Exception:
                pass

    async def publish_post(
        self,
        user_id: str,
        caption: str,
        visibility: str,
        files: list[Any],
    ) -> dict[str, Any]:

        if not user_id:
            raise BackendError("You must sign in first.")

        if not files:
            raise BackendError(
                "Choose at least one image or video."
            )

        if visibility not in (
            "public",
            "followers",
            "private",
        ):
            raise BackendError("Invalid post visibility.")

        # Validate every file before creating the post.
        prepared_files = []

        for file in files:
            data, mime, filename = self._file_info(
                file,
                ("image/", "video/"),
                "image or video",
            )

            prepared_files.append(
                (data, mime, filename)
            )

        record = await self.api.insert(
            "posts",
            {
                "user_id": user_id,
                "caption": (caption or "").strip(),
                "visibility": visibility,
                "created_at": datetime.now(
                    timezone.utc
                ).isoformat(),
            },
        )

        if not isinstance(record, dict) or not record.get("id"):
            raise BackendError(
                "The post could not be created. "
                "Check the posts table and INSERT policy."
            )

        post_id = record["id"]
        uploaded_paths: list[str] = []

        try:
            for position, (data, mime, filename) in enumerate(
                prepared_files
            ):
                path = self._path(
                    user_id,
                    filename,
                )

                # Upload the media without creating a signed URL.
                await self.api.upload(
                    "posts",
                    path,
                    data,
                    mime,
                    create_signed_url=False,
                )

                uploaded_paths.append(path)

                # TEMPORARY TEST: check signed URL immediately.
                try:
                    test_url = await self.api.signed_url(
                        "posts",
                        path,
                    )
                    print(
                        "ANANA UPLOAD SIGNED URL SUCCESS:",
                        test_url[:120],
                    )
                except BackendError as exc:
                    print(
                        "ANANA UPLOAD SIGNED URL FAILED:",
                        str(exc),
                    )
                    raise

                media_type = (
                    "video"
                    if mime.startswith("video/")
                    else "image"
                )

                await self.api.insert(
                    "post_media",
                    {
                        "post_id": post_id,
                        "media_url": path,
                        "media_type": media_type,
                        "position": position,
                    },
                    returning=False,
                )

        except Exception:
            await self._cleanup(
                "posts",
                uploaded_paths,
            )

            try:
                await self.api.delete(
                    "posts",
                    {"id": f"eq.{post_id}"},
                )
            except Exception:
                pass

            raise

        return record
        


    async def publish_story(
        self,
        user_id: str,
        caption: str,
        media_file: Any,
        audio_file: Any | None = None,
    ) -> dict[str, Any]:

        if not user_id:
            raise BackendError("You must sign in first.")

        data, mime, filename = self._file_info(
            media_file,
            ("image/", "video/"),
            "image or video",
        )

        # The existing stories table has no audio_path
        # or audio_url column. Do not upload audio that
        # cannot be associated with its story.
        audio_column = None

        if audio_file:
            story_columns = self.api.schema.get(
                "stories",
                set(),
            )

            if "audio_path" in story_columns:
                audio_column = "audio_path"
            elif "audio_url" in story_columns:
                audio_column = "audio_url"
            else:
                raise BackendError(
                    "Your current stories table does not have "
                    "an audio_path or audio_url column. "
                    "Stories without audio can still be published. "
                    "To attach audio, the database needs an audio "
                    "column first."
                )

        audio_data = None
        audio_mime = None
        audio_filename = None

        if audio_file:
            (
                audio_data,
                audio_mime,
                audio_filename,
            ) = self._file_info(
                audio_file,
                ("audio/",),
                "audio",
            )

        now = datetime.now(timezone.utc)

        media_path = self._path(
            user_id,
            filename,
        )

        uploaded_paths: list[str] = []

        try:
            await self.api.upload(
                "stories",
                media_path,
                data,
                mime,
                create_signed_url=False,
            )

            uploaded_paths.append(media_path)

            payload = {
                "user_id": user_id,
                "caption": (caption or "").strip(),
                "media_url": media_path,
                "media_type": (
                    "video"
                    if mime.startswith("video/")
                    else "image"
                ),
                "created_at": now.isoformat(),
                "expires_at": (
                    now + timedelta(hours=24)
                ).isoformat(),
            }

            if audio_file and audio_column:
                audio_path = self._path(
                    user_id,
                    audio_filename,
                )

                await self.api.upload(
                    "stories",
                    audio_path,
                    audio_data,
                    audio_mime,
                    create_signed_url=False,
                )

                uploaded_paths.append(audio_path)

                payload[audio_column] = audio_path

            record = await self.api.insert(
                "stories",
                payload,
            )

            if not isinstance(record, dict) or not record.get("id"):
                raise BackendError(
                    "The story could not be saved. "
                    "Check the stories table and INSERT policy."
                )

            return record

        except Exception:
            await self._cleanup(
                "stories",
                uploaded_paths,
            )
            raise
            