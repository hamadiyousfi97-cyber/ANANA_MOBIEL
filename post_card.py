"""Feed post card with media and reusable action components."""

import flet as ft
import flet_video as fv
import theme
from components.avatar import Avatar
from components.post_actions import PostActions
from state import StateContext


@ft.component
def PostCard(post: dict):
    state = ft.use_context(StateContext)
    page = ft.context.page
    profile = post.get("profile", {})
    media_controls = []
    for media in post.get("media_items", []):
        url = media.get("display_url")
        if not url:
            continue
        if str(media.get("media_type", "image")).lower() == "video":
            media_controls.append(
                fv.Video(
                    playlist=[fv.VideoMedia(resource=url)],
                    height=theme.Metrics.FEED_MEDIA_HEIGHT,
                    autoplay=False,
                )
            )
        else:
            media_controls.append(
                ft.Image(
                    src=url,
                    height=theme.Metrics.FEED_MEDIA_HEIGHT,
                    fit=ft.BoxFit.COVER,
                    border_radius=theme.Radius.M,
                )
            )
    if not media_controls:
        media_controls.append(
            ft.Container(
                height=theme.Metrics.STORY_PREVIEW_HEIGHT // 2,
                padding=theme.Space.L,
                border_radius=theme.Radius.M,
                bgcolor=theme.Brand.CREAM,
                alignment=ft.Alignment.CENTER,
                content=ft.Text("Text post", color=theme.Brand.PURPLE, theme_style=theme.Text.TITLE),
            )
        )

    def open_author():
        if profile.get("id"):
            page.navigate(f"/profile/{profile['id']}")

    return ft.Container(
        padding=theme.Space.M,
        border_radius=theme.Radius.L,
        bgcolor=ft.Colors.SURFACE,
        border=ft.Border.all(theme.Metrics.BORDER, ft.Colors.OUTLINE),
        content=ft.Column(
            spacing=theme.Space.M,
            controls=[
                ft.Row(
                    spacing=theme.Space.M,
                    controls=[
                        ft.Container(content=Avatar(profile), on_click=open_author),
                        ft.Column(
                            tight=True,
                            spacing=0,
                            expand=True,
                            controls=[
                                ft.Text(
                                    profile.get("username") or "ANANA member",
                                    weight=ft.FontWeight.BOLD,
                                    on_tap=open_author,
                                ),
                                ft.Text(
                                    str(post.get("created_at", ""))[:16].replace("T", " "),
                                    theme_style=theme.Text.LABEL,
                                    color=ft.Colors.ON_SURFACE_VARIANT,
                                ),
                            ],
                        ),
                    ],
                ),
                ft.Text(post.get("caption", ""), selectable=True) if post.get("caption") else ft.Container(),
                *media_controls,
                PostActions(post),
            ],
        ),
    )
