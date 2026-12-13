
"""Post composer with phone/browser file picking and upload progress."""

import flet as ft
import theme

from components.screen import Screen, PrimaryAction
from services.backend import BackendError
from state import StateContext


MAX_MEDIA_BYTES = 20 * 1024 * 1024


def _preview_file(file):
    if not file.bytes:
        return ft.Text(file.name)

    if file.name.lower().endswith(
        (".png", ".jpg", ".jpeg", ".webp", ".gif")
    ):
        return ft.Image(
            src=file.bytes,
            height=210,
            fit=ft.BoxFit.CONTAIN,
            border_radius=theme.Radius.M,
        )

    return ft.Container(
        height=72,
        padding=theme.Space.M,
        border_radius=theme.Radius.M,
        bgcolor=theme.Brand.CREAM,
        content=ft.Row(
            controls=[
                ft.Icon(
                    ft.Icons.VIDEO_FILE,
                    color=theme.Brand.PURPLE,
                ),
                ft.Text(file.name, expand=True),
            ]
        ),
    )


@ft.component
def CreatePostScreen():
    state = ft.use_context(StateContext)
    page = ft.context.page

    caption, set_caption = ft.use_state("")
    visibility, set_visibility = ft.use_state("public")
    files, set_files = ft.use_state([])
    message, set_message = ft.use_state("")
    busy, set_busy = ft.use_state(False)

    async def choose(kind: str):
        try:
            picked = await state.pick_media(
                kind,
                multiple=True,
            )

            if not picked:
                return

            oversized = [
                item.name
                for item in picked
                if item.size and item.size > MAX_MEDIA_BYTES
            ]

            if oversized:
                set_message(
                    "Each photo/video must be 20 MB or smaller: "
                    + ", ".join(oversized)
                )
                return

            set_files(
                lambda previous: (previous + picked)[:10]
            )
            set_message("")

        except Exception as exc:
            set_message(str(exc))

    async def publish():
        if busy:
            return

        if not caption.strip() and not files:
            set_message(
                "Add a caption or attach at least one photo or video."
            )
            return

        set_busy(True)
        set_message("Uploading your post…")

        try:
            await state.publish_post(
                caption,
                visibility,
                files,
            )
            page.navigate("/")

        except Exception as exc:
            set_message(str(exc))

        finally:
            set_busy(False)

    previews = [
        ft.Container(
            padding=theme.Space.S,
            border_radius=theme.Radius.M,
            border=ft.Border.all(
                1,
                ft.Colors.OUTLINE,
            ),
            content=ft.Column(
                tight=True,
                spacing=theme.Space.S,
                controls=[
                    _preview_file(item),
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.Text(
                                item.name,
                                size=12,
                                expand=True,
                                max_lines=1,
                                overflow=ft.TextOverflow.ELLIPSIS,
                            ),
                            ft.IconButton(
                                icon=ft.Icons.CLOSE,
                                tooltip="Remove",
                                on_click=lambda e, item=item: set_files(
                                    lambda old: [
                                        x for x in old
                                        if x is not item
                                    ]
                                ),
                            ),
                        ],
                    ),
                ],
            ),
        )
        for item in files
    ]

    body = ft.Column(
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=theme.Space.L,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        controls=[
            ft.Text(
                "Share a moment",
                theme_style=theme.Text.TITLE,
            ),

            ft.TextField(
                label="Write a caption",
                value=caption,
                multiline=True,
                min_lines=3,
                max_lines=7,
                on_change=lambda e: set_caption(
                    e.control.value
                ),
            ),

            ft.Text(
                "Add media",
                theme_style=theme.Text.TITLE,
            ),

            ft.Row(
                wrap=True,
                spacing=theme.Space.S,
                controls=[
                    ft.OutlinedButton(
                        "Photos",
                        icon=ft.Icons.IMAGE,
                        on_click=lambda: choose("image"),
                    ),
                    ft.OutlinedButton(
                        "Videos",
                        icon=ft.Icons.VIDEO_FILE,
                        on_click=lambda: choose("video"),
                    ),
                ],
            ),

            *previews,

            ft.Dropdown(
                label="Visibility",
                value=visibility,
                options=[
                    ft.DropdownOption(
                        key="public",
                        text="public",
                    ),
                    ft.DropdownOption(
                        key="followers",
                        text="followers",
                    ),
                ],
                on_select=lambda e: set_visibility(
                    e.control.value
                ),
            ),

            ft.Text(
                "Public posts follow the existing database visibility policies.",
                size=12,
                color=ft.Colors.ON_SURFACE_VARIANT,
            ),

            ft.Text(
                message,
                color=(
                    ft.Colors.ERROR
                    if message and "Uploading" not in message
                    else ft.Colors.ON_SURFACE_VARIANT
                ),
            ),

            ft.Container(height=theme.Space.XL),
        ],
    )

    return Screen(
        "Create post",
        body,
        tab="/create",
        primary=PrimaryAction(
            label="Publish post",
            icon=ft.Icons.PUBLISH,
            on_click=publish,
        ),
    )
    