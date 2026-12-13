"""Search people and browse posts visible under existing RLS policies."""

import logging

import flet as ft
import theme
from components.post_card import PostCard
from components.screen import Screen
from services.response_shapes import rows_from_response
from state import StateContext

log = logging.getLogger(f"app.{__name__}")


@ft.component
def _UserResult(profile: dict):
    page = ft.context.page
    profile_rows = rows_from_response(profile)
    profile = profile_rows[0] if profile_rows else {}
    profile_id = str(profile.get("id") or "").strip()
    avatar = profile.get("avatar_url")
    leading = ft.Image(src=avatar, width=44, height=44, fit=ft.BoxFit.COVER, border_radius=22) if avatar else ft.Container(
        width=44, height=44, border_radius=22, bgcolor=theme.Brand.CREAM,
        alignment=ft.Alignment.CENTER,
        content=ft.Text(str(profile.get("username", "A"))[:1].upper(), color=theme.Brand.PURPLE),
    )
    return ft.ListTile(
        leading=leading,
        title=ft.Text(profile.get("display_name") or profile.get("username") or "ANANA member"),
        subtitle=ft.Text("@" + str(profile.get("username", ""))),
        trailing=ft.Icon(ft.Icons.ARROW_FORWARD_IOS, size=16),
        on_click=(lambda e, user_id=profile_id: page.navigate(f"/profile/{user_id}")) if profile_id else None,
    )


@ft.component
def ExploreScreen():
    state = ft.use_context(StateContext)
    query, set_query = ft.use_state("")
    results, set_results = ft.use_state([])
    posts, set_posts = ft.use_state([])
    busy, set_busy = ft.use_state(False)
    message, set_message = ft.use_state("")

    async def load_discover():
        try:
            set_posts(await state.load_discover())
        except Exception as exc:
            set_message(str(exc))

    ft.use_effect(load_discover, [state.user_id])

    async def search():
        if not query.strip():
            set_results([])
            return
        set_busy(True)
        set_message("")
        try:
            set_results(rows_from_response(await state.search_users(query)))
        except Exception as exc:
            set_message(str(exc))
        finally:
            set_busy(False)

    if not state.user:
        from views.auth import WelcomeScreen
        return WelcomeScreen()

    result_rows = rows_from_response(results)
    user_content = (
        ft.Column(spacing=0, controls=[_UserResult(row, key=str(row.get("id") or index)) for index, row in enumerate(result_rows)])
        if result_rows else ft.Text("Search usernames or display names to find people.", color=ft.Colors.ON_SURFACE_VARIANT)
    )
    body = ft.Column(
        expand=True, scroll=ft.ScrollMode.AUTO, spacing=theme.Space.L,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        controls=[
            ft.Text("Find your next connection", theme_style=theme.Text.TITLE),
            ft.Row(controls=[
                ft.TextField(label="Search people", value=query, prefix_icon=ft.Icons.SEARCH,
                             on_change=lambda e: set_query(e.control.value), on_submit=lambda e: search(), expand=True),
                ft.IconButton(icon=ft.Icons.SEARCH, tooltip="Search", on_click=search),
            ]),
            ft.ProgressBar() if busy else ft.Container(),
            ft.Text(message, color=ft.Colors.ERROR) if message else ft.Container(),
            user_content,
            ft.Divider(),
            ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
                ft.Text("Discover posts", theme_style=theme.Text.TITLE),
                ft.IconButton(icon=ft.Icons.REFRESH, tooltip="Refresh", on_click=load_discover),
            ]),
            *([PostCard(post, key=str(post.get("id"))) for post in posts] if posts else [ft.Text("No public posts are available yet.", color=ft.Colors.ON_SURFACE_VARIANT)]),
        ],
    )
    return Screen("Explore", body, tab="/explore")
