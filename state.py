
"""Observable application state and actions; screens never call persistence or REST directly."""

from __future__ import annotations

import logging
from typing import Any

import flet as ft

from services.account_media import AccountMediaService
from services.auth import AuthService
from services.backend import BackendError, SupabaseBackend
from services.media import MediaPicker
from services.follow_requests import FollowRequestService
from services.profile import ProfileService
from services.publishing import PublishingService
from services.social import SocialService
from storage import Storage

log = logging.getLogger(f"app.{__name__}")
StateContext = ft.create_context(None)


@ft.observable
class AppState:
    def __init__(self, storage: Storage, picker: MediaPicker, audio):
        self._storage = storage
        self._picker = picker
        self._audio = audio

        self.backend = SupabaseBackend()
        self.auth = AuthService(self.backend)
        self.account_media = AccountMediaService(self.backend)
        self.social = SocialService(self.backend)
        self.publisher = PublishingService(self.backend)
        self.follow_requests = FollowRequestService(self.backend)
        self.profiles = ProfileService(self.backend)

        self.project_url = ""
        self.publishable_key = ""
        self.user: dict[str, Any] | None = None
        self.auth_loading = True

        self.profile: dict[str, Any] = {}
        self.schema_status = "Not connected"
        self.feed: list[dict[str, Any]] = []
        self.stories: list[dict[str, Any]] = []
        self.unread_messages_count = 0
        self.unread_notifications_count = 0
        self.data_status = "idle"
        self.settings: dict[str, Any] = {"theme": "light"}

    @property
    def user_id(self) -> str:
        return str((self.user or {}).get("id", ""))

    async def initialize(self):
        self.auth_loading = True

        try:
            self.project_url = str(
                await self._storage.get("project_url") or ""
            )
            self.publishable_key = str(
                await self._storage.get("publishable_key") or ""
            )
            self.settings = (
                await self._storage.get_json("settings")
                or {"theme": "light"}
            )

            self.backend.project_url = self.project_url.rstrip("/")
            self.backend.anon_key = self.publishable_key.strip()

            if not self.backend.configured:
                self.schema_status = "Add Supabase project settings"
                return

            try:
                await self.inspect_schema()
            except BackendError as exc:
                self.schema_status = str(exc)

            session = await self._storage.get_json("session")

            if session and session.get("refresh_token"):
                try:
                    tokens = await self.auth.refresh(
                        session["refresh_token"]
                    )

                    self._apply_session(tokens)
                    await self._persist_session()

                    try:
                        await self.load_my_profile()
                    except BackendError:
                        log.info(
                            "session restored; profile will retry after login"
                        )

                except BackendError:
                    await self._storage.remove("session")
                    self.backend.set_session("")
                    self.user = None
                    self.profile = {}
                    self._pending_session = None

        finally:
            self.auth_loading = False

    async def configure(self, project_url: str, publishable_key: str):
        url = project_url.strip().rstrip("/")

        if not url.startswith(("https://", "http://")) or not publishable_key.strip():
            raise BackendError(
                "Enter a valid Supabase URL and publishable (anon) key."
            )

        self.backend.project_url = url
        self.backend.anon_key = publishable_key.strip()

        self.project_url = url
        self.publishable_key = publishable_key.strip()

        await self._storage.set("project_url", url)
        await self._storage.set("publishable_key", self.publishable_key)

        await self.inspect_schema()

    async def inspect_schema(self):
        schema = await self.backend.inspect_schema()
        tables = sorted(schema)

        expected = {
            "profiles",
            "posts",
            "post_media",
            "stories",
            "follows",
            "follow_requests",
            "messages",
        }

        missing = sorted(expected - set(tables))

        self.schema_status = (
            "Schema detected"
            if not missing
            else "Missing exposed tables: " + ", ".join(missing)
        )

        return schema

    async def update_theme(self, value: str):
        self.settings = {**self.settings, "theme": value}
        await self._storage.set_json("settings", self.settings)

    def _apply_session(self, tokens: dict[str, Any]):
        self.user = tokens.get("user") or self.user

        self.backend.set_session(
            tokens.get("access_token", "")
        )

        self._pending_session = {
            "access_token": tokens.get("access_token", ""),
            "refresh_token": tokens.get("refresh_token", ""),
        }

    async def _persist_session(self):
        pending = getattr(self, "_pending_session", None)

        if pending:
            await self._storage.set_json("session", pending)

    async def sign_in(self, email: str, password: str):
        tokens = await self.auth.sign_in(email, password)

        self._apply_session(tokens)
        await self._persist_session()
        await self.load_my_profile()

    async def sign_up(
        self,
        email: str,
        password: str,
        username: str,
        display_name: str,
    ):
        if (
            self.backend.schema.get("profiles")
            and "username" in self.backend.schema["profiles"]
        ):
            try:
                found = await self.backend.select(
                    "profiles",
                    filters={
                        "username": f"ilike.{username.strip()}"
                    },
                    limit=1,
                )
            except BackendError:
                found = []

            if found:
                raise BackendError("That username is already taken.")

        result = await self.auth.sign_up(
            email,
            password,
            username,
            display_name,
        )

        if result.get("access_token"):
            self._apply_session(result)
            await self._persist_session()
            await self.load_my_profile()

        return result

    async def recover_password(self, email: str):
        await self.auth.recover(email)

    async def sign_out(self):
        try:
            await self.auth.sign_out()
        finally:
            self.backend.set_session("")
            self.user, self.profile = None, {}
            self._pending_session = None
            self.unread_messages_count = 0
            await self._storage.remove("session")

    async def load_my_profile(self):
        if not self.user_id:
            return

        rows = await self.backend.select(
            "profiles",
            filters={"id": f"eq.{self.user_id}"},
            limit=1,
        )

        self.profile = rows[0] if rows else {}

    async def load_profile(self, profile_id: str):
        rows = await self.backend.select(
            "profiles",
            filters={"id": f"eq.{profile_id}"},
            limit=1,
        )

        return rows[0] if rows else {}

    async def load_feed(self):
        self.data_status = "loading"

        try:
            self.feed = await self.social.feed(user_id=self.user_id)
            self.stories = await self.social.stories(
                viewer_id=self.user_id
            )
            self.data_status = "ready"

        except BackendError as exc:
            log.warning("feed load failed: %s", exc)
            self.data_status = str(exc)

    async def pick_media(self, kind: str, multiple: bool = False):
        picker_type = {
            "image": ft.FilePickerFileType.IMAGE,
            "video": ft.FilePickerFileType.VIDEO,
            "audio": ft.FilePickerFileType.AUDIO,
            "any": ft.FilePickerFileType.ANY,
        }.get(kind, ft.FilePickerFileType.ANY)

        return await self._picker.pick(picker_type, multiple)

    async def publish_post(
        self,
        caption: str,
        visibility: str,
        files: list[Any],
    ):
        record = await self.publisher.publish_post(
            self.user_id,
            caption,
            visibility,
            files,
        )

        await self.load_feed()
        return record

    async def delete_post(self, post_id: str):
        await self.social.delete_post(post_id)
        await self.load_feed()

    async def saved_posts(self):
        return await self.social.saved_posts(self.user_id)

    async def publish_story(
        self,
        caption: str,
        media: Any,
        audio: Any | None = None,
    ):
        result = await self.publisher.publish_story(
            self.user_id,
            caption,
            media,
            audio,
        )

        await self.load_feed()
        return result

    async def load_story(self, story_id: str):
        story = await self.social.story(story_id)

        if (
            story
            and self.user_id
            and str(story.get("user_id")) != self.user_id
        ):
            try:
                await self.social.record_story_view(
                    story_id,
                    self.user_id,
                )
            except BackendError:
                log.info(
                    "story view insert was denied by the existing policy"
                )

        return story

    async def delete_story(self, story: dict[str, Any]):
        await self.social.delete_story(story)
        await self.load_feed()

    async def story_viewers(self, story_id: str):
        return await self.social.story_viewers(story_id)

    async def toggle_story_like(self, story_id: str):
        return await self.social.toggle_story_like(
            self.user_id,
            story_id,
        )

    async def load_story_likes(self, story_id: str):
        return await self.social.story_likes(
            story_id,
            self.user_id,
        )

    async def load_story_replies(self, story_id: str):
        return await self.social.story_replies(story_id)

    async def add_story_reply(self, story_id: str, content: str):
        return await self.social.add_story_reply(
            self.user_id,
            story_id,
            content,
        )

    async def play_audio(self, source: str | bytes):
        self._audio.src = source
        await self._audio.play()

    async def pause_audio(self):
        await self._audio.pause()

    async def upload_avatar(self, file: Any):
        url = await self.account_media.upload_avatar(
            self.user_id,
            file,
        )

        await self.backend.update(
            "profiles",
            {"avatar_url": url},
            {"id": f"eq.{self.user_id}"},
        )

        await self.load_my_profile()
        return url

    async def upload_cover(self, file: Any):
        url = await self.account_media.upload_cover(
            self.user_id,
            file,
        )

        await self.backend.update(
            "profiles",
            {"cover_image_url": url},
            {"id": f"eq.{self.user_id}"},
        )

        await self.load_my_profile()
        return url

    async def update_profile(self, fields: dict[str, str]):
        allowed = {
            "username",
            "display_name",
            "bio",
            "website",
            "cover_image_url",
        }

        payload = {
            key: value.strip()
            for key, value in fields.items()
            if key in allowed
        }

        await self.backend.update(
            "profiles",
            payload,
            {"id": f"eq.{self.user_id}"},
        )

        await self.load_my_profile()

    async def search_users(self, query: str):
        return await self.social.search_users(query)

    async def load_discover(self):
        return await self.social.feed(
            user_id=self.user_id,
            limit=30,
        )

    async def toggle_like(self, post_id: str):
        return await self.social.toggle_like(
            self.user_id,
            post_id,
        )

    async def load_comments(self, post_id: str):
        return await self.social.comments(post_id)

    async def add_comment(self, post_id: str, content: str):
        return await self.social.add_comment(post_id, content)

    async def delete_comment(self, comment_id: str):
        return await self.social.delete_comment(comment_id)

    async def toggle_saved(self, post_id: str, saved: bool):
        return await self.social.save_post(
            self.user_id,
            post_id,
            saved,
        )

    async def follow(self, target_id: str, private: bool = False):
        return await self.social.follow(
            self.user_id,
            target_id,
            private,
        )

    async def unfollow(self, target_id: str):
        return await self.social.unfollow(
            self.user_id,
            target_id,
        )

    async def profile_posts(self, profile_id: str):
        return await self.social.feed(
            user_id=self.user_id,
            only_user_id=profile_id,
            limit=60,
        )

    async def profile_metrics(self, profile_id: str):
        return await self.profiles.metrics(profile_id)

    async def profile_follow_status(self, target_id: str):
        return await self.profiles.follow_status(
            self.user_id,
            target_id,
        )

    async def is_private_profile(
        self,
        profile_id: str,
        profile: dict[str, Any] | None = None,
    ):
        return await self.profiles.privacy(profile_id, profile)

    async def set_private_profile(self, private: bool):
        return await self.profiles.set_privacy(
            self.user_id,
            private,
        )

    async def pending_follow_requests(self):
        return await self.follow_requests.pending(self.user_id)

    async def follow_request_action(
        self,
        requester_id: str,
        accept: bool,
    ):
        return await self.social.follow_request_action(
            requester_id,
            self.user_id,
            accept,
        )

    async def load_notifications(self):
        return await self.social.notifications(self.user_id)

    async def refresh_unread_notifications_count(self):
        try:
            notifications = await self.load_notifications()

            if isinstance(notifications, dict):
                notifications = notifications.get("data", [])

            if not isinstance(notifications, list):
                notifications = []

            self.unread_notifications_count = sum(
                1
                for item in notifications
                if not item.get("is_read", False)
            )

        except Exception:
            logging.exception(
                "Failed to refresh unread notifications count"
            )

    async def mark_notifications_read(self):
        result = await self.social.mark_notifications_read(
            self.user_id
        )

        self.unread_notifications_count = 0
        return result

    async def load_conversations(self):
        conversations = await self.social.conversations(
            self.user_id
        )

        self.unread_messages_count = sum(
            max(0, int(item.get("unread_count") or 0))
            for item in conversations
        )

        return conversations

    async def refresh_unread_messages_count(self):
        if not self.user_id:
            self.unread_messages_count = 0
            return 0

        try:
            await self.load_conversations()
            return self.unread_messages_count

        except Exception as exc:
            log.warning(
                "Unread messages refresh failed: %s",
                exc,
            )
            return self.unread_messages_count

    async def load_messages(self, conversation_id: str):
        messages = await self.social.messages(conversation_id)
        await self.social.mark_read(conversation_id)
        await self.refresh_unread_messages_count()
        return messages

    async def start_conversation(self, target_user_id: str):
        return await self.social.start_conversation(target_user_id)

    async def send_message(
        self,
        conversation_id: str,
        content: str,
    ):
        return await self.social.send_message(
            conversation_id,
            self.user_id,
            content,
        )
        