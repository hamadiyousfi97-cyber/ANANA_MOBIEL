
"""Home feed and active stories rail."""

import logging

import flet as ft
import theme
from components.avatar import Avatar
from components.post_card import PostCard
from components.screen import Screen
from components.states import EmptyState, LoadingState
from state import StateContext

log = logging.getLogger(f"app.{__name__}")


@ft.component
def _StoryBubble(story: dict):
    profile = story.get("profile", {})
    page = ft.context.page
    label = str(profile.get("username") or "Story")

    return ft.Container(
        width=theme.Metrics.STORY_TILE_WIDTH,
        on_click=lambda: page.navigate(f"/story/{story.get('id')}"),
        content=ft.Column(
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=theme.Space.XS,
            controls=[
                ft.Container(
                    padding=theme.Space.XS,
                    border=ft.Border.all(
                        theme.Metrics.STORY_RING_WIDTH,
                        (
                            ft.Colors.ON_SURFACE_VARIANT
                            if story.get("viewed_by_me")
                            else theme.Brand.GOLD
                        ),
                    ),
                    border_radius=theme.Metrics.STORY_RING_RADIUS,
                    content=Avatar(
                        profile,
                        theme.Metrics.AVATAR_MEDIUM,
                    ),
                ),
                ft.Text(
                    label[:11],
                    theme_style=theme.Text.LABEL,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ],
        ),
    )


@ft.component
def HomeScreen():
    state = ft.use_context(StateContext)
    page = ft.context.page

    async def load_authenticated_feed():
        if state.user_id and state.backend.configured:
            await state.load_feed()

    ft.use_effect(
        load_authenticated_feed,
        [state.user_id],
    )

    # Wait until Supabase finishes restoring the saved session.
    if state.auth_loading:
        return Screen(
            "ANANA",
            ft.Container(
                expand=True,
                alignment=ft.Alignment.CENTER,
                content=ft.Column(
                    tight=True,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=theme.Space.M,
                    controls=[
                        ft.ProgressRing(),
                        ft.Text("Restoring your account..."),
                    ],
                ),
            ),
        )

    # Show Welcome only when there is no authenticated user.
    if not state.user:
        from views.auth import WelcomeScreen
        return WelcomeScreen()

    def go_notifications():
        page.navigate("/notifications")

    def go_messages():
        page.navigate("/messages")

    story_controls = [
        ft.Container(
            width=theme.Metrics.STORY_TILE_WIDTH,
            on_click=lambda: page.navigate("/stories/new"),
            content=ft.Column(
                tight=True,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=theme.Space.XS,
                controls=[
                    ft.Container(
                        width=theme.Metrics.STORY_BUTTON_SIZE,
                        height=theme.Metrics.STORY_BUTTON_SIZE,
                        border_radius=(
                            theme.Metrics.STORY_BUTTON_SIZE // 2
                        ),
                        bgcolor=theme.Brand.CREAM,
                        alignment=ft.Alignment.CENTER,
                        content=ft.Icon(
                            ft.Icons.ADD,
                            color=theme.Brand.PURPLE,
                        ),
                    ),
                    ft.Text(
                        "Your story",
                        theme_style=theme.Text.LABEL,
                    ),
                ],
            ),
        )
    ] + [
        _StoryBubble(item, key=str(item.get("id")))
        for item in state.stories
    ]

    if state.data_status == "loading":
        feed_body = LoadingState()

    elif state.data_status not in ("ready", "idle"):
        feed_body = ft.Container(
            padding=theme.Space.L,
            content=ft.Column(
                tight=True,
                spacing=theme.Space.M,
                controls=[
                    ft.Text(
                        "Feed unavailable",
                        theme_style=theme.Text.TITLE,
                    ),
                    ft.Text(
                        state.data_status,
                        color=ft.Colors.ERROR,
                    ),
                    ft.OutlinedButton(
                        "Try again",
                        icon=ft.Icons.REFRESH,
                        on_click=state.load_feed,
                    ),
                ],
            ),
        )

    elif not state.feed:
        feed_body = EmptyState(
            ft.Icons.DYNAMIC_FEED,
            "Your feed is quiet",
            "Follow people or explore public posts to find your first moments.",
        )

    else:
        feed_body = ft.Column(
            spacing=theme.Space.L,
            controls=[
                PostCard(
                    item,
                    key=str(item.get("id")),
                )
                for item in state.feed
            ],
        )

    body = ft.Column(
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=theme.Space.L,
        controls=[
            ft.Row(
                alignment=ft.MainAxisAlignment.END,
                controls=[
                    ft.Row(
                        spacing=0,
                        controls=[
                            ft.IconButton(
                                icon=ft.Icons.NOTIFICATIONS_OUTLINED,
                                tooltip="Notifications",
                                on_click=go_notifications,
                            ),
                            ft.IconButton(
                                icon=ft.Icons.CHAT_BUBBLE_OUTLINE,
                                tooltip="Messages",
                                on_click=go_messages,
                            ),
                        ],
                    ),
                ],
            ),
            ft.Text(
                "Stories",
                theme_style=theme.Text.TITLE,
            ),
            ft.Row(
                scroll=ft.ScrollMode.AUTO,
                spacing=theme.Space.S,
                controls=story_controls,
            ),
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                controls=[
                    ft.Text(
                        "Your feed",
                        theme_style=theme.Text.TITLE,
                    ),
                    ft.IconButton(
                        icon=ft.Icons.REFRESH,
                        tooltip="Refresh feed",
                        on_click=state.load_feed,
                    ),
                ],
            ),
            feed_body,
            ft.Container(height=theme.Space.L),
        ],
    )

    return Screen(
        "Home",
        body,
        tab="/",
    )
    