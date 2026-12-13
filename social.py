
"""RLS-governed social data operations. No service-role credential is used."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from services.backend import BackendError, SupabaseBackend
from services.response_shapes import id_from_response, rows_from_response

log = logging.getLogger(f"app.{__name__}")


class SocialService:
    def __init__(self, backend: SupabaseBackend):
        self.api = backend

    def _column(self, table: str, *candidates: str) -> str:
        columns = self.api.schema.get(table, set())
        return next((name for name in candidates if name in columns), candidates[0])

    async def _profiles(self, user_ids: list[str]) -> dict[str, dict[str, Any]]:
        ids = list(dict.fromkeys(i for i in user_ids if i))
        if not ids:
            return {}
        rows = await self.api.select("profiles", filters={"id": f"in.({','.join(ids)})"}, limit=len(ids))
        return {str(row.get("id")): row for row in rows}

    async def feed(
        self,
        limit: int = 24,
        user_id: str = "",
        only_user_id: str = "",
    ) -> list[dict[str, Any]]:
        filters = {"user_id": f"eq.{only_user_id}"} if only_user_id else None

        posts = await self.api.select(
            "posts", filters=filters, order="created_at.desc", limit=limit
        )
        if not posts:
            return []

        ids = [str(row.get("id")) for row in posts if row.get("id")]
        user_ids = [str(row.get("user_id", "")) for row in posts]

        media = await self.api.select(
            "post_media",
            filters={"post_id": f"in.({','.join(ids)})"},
            limit=limit * 4,
        )
        profiles = await self._profiles(user_ids)

        likes = await self.api.select(
            "likes",
            filters={"post_id": f"in.({','.join(ids)})"},
            limit=limit * 80,
        )
        comments = await self.api.select(
            "comments",
            filters={"post_id": f"in.({','.join(ids)})"},
            limit=limit * 100,
        )

        comment_counts: dict[str, int] = {}
        for item in comments:
            post_key = str(item.get("post_id", ""))
            comment_counts[post_key] = comment_counts.get(post_key, 0) + 1

        mine_likes = {
            str(item.get("post_id"))
            for item in likes
            if str(item.get("user_id", "")) == user_id
        }

        saved_rows = (
            await self.api.select(
                "saved_posts",
                filters={
                    "user_id": f"eq.{user_id}",
                    "post_id": f"in.({','.join(ids)})",
                },
                limit=limit,
            )
            if user_id else []
        )
        saved_ids = {str(item.get("post_id")) for item in saved_rows}

        counts: dict[str, int] = {}
        for item in likes:
            post_key = str(item.get("post_id", ""))
            counts[post_key] = counts.get(post_key, 0) + 1

        media_by_post: dict[str, list[dict[str, Any]]] = {}
        for item in media:
            media_by_post.setdefault(str(item.get("post_id", "")), []).append(item)

        for post in posts:
            post_id = str(post.get("id", ""))
            post["profile"] = profiles.get(str(post.get("user_id", "")), {})
            post["media_items"] = media_by_post.get(post_id, [])
            post["like_count"] = counts.get(post_id, 0)
            post["comment_count"] = comment_counts.get(post_id, 0)
            post["liked_by_me"] = post_id in mine_likes
            post["saved_by_me"] = post_id in saved_ids

            # Prepare display URLs for post images and videos.
            for item in post["media_items"]:
                storage_path = (
                    item.get("storage_path")
                    or item.get("path")
                    or item.get("media_url")
                    or item.get("url")
                )

                if not storage_path:
                    item["display_url"] = ""
                elif str(storage_path).startswith(("http://", "https://")):
                    item["display_url"] = str(storage_path)
                else:
                    try:
                        item["display_url"] = await self.api.signed_url(
                            "posts", str(storage_path)
                        )
                        log.warning(
                            "ANANA MEDIA URL: %s",
                            item["display_url"][:100]
                        )
                    except BackendError as exc:
                        log.exception("ANANA MEDIA ERROR: %s", exc)
                        item["display_url"] = ""                    

        return posts


    async def story(self, story_id: str) -> dict[str, Any] | None:
        rows = await self.api.select(
            "stories",
            filters={"id": f"eq.{story_id}"},
            limit=1,
        )

        if not rows:
            return None

        story = rows[0]

        profile_map = await self._profiles([
            str(story.get("user_id", ""))
        ])

        story["profile"] = profile_map.get(
            str(story.get("user_id", "")),
            {},
        )

        path = (
            story.get("storage_path")
            or story.get("media_path")
            or story.get("media_url")
        )

        if path:
            if str(path).startswith(("http://", "https://")):
                story["display_url"] = str(path)
            else:
                try:
                    story["display_url"] = await self.api.signed_url(
                        "stories",
                        str(path),
                    )
                except BackendError as exc:
                    log.exception("Story media URL failed: %s", exc)
                    story["display_url"] = ""
        else:
            story["display_url"] = ""

        audio_path = (
            story.get("audio_path")
            or story.get("audio_url")
        )

        if audio_path:
            if str(audio_path).startswith(("http://", "https://")):
                story["audio_url"] = str(audio_path)
            else:
                try:
                    story["audio_url"] = await self.api.signed_url(
                        "stories",
                        str(audio_path),
                    )
                except BackendError as exc:
                    log.warning("Story audio URL failed: %s", exc)
                    story["audio_url"] = ""
        else:
            story["audio_url"] = ""

        return story
             

    async def record_story_view(self, story_id: str, viewer_id: str):
        story_col = self._column("story_views", "story_id", "story_uuid")
        viewer_col = self._column("story_views", "viewer_id", "user_id")
        return await self.api.insert(
            "story_views",
            {story_col: story_id, viewer_col: viewer_id},
            returning=False,
        )

    async def story_viewers(self, story_id: str) -> list[dict[str, Any]]:
        story_col = self._column("story_views", "story_id", "story_uuid")
        viewer_col = self._column("story_views", "viewer_id", "user_id")
        views = await self.api.select(
            "story_views",
            filters={story_col: f"eq.{story_id}"},
            order="viewed_at.desc",
            limit=200,
        )
        profiles = await self._profiles([str(row.get(viewer_col, "")) for row in views])
        return [profiles.get(str(row.get(viewer_col, "")), {}) for row in views]

    async def delete_story(self, story: dict[str, Any]):
        story_id = str(story.get("id", ""))
        await self.api.delete("stories", {"id": f"eq.{story_id}"})

        for path in (story.get("storage_path"), story.get("audio_path")):
            if path:
                try:
                    await self.api.remove_storage_object("stories", str(path))
                except BackendError:
                    pass

    async def stories(
        self,
        limit: int = 40,
        viewer_id: str = "",
    ) -> list[dict[str, Any]]:

        now = datetime.now(timezone.utc).isoformat()

        rows = await self.api.select(
            "stories",
            filters={"expires_at": f"gt.{now}"},
            order="created_at.asc",
            limit=limit,
        )

        profiles = await self._profiles([
            str(row.get("user_id", ""))
            for row in rows
        ])

        story_ids = [
            str(row.get("id", ""))
            for row in rows
            if row.get("id")
        ]

        viewed_ids: set[str] = set()

        if story_ids and viewer_id:
            try:
                story_col = self._column(
                    "story_views",
                    "story_id",
                    "story_uuid",
                )

                viewer_col = self._column(
                    "story_views",
                    "viewer_id",
                    "user_id",
                )

                views = await self.api.select(
                    "story_views",
                    filters={
                        viewer_col: f"eq.{viewer_id}",
                        story_col: f"in.({','.join(story_ids)})",
                    },
                    limit=500,
                )

                viewed_ids = {
                    str(row.get(story_col, ""))
                    for row in views
                }

            except BackendError:
                viewed_ids = set()

        for story in rows:
            story["profile"] = profiles.get(
                str(story.get("user_id", "")),
                {},
            )

            story["viewed_by_me"] = (
                str(story.get("id", "")) in viewed_ids
            )

            path = (
                story.get("storage_path")
                or story.get("media_path")
                or story.get("media_url")
            )

            if path:
                if str(path).startswith(("http://", "https://")):
                    story["display_url"] = str(path)
                else:
                    try:
                        story["display_url"] = await self.api.signed_url(
                            "stories",
                            str(path),
                        )

                        log.warning(
                            "ANANA STORY MEDIA URL: %s",
                            story["display_url"][:100],
                        )

                    except BackendError as exc:
                        log.exception(
                            "ANANA STORY MEDIA ERROR: %s",
                            exc,
                        )
                        story["display_url"] = ""
            else:
                story["display_url"] = ""

            audio_path = (
                story.get("audio_path")
                or story.get("audio_url")
            )

            if audio_path:
                if str(audio_path).startswith(("http://", "https://")):
                    story["audio_url"] = str(audio_path)
                else:
                    try:
                        story["audio_url"] = await self.api.signed_url(
                            "stories",
                            str(audio_path),
                        )
                    except BackendError as exc:
                        log.warning(
                            "Story audio URL failed: %s",
                            exc,
                        )
                        story["audio_url"] = ""
            else:
                story["audio_url"] = ""

        return rows

    async def toggle_story_like(self, user_id: str, story_id: str) -> bool:
        found = await self.api.select(
            "story_likes",
            filters={
                "story_id": f"eq.{story_id}",
                "user_id": f"eq.{user_id}",
            },
            limit=1,
        )

        if found:
            await self.api.delete(
                "story_likes",
                {
                    "story_id": f"eq.{story_id}",
                    "user_id": f"eq.{user_id}",
                },
            )
            return False

        await self.api.insert(
            "story_likes",
            {
                "story_id": story_id,
                "user_id": user_id,
            },
            returning=False,
        )
        return True

    async def story_likes(
        self, story_id: str, user_id: str = ""
    ) -> dict[str, Any]:
        rows = await self.api.select(
            "story_likes",
            filters={"story_id": f"eq.{story_id}"},
            order="created_at.desc",
            limit=500,
        )

        profiles = await self._profiles([
            str(row.get("user_id", "")) for row in rows
        ])

        for row in rows:
            row["profile"] = profiles.get(
                str(row.get("user_id", "")), {}
            )

        return {
            "count": len(rows),
            "liked_by_me": any(
                str(row.get("user_id", "")) == user_id
                for row in rows
            ) if user_id else False,
            "users": rows,
        }

    async def story_replies(
        self, story_id: str
    ) -> list[dict[str, Any]]:
        rows = await self.api.select(
            "story_replies",
            filters={"story_id": f"eq.{story_id}"},
            order="created_at.asc",
            limit=200,
        )

        profiles = await self._profiles([
            str(row.get("user_id", "")) for row in rows
        ])

        for row in rows:
            row["profile"] = profiles.get(
                str(row.get("user_id", "")), {}
            )

        return rows

    async def add_story_reply(
        self, user_id: str, story_id: str, content: str
    ):
        content = content.strip()

        if not content:
            raise BackendError("Reply cannot be empty.")

        return await self.api.insert(
            "story_replies",
            {
                "story_id": story_id,
                "user_id": user_id,
                "content": content,
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
        )
                
        

    async def search_users(self, query: str) -> list[dict[str, Any]]:
        query = query.strip().lstrip("@").replace(",", "")
        if not query:
            return []

        username_response = await self.api.select(
            "profiles",
            filters={"username": f"ilike.*{query}*"},
            limit=20,
        )
        display_response = await self.api.select(
            "profiles",
            filters={"display_name": f"ilike.*{query}*"},
            limit=20,
        )

        by_id: dict[str, dict[str, Any]] = {}
        for row in rows_from_response(username_response) + rows_from_response(display_response):
            user_id = row.get("id")
            if user_id:
                by_id.setdefault(str(user_id), row)

        return list(by_id.values())[:25]

    async def _notify_post_owner(
        self,
        actor_id: str,
        post_id: str,
        notification_type: str,
    ):
        try:
            posts = await self.api.select(
                "posts",
                filters={"id": f"eq.{post_id}"},
                limit=1,
            )

            if not posts:
                return

            recipient_id = str(posts[0].get("user_id", ""))

            # Never notify a user about their own action.
            if not recipient_id or recipient_id == actor_id:
                return

            await self.api.insert(
                "notifications",
                {
                    "recipient_id": recipient_id,
                    "actor_id": actor_id,
                    "notification_type": notification_type,
                    "post_id": post_id,
                    "is_read": False,
                },
                returning=False,
            )

        except Exception:
            log.exception("Failed to create notification")
                    

    async def toggle_like(self, user_id: str, post_id: str) -> bool:
        found = await self.api.select(
            "likes",
            filters={
                "post_id": f"eq.{post_id}",
                "user_id": f"eq.{user_id}",
            },
            limit=1,
        )

        if found:
            await self.api.delete(
                "likes",
                {
                    "post_id": f"eq.{post_id}",
                    "user_id": f"eq.{user_id}",
                },
            )
            return False

        await self.api.insert(
            "likes",
            {
                "post_id": post_id,
                "user_id": user_id,
            },
            returning=False,
        )

        await self._notify_post_owner(
            user_id,
            post_id,
            "like",
        )

        return True
        
    async def delete_post(self, post_id: str):
        media = await self.api.select(
            "post_media",
            filters={"post_id": f"eq.{post_id}"},
            limit=100,
        )

        for table in ("likes", "comments", "saved_posts", "post_media"):
            try:
                await self.api.delete(table, {"post_id": f"eq.{post_id}"})
            except BackendError:
                pass

        for item in media:
            path = item.get("storage_path") or item.get("path")
            if path:
                try:
                    await self.api.remove_storage_object("posts", str(path))
                except BackendError:
                    pass

        await self.api.delete("posts", {"id": f"eq.{post_id}"})

    async def saved_posts(self, user_id: str) -> list[dict[str, Any]]:
        rows = await self.api.select(
            "saved_posts",
            filters={"user_id": f"eq.{user_id}"},
            order="created_at.desc",
            limit=100,
        )
        ids = [str(row.get("post_id", "")) for row in rows if row.get("post_id")]
        if not ids:
            return []

        posts = await self.api.select(
            "posts", filters={"id": f"in.({','.join(ids)})"}, limit=len(ids)
        )
        profiles = await self._profiles([str(row.get("user_id", "")) for row in posts])
        media = await self.api.select(
            "post_media", filters={"post_id": f"in.({','.join(ids)})"}, limit=400
        )

        by_post: dict[str, list[dict[str, Any]]] = {}
        for item in media:
            path = (
                item.get("storage_path")
                or item.get("path")
                or item.get("media_url")
                or item.get("url")
            )

            if path and str(path).startswith(("http://", "https://")):
                item["display_url"] = str(path)
            elif path:
                try:
                    item["display_url"] = await self.api.signed_url("posts", str(path))
                except BackendError as exc:
                    log.warning("Saved post media URL failed: %s", exc)
                    item["display_url"] = ""
            else:
                item["display_url"] = ""

            by_post.setdefault(str(item.get("post_id", "")), []).append(item)

        for post in posts:
            post["profile"] = profiles.get(str(post.get("user_id", "")), {})
            post["media_items"] = by_post.get(str(post.get("id", "")), [])
            post["saved_by_me"] = True

        return posts

    async def comments(self, post_id: str) -> list[dict[str, Any]]:
        rows = await self.api.select(
            "comments",
            filters={"post_id": f"eq.{post_id}"},
            order="created_at.asc",
            limit=100,
        )
        profiles = await self._profiles([str(row.get("user_id", "")) for row in rows])

        for row in rows:
            row["profile"] = profiles.get(str(row.get("user_id", "")), {})

        return rows

    async def delete_comment(self, comment_id: str):
        return await self.api.delete("comments", {"id": f"eq.{comment_id}"})

    async def add_comment(
        self,
        user_id: str,
        post_id: str,
        content: str,
    ):
        content = content.strip()

        if not content:
            raise BackendError("Comment cannot be empty.")

        result = await self.api.insert(
            "comments",
            {
                "post_id": post_id,
                "user_id": user_id,
                "content": content,
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
        )

        await self._notify_post_owner(
            user_id,
            post_id,
            "comment",
        )

        return result
        

    async def save_post(self, user_id: str, post_id: str, saved: bool):
        if saved:
            await self.api.delete(
                "saved_posts",
                {"user_id": f"eq.{user_id}", "post_id": f"eq.{post_id}"},
            )
        else:
            await self.api.insert(
                "saved_posts",
                {"user_id": user_id, "post_id": post_id},
                returning=False,
            )
        return not saved

    async def follow(self, user_id: str, target_id: str, private: bool = False) -> str:
        if user_id == target_id:
            raise BackendError("You can't follow your own account.")

        if private:
            requester = self._column(
                "follow_requests", "requester_id", "requester_user_id", "from_user_id"
            )
            target = self._column(
                "follow_requests", "target_id", "target_user_id", "recipient_id"
            )
            await self.api.insert(
                "follow_requests",
                {requester: user_id, target: target_id},
                returning=False,
            )
            return "requested"

        follower = self._column(
            "follows", "follower_id", "follower_user_id", "user_id"
        )
        following = self._column(
            "follows", "following_id", "following_user_id", "followed_id"
        )
        await self.api.insert(
            "follows",
            {follower: user_id, following: target_id},
            returning=False,
        )
        return "following"

    async def unfollow(self, user_id: str, target_id: str):
        follower = self._column(
            "follows", "follower_id", "follower_user_id", "user_id"
        )
        following = self._column(
            "follows", "following_id", "following_user_id", "followed_id"
        )
        return await self.api.delete(
            "follows",
            {follower: f"eq.{user_id}", following: f"eq.{target_id}"},
        )

    async def follow_request_action(self, requester_id: str, user_id: str, accept: bool):
        if accept:
            return await self.api.rpc(
                "accept_follow_request",
                {"p_requester_id": requester_id},
            )

        requester = self._column(
            "follow_requests", "requester_id", "requester_user_id", "from_user_id"
        )
        target = self._column(
            "follow_requests", "target_id", "target_user_id", "recipient_id"
        )
        return await self.api.delete(
            "follow_requests",
            {requester: f"eq.{requester_id}", target: f"eq.{user_id}"},
        )

    async def notifications(self, user_id: str) -> list[dict[str, Any]]:
        recipient = self._column(
            "notifications", "recipient_id", "user_id", "receiver_id"
        )
        actor_col = self._column(
            "notifications", "actor_id", "sender_id", "from_user_id"
        )
        rows = await self.api.select(
            "notifications",
            filters={recipient: f"eq.{user_id}"},
            order="created_at.desc",
            limit=60,
        )
        actors = await self._profiles([str(row.get(actor_col, "")) for row in rows])

        for row in rows:
            row["actor"] = actors.get(str(row.get(actor_col, "")), {})

        return rows

    async def mark_notifications_read(self, user_id: str):
        if not user_id:
            raise BackendError("User is not authenticated.")

        return await self.api.update(
            "notifications",
            {"is_read": True},
            {"recipient_id": f"eq.{user_id}"},
        )
        


    async def conversations(self, user_id: str) -> list[dict[str, Any]]:
        member_col = self._column(
            "conversation_members",
            "user_id",
            "member_id",
            "profile_id",
        )

        conversation_col = self._column(
            "conversation_members",
            "conversation_id",
            "conversation_uuid",
        )

        members = await self.api.select(
            "conversation_members",
            filters={member_col: f"eq.{user_id}"},
            limit=100,
        )

        conversation_ids = [
            str(row.get(conversation_col, ""))
            for row in members
            if row.get(conversation_col)
        ]

        if not conversation_ids:
            return []

        # Use an ordering column only if it exists.
        conversation_columns = self.api.schema.get(
            "conversations",
            set(),
        )

        order_column = next(
            (
                column
                for column in ("updated_at", "created_at")
                if column in conversation_columns
            ),
            None,
        )

        convs = await self.api.select(
            "conversations",
            filters={
                "id": f"in.({','.join(conversation_ids)})"
            },
            order=f"{order_column}.desc" if order_column else None,
            limit=100,
        )

        for conv in convs:
            conv_id = str(conv.get("id", ""))

            recent = await self.api.select(
                "messages",
                filters={
                    "conversation_id": f"eq.{conv_id}"
                },
                order="created_at.desc",
                limit=100,
            )

            conv["last_message"] = recent[0] if recent else {}
            conv["unread_count"] = sum(
                1
                for msg in recent
                if str(msg.get("sender_id", "")).strip() != str(user_id).strip()
                and msg.get("is_read") is False
            )

            participant_rows = await self.api.select(
                "conversation_members",
                filters={
                    conversation_col: f"eq.{conv_id}"
                },
                limit=20,
            )

            other_ids = [
                str(item.get(member_col, ""))
                for item in participant_rows
                if str(item.get(member_col, "")) != user_id
            ]

            conv["participants"] = await self._profiles(
                other_ids
            )

        return convs
            


    async def messages(self, conversation_id: str) -> list[dict[str, Any]]:
        return await self.api.select(
            "messages",
            filters={"conversation_id": f"eq.{conversation_id}"},
            order="created_at.asc",
            limit=200,
        )

    async def start_conversation(self, target_user_id: str) -> str:
        if not target_user_id:
            raise BackendError(
                "Select a valid user before starting a conversation."
            )

        response = await self.api.rpc(
            "create_direct_conversation",
            {"p_target_user_id": target_user_id},
        )
        conversation_id = id_from_response(
            response,
            "conversation_id",
            "conversation_uuid",
            "id",
            "create_direct_conversation",
            "result",
        )
        if not conversation_id:
            raise BackendError(
                "The database function did not return a conversation ID."
            )
        return conversation_id

    async def send_message(
        self,
        conversation_id: str,
        user_id: str,
        content: str,
    ):
        return await self.api.insert(
            "messages",
            {
                "conversation_id": conversation_id,
                "sender_id": user_id,
                "content": content.strip(),
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
        )

    async def mark_read(self, conversation_id: str):
        return await self.api.rpc(
            "mark_conversation_messages_read",
            {"p_conversation_id": conversation_id},
        )
                
        