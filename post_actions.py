"""Like, save, comment and owner-only delete actions for a post."""

import flet as ft
import theme
from components.feedback import show_message
from components.post_comments import PostComments
from state import StateContext


@ft.component
def PostActions(post: dict):
    state = ft.use_context(StateContext)
    page = ft.context.page
    post_id = str(post.get("id", ""))
    liked, set_liked = ft.use_state(bool(post.get("liked_by_me")))
    saved, set_saved = ft.use_state(bool(post.get("saved_by_me")))
    count, set_count = ft.use_state(int(post.get("like_count", 0)))
    comments_open, set_comments_open = ft.use_state(False)
    confirm_delete, set_confirm_delete = ft.use_state(False)
    owned = str(post.get("user_id", "")) == state.user_id

    async def toggle_like():
        try:
            result = await state.toggle_like(post_id)
            set_liked(result)
            set_count(lambda previous: max(0, previous + (1 if result else -1)))
        except Exception as exc:
            show_message(str(exc), title="Like not updated")

    async def toggle_save():
        try:
            result = await state.toggle_saved(post_id, saved)
            set_saved(result)
            show_message("Post saved" if result else "Removed from saved posts")
        except Exception as exc:
            show_message(str(exc), title="Save not updated")

    async def delete_post():
        try:
            await state.delete_post(post_id)
            set_confirm_delete(False)
            page.navigate("/")
        except Exception as exc:
            show_message(str(exc), title="Post not deleted")

    ft.use_dialog(
        ft.AlertDialog(
            modal=True,
            title=ft.Text("Delete this post?"),
            content=ft.Text("Your post and attached media will be removed."),
            actions=[
                ft.TextButton("Cancel", on_click=lambda: set_confirm_delete(False)),
                ft.FilledButton("Delete post", icon=ft.Icons.DELETE_OUTLINE, on_click=delete_post),
            ],
            on_dismiss=lambda: set_confirm_delete(False),
        ) if confirm_delete else None
    )

    return ft.Column(
        spacing=0,
        controls=[
            ft.Row(
                spacing=theme.Space.S,
                controls=[
                    ft.IconButton(
                        icon=ft.Icons.FAVORITE if liked else ft.Icons.FAVORITE_BORDER,
                        icon_color=theme.Brand.PURPLE if liked else None,
                        tooltip="Unlike" if liked else "Like",
                        on_click=toggle_like,
                    ),
                    ft.Text(str(count), color=ft.Colors.ON_SURFACE_VARIANT),
                    ft.IconButton(
                        icon=ft.Icons.CHAT_BUBBLE_OUTLINE,
                        tooltip="Comments",
                        on_click=lambda: set_comments_open(True),
                    ),
                    ft.Text(str(post.get("comment_count", 0)), color=ft.Colors.ON_SURFACE_VARIANT),
                    ft.Container(expand=True),
                    ft.IconButton(
                        icon=ft.Icons.BOOKMARK if saved else ft.Icons.BOOKMARK_BORDER,
                        tooltip="Remove saved post" if saved else "Save post",
                        on_click=toggle_save,
                    ),
                    ft.IconButton(
                        icon=ft.Icons.DELETE_OUTLINE,
                        tooltip="Delete my post",
                        visible=owned,
                        on_click=lambda: set_confirm_delete(True),
                    ),
                ],
            ),
            PostComments(post_id, comments_open, lambda: set_comments_open(False)),
        ],
    )
