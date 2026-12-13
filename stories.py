
"""Story creation, 24-hour viewer, audio playback and view recording."""

import mimetypes

import flet as ft
import flet_video as fv
import theme
from components.screen import Screen
from state import StateContext

MAX_BYTES = 20 * 1024 * 1024


@ft.component
def StoryCreateScreen():
    state = ft.use_context(StateContext)
    page = ft.context.page
    media, set_media = ft.use_state(None)
    audio, set_audio = ft.use_state(None)
    caption, set_caption = ft.use_state("")
    message, set_message = ft.use_state("")
    busy, set_busy = ft.use_state(False)

    async def choose_media(kind: str):
        try:
            items = await state.pick_media(kind)
            if items:
                if items[0].size and items[0].size > MAX_BYTES:
                    set_message("Choose media smaller than 20 MB.")
                else:
                    set_media(items[0])
                    set_message("")
        except Exception as exc:
            set_message(str(exc))

    async def choose_audio():
        try:
            items = await state.pick_media("audio")
            if items:
                if items[0].size and items[0].size > MAX_BYTES:
                    set_message("Choose audio smaller than 20 MB.")
                else:
                    set_audio(items[0])
                    set_message("")
        except Exception as exc:
            set_message(str(exc))

    async def preview_audio():
        if audio and audio.bytes:
            try:
                await state.play_audio(audio.bytes)
            except Exception as exc:
                set_message(f"Audio preview failed: {exc}")

    async def publish():
        if not media:
            set_message("Choose a photo or video for your story.")
            return

        set_busy(True)
        set_message("Publishing story…")

        try:
            await state.publish_story(caption, media, audio)
            await state.pause_audio()
            page.navigate("/")
        except Exception as exc:
            set_message(str(exc))
        finally:
            set_busy(False)

    preview = ft.Container(
        height=280,
        border_radius=theme.Radius.L,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        bgcolor=theme.Brand.CREAM,
        alignment=ft.Alignment.CENTER,
        content=(
            ft.Image(
                src=media.bytes,
                fit=ft.BoxFit.CONTAIN,
                height=280,
            )
            if media
            and media.bytes
            and mimetypes.guess_type(media.name)[0]
            and mimetypes.guess_type(media.name)[0].startswith("image/")
            else ft.Column(
                tight=True,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(
                        ft.Icons.VIDEO_FILE,
                        size=42,
                        color=theme.Brand.PURPLE,
                    ),
                    ft.Text(media.name if media else "Your story preview"),
                ],
            )
        ),
    )

    return Screen(
        "New story",
        ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=theme.Space.L,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[
                ft.Text(
                    "Stories disappear after 24 hours.",
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
                preview,
                ft.Row(
                    wrap=True,
                    spacing=theme.Space.S,
                    controls=[
                        ft.OutlinedButton(
                            "Choose photo",
                            icon=ft.Icons.IMAGE,
                            on_click=lambda: choose_media("image"),
                        ),
                        ft.OutlinedButton(
                            "Choose video",
                            icon=ft.Icons.VIDEO_FILE,
                            on_click=lambda: choose_media("video"),
                        ),
                    ],
                ),
                ft.TextField(
                    label="Add a caption",
                    value=caption,
                    on_change=lambda e: set_caption(e.control.value),
                ),
                ft.Row(
                    wrap=True,
                    spacing=theme.Space.S,
                    controls=[
                        ft.OutlinedButton(
                            "Attach your audio",
                            icon=ft.Icons.AUDIO_FILE,
                            on_click=choose_audio,
                        ),
                        ft.OutlinedButton(
                            "Preview audio",
                            icon=ft.Icons.PLAY_ARROW,
                            disabled=not audio,
                            on_click=preview_audio,
                        ),
                        ft.Text(
                            audio.name if audio else "No audio selected",
                            size=12,
                            color=ft.Colors.ON_SURFACE_VARIANT,
                        ),
                    ],
                ),
                ft.Text(
                    "Audio is uploaded from your device; ANANA has no music library.",
                    size=12,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
                ft.Text(
                    message,
                    color=(
                        ft.Colors.ERROR
                        if message and "Publishing" not in message
                        else ft.Colors.ON_SURFACE_VARIANT
                    ),
                ),
                ft.FilledButton(
                    "Publish story",
                    icon=ft.Icons.ADD,
                    disabled=busy,
                    on_click=publish,
                ),
            ],
        ),
    )


@ft.component
def StoryViewerScreen():
    state = ft.use_context(StateContext)
    page = ft.context.page
    story_id = ft.use_route_params().get("id", "")

    story, set_story = ft.use_state(None)
    viewers, set_viewers = ft.use_state([])
    message, set_message = ft.use_state("")
    likes, set_likes = ft.use_state(0)
    liked, set_liked = ft.use_state(False)
    replies, set_replies = ft.use_state([])
    reply_text, set_reply_text = ft.use_state("")
    busy, set_busy = ft.use_state(False)

    async def load():
        try:
            loaded = await state.load_story(story_id)
            set_story(loaded)

            if loaded:
                like_data = await state.load_story_likes(story_id)
                set_likes(like_data.get("count", 0))
                set_liked(like_data.get("liked_by_me", False))

                loaded_replies = await state.load_story_replies(story_id)
                set_replies(loaded_replies)

                if str(loaded.get("user_id")) == state.user_id:
                    set_viewers(await state.story_viewers(story_id))

        except Exception as exc:
            set_message(str(exc))

    ft.use_effect(load, [story_id])

    async def toggle_like():
        try:
            result = await state.toggle_story_like(story_id)
            set_liked(result)

            data = await state.load_story_likes(story_id)
            set_likes(data.get("count", 0))

        except Exception as exc:
            set_message(str(exc))

    async def send_reply():
        content = reply_text.strip()

        if not content or busy:
            return

        set_busy(True)

        try:
            await state.add_story_reply(story_id, content)
            loaded_replies = await state.load_story_replies(story_id)
            set_replies(loaded_replies)
            set_reply_text("")
            set_message("Reply sent successfully.")

        except Exception as exc:
            set_message(str(exc))

        finally:
            set_busy(False)

    async def play_audio():
        if story and story.get("audio_url"):
            try:
                await state.play_audio(story["audio_url"])
            except Exception as exc:
                set_message(str(exc))

    async def remove_story():
        try:
            await state.delete_story(story)
            await state.pause_audio()
            page.navigate("/")
        except Exception as exc:
            set_message(str(exc))

    if not story:
        body = ft.Container(
            expand=True,
            alignment=ft.Alignment.CENTER,
            content=ft.Column(
                tight=True,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    (
                        ft.ProgressRing()
                        if not message
                        else ft.Icon(
                            ft.Icons.ERROR_OUTLINE,
                            color=ft.Colors.ERROR,
                        )
                    ),
                    ft.Text(
                        message or "Loading story…",
                        color=ft.Colors.ON_SURFACE_VARIANT,
                    ),
                    ft.TextButton(
                        "Back",
                        on_click=lambda: page.navigate("/"),
                    ),
                ],
            ),
        )

        return Screen("Story", body, modal=True)

    media_url = story.get("display_url", "")
    is_video = str(story.get("media_type", "")).lower() == "video"

    media_control = (
        fv.Video(
            playlist=[fv.VideoMedia(resource=media_url)],
            autoplay=True,
            expand=True,
        )
        if is_video and media_url
        else ft.Image(
            src=media_url,
            fit=ft.BoxFit.CONTAIN,
            height=360,
        )
        if media_url
        else ft.Text("Story media could not be loaded.")
    )

    owner = str(story.get("user_id", "")) == state.user_id
    story_rows = state.stories
    story_ids = [str(row.get("id", "")) for row in story_rows]

    try:
        story_index = story_ids.index(story_id)
    except ValueError:
        story_index = -1

    def move_story(step: int):
        target = story_index + step

        if 0 <= target < len(story_rows):
            page.navigate(f"/story/{story_ids[target]}")

    body = ft.Container(
        expand=True,
        alignment=ft.Alignment.CENTER,
        padding=theme.Space.M,
        content=ft.Column(
            expand=True,
            spacing=theme.Space.M,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            scroll=ft.ScrollMode.AUTO,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text(
                            story.get("profile", {}).get("username") or "Story",
                            weight=ft.FontWeight.BOLD,
                        ),
                        ft.IconButton(
                            icon=ft.Icons.CLOSE,
                            tooltip="Close story",
                            on_click=lambda: page.navigate("/"),
                        ),
                    ],
                ),

                # Story media: fixed height so controls below remain visible.
                ft.Row(
                    height=360,
                    spacing=0,
                    controls=[
                        ft.IconButton(
                            icon=ft.Icons.CHEVRON_LEFT,
                            tooltip="Previous story",
                            disabled=story_index <= 0,
                            on_click=lambda: move_story(-1),
                        ),
                        ft.Container(
                            height=360,
                            expand=True,
                            border_radius=theme.Radius.L,
                            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                            bgcolor=ft.Colors.BLACK,
                            alignment=ft.Alignment.CENTER,
                            content=media_control,
                        ),
                        ft.IconButton(
                            icon=ft.Icons.CHEVRON_RIGHT,
                            tooltip="Next story",
                            disabled=(
                                story_index < 0
                                or story_index >= len(story_rows) - 1
                            ),
                            on_click=lambda: move_story(1),
                        ),
                    ],
                ),

                ft.Text(
                    story.get("caption", ""),
                    text_align=ft.TextAlign.CENTER,
                ),

                # Like and audio controls.
                ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    controls=[
                        ft.IconButton(
                            icon=(
                                ft.Icons.FAVORITE
                                if liked
                                else ft.Icons.FAVORITE_BORDER
                            ),
                            icon_color=(
                                ft.Colors.RED if liked else None
                            ),
                            tooltip="Like story",
                            on_click=toggle_like,
                        ),
                        ft.Text(f"{likes} Likes"),
                        ft.IconButton(
                            icon=ft.Icons.PLAY_ARROW,
                            tooltip="Play attached audio",
                            disabled=not story.get("audio_url"),
                            on_click=play_audio,
                        ),
                        ft.IconButton(
                            icon=ft.Icons.DELETE_OUTLINE,
                            tooltip="Delete my story",
                            visible=owner,
                            on_click=remove_story,
                        ),
                    ],
                ),

                ft.Divider(),

                ft.Text(
                    "Replies",
                    weight=ft.FontWeight.BOLD,
                    size=16,
                ),

                ft.Column(
                    spacing=8,
                    controls=[
                        ft.Container(
                            padding=10,
                            border_radius=theme.Radius.M,
                            bgcolor=ft.Colors.SURFACE_CONTAINER,
                            content=ft.Column(
                                tight=True,
                                spacing=3,
                                controls=[
                                    ft.Text(
                                        row.get("profile", {}).get("username") or "User",
                                        weight=ft.FontWeight.BOLD,
                                        size=12,
                                    ),
                                    ft.Text(row.get("content", "")),
                                ],
                            ),
                        )
                        for row in replies
                    ],
                ),

                # Reply input and send button.
                ft.Row(
                    controls=[
                        ft.TextField(
                            expand=True,
                            label="Write a reply...",
                            value=reply_text,
                            on_change=lambda e: set_reply_text(
                                e.control.value
                            ),
                        ),
                        ft.IconButton(
                            icon=ft.Icons.SEND,
                            tooltip="Send reply",
                            disabled=busy,
                            on_click=send_reply,
                        ),
                    ],
                ),

                ft.Text(
                    message,
                    color=(
                        ft.Colors.ERROR
                        if message and "successfully" not in message
                        else ft.Colors.ON_SURFACE_VARIANT
                    ),
                    size=12,
                ),

                ft.Text(
                    (
                        f"{len(viewers)} views"
                        if owner
                        else "Expires 24 hours after publishing"
                    ),
                    size=12,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),

                ft.Text(
                    ", ".join(
                        str(person.get("username", ""))
                        for person in viewers
                        if person.get("username")
                    ) if owner else "",
                    size=12,
                ),
            ],
        ),
    )

    return Screen("Story", body, modal=True)
    