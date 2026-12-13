"""Private saved-post collection."""

import flet as ft
import theme
from components.post_card import PostCard
from components.screen import Screen
from state import StateContext


@ft.component
def SavedPostsScreen():
    state = ft.use_context(StateContext)
    posts, set_posts = ft.use_state([])
    message, set_message = ft.use_state("")

    async def load():
        try:
            set_posts(await state.saved_posts())
        except Exception as exc:
            set_message(str(exc))

    ft.use_effect(load, [state.user_id])
    body = ft.Column(
        expand=True, scroll=ft.ScrollMode.AUTO, spacing=theme.Space.L,
        controls=[
            ft.Text("Only you can see your saved posts.", color=ft.Colors.ON_SURFACE_VARIANT),
            ft.Text(message, color=ft.Colors.ERROR) if message else ft.Container(),
            *( [PostCard(post, key=str(post.get("id"))) for post in posts]
               if posts else [ft.Text("No saved posts yet.", color=ft.Colors.ON_SURFACE_VARIANT)] ),
        ],
    )
    return Screen("Saved posts", body)
