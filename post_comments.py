"""Comments dialog for a feed post."""

import logging

import flet as ft
import theme
from components.avatar import Avatar
from components.feedback import show_message
from state import StateContext

log = logging.getLogger(f"app.{__name__}")


@ft.component
def PostComments(post_id: str, open: bool, on_close):
    state = ft.use_context(StateContext)
    comments, set_comments = ft.use_state([])
    draft, set_draft = ft.use_state("")

    async def load_comments():
        if open:
            try:
                set_comments(await state.load_comments(post_id))
            except Exception as exc:
                log.warning("comments load failed: %s", exc)
                show_message(str(exc), title="Comments unavailable")

    ft.use_effect(load_comments, [post_id, open])

    async def send_comment():
        text = draft.strip()
        if not text:
            return
        try:
            await state.add_comment(post_id, text)
            set_draft("")
            set_comments(await state.load_comments(post_id))
        except Exception as exc:
            show_message(str(exc), title="Comment not sent")

    async def delete_comment(comment_id: str):
        try:
            await state.delete_comment(comment_id)
            set_comments(await state.load_comments(post_id))
        except Exception as exc:
            show_message(str(exc), title="Could not delete comment")

    comment_controls = [
        ft.ListTile(
            leading=Avatar(item.get("profile", {}), theme.Metrics.AVATAR_SMALL),
            title=ft.Text(
                item.get("profile", {}).get("username") or "ANANA member",
                weight=ft.FontWeight.BOLD,
            ),
            subtitle=ft.Text(item.get("content", "")),
            trailing=ft.IconButton(
                icon=ft.Icons.DELETE_OUTLINE,
                tooltip="Delete my comment",
                visible=str(item.get("user_id", "")) == state.user_id,
                on_click=lambda e, comment_id=str(item.get("id", "")): delete_comment(comment_id),
            ),
        )
        for item in comments
    ]
    ft.use_dialog(
        ft.AlertDialog(
            modal=True,
            title=ft.Text("Comments"),
            content=ft.Container(
                width=440,
                content=ft.Column(
                    tight=True,
                    scroll=ft.ScrollMode.AUTO,
                    spacing=theme.Space.S,
                    controls=comment_controls or [
                        ft.Text(
                            "No comments yet. Start the conversation.",
                            color=ft.Colors.ON_SURFACE_VARIANT,
                        )
                    ],
                ),
            ),
            actions=[
                ft.TextField(
                    label="Write a comment",
                    value=draft,
                    on_change=lambda e: set_draft(e.control.value),
                    on_submit=send_comment,
                    expand=True,
                ),
                ft.IconButton(icon=ft.Icons.SEND, tooltip="Send comment", on_click=send_comment),
                ft.TextButton("Done", on_click=on_close),
            ],
            on_dismiss=on_close,
        ) if open else None
    )
    return ft.Container()
