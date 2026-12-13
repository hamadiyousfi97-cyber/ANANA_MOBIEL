"""Reusable profile image with an initials fallback."""

import flet as ft
import theme


@ft.component
def Avatar(profile: dict, size: int = theme.Metrics.AVATAR_SMALL):
    url = profile.get("avatar_url")
    if url:
        return ft.Image(
            src=url,
            width=size,
            height=size,
            fit=ft.BoxFit.COVER,
            border_radius=size // 2,
        )
    label = str(profile.get("display_name") or profile.get("username") or "A")[:1].upper()
    return ft.Container(
        width=size,
        height=size,
        border_radius=size // 2,
        bgcolor=theme.Brand.CREAM,
        alignment=ft.Alignment.CENTER,
        content=ft.Text(label, color=theme.Brand.PURPLE, weight=ft.FontWeight.BOLD),
    )
