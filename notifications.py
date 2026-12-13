"""Recipient-scoped notification inbox and private follow-request actions."""

import logging

import flet as ft
import theme
from components.avatar import Avatar
from components.screen import Screen
from state import StateContext

log = logging.getLogger(f"app.{__name__}")


def _label(row: dict) -> str:
    kind = str(row.get("notification_type") or row.get("type") or row.get("kind") or "activity").replace("_", " ").lower()
    actor = row.get("actor", {}).get("username") or "Someone"
    if "follow_request" in kind or "request" in kind:
        return f"@{actor} requested to follow you"
    if "follow" in kind:
        return f"@{actor} started following you"
    if "like" in kind:
        return f"@{actor} liked your post"
    if "comment" in kind:
        return f"@{actor} commented on your post"
    return f"@{actor} · {kind}"


@ft.component
def NotificationsScreen():
    state = ft.use_context(StateContext)
    rows, set_rows = ft.use_state([])
    requests, set_requests = ft.use_state([])
    message, set_message = ft.use_state("")
    busy, set_busy = ft.use_state(False)

    async def load():
        set_busy(True)
        try:
            set_rows(await state.load_notifications())
            try:
                set_requests(await state.pending_follow_requests())
            except Exception as exc:
                log.info("pending follow requests unavailable: %s", exc)
                set_requests([])
            set_message("")
        except Exception as exc:
            set_message(str(exc))
        finally:
            set_busy(False)

    ft.use_effect(load, [state.user_id])

    async def mark_all():
        try:
            await state.mark_notifications_read()
            await load()
        except Exception as exc:
            set_message(str(exc))

    async def handle_request(row: dict, accept: bool):
        actor_id = str(row.get("requester_id") or row.get("actor_id") or row.get("sender_id") or row.get("from_user_id") or "")
        try:
            await state.follow_request_action(actor_id, accept)
            await load()
        except Exception as exc:
            set_message(str(exc))

    if not state.user:
        from views.auth import WelcomeScreen
        return WelcomeScreen()

    request_tiles = [
        ft.ListTile(
            leading=Avatar(row.get("requester", {}), theme.Metrics.AVATAR_SMALL),
            title=ft.Text("@" + str(row.get("requester", {}).get("username") or "Someone")),
            subtitle=ft.Text("wants to follow you"),
            trailing=ft.Row(
                tight=True,
                spacing=0,
                controls=[
                    ft.IconButton(
                        icon=ft.Icons.CHECK,
                        tooltip="Accept request",
                        on_click=lambda e, item=row: handle_request(item, True),
                    ),
                    ft.IconButton(
                        icon=ft.Icons.CLOSE,
                        tooltip="Reject request",
                        on_click=lambda e, item=row: handle_request(item, False),
                    ),
                ],
            ),
        )
        for row in requests
    ]

    tiles = []
    for row in rows:
        kind = str(row.get("notification_type") or row.get("type") or "").lower()
        is_request = "request" in kind
        is_unread = not bool(row.get("is_read") or row.get("read_at"))
        actor = row.get("actor", {})
        leading = Avatar(actor, theme.Metrics.AVATAR_NOTIFICATION)
        actions = ft.Row(spacing=0, controls=[
            ft.IconButton(icon=ft.Icons.CHECK, tooltip="Accept request", on_click=lambda e, item=row: handle_request(item, True)),
            ft.IconButton(icon=ft.Icons.CLOSE, tooltip="Reject request", on_click=lambda e, item=row: handle_request(item, False)),
        ]) if is_request else ft.Container(
            width=theme.Metrics.NOTIFICATION_DOT_SIZE,
            height=theme.Metrics.NOTIFICATION_DOT_SIZE,
            border_radius=theme.Metrics.NOTIFICATION_DOT_SIZE // 2,
            bgcolor=theme.Brand.GOLD if is_unread else ft.Colors.TRANSPARENT,
        )
        tiles.append(ft.ListTile(
            leading=leading,
            title=ft.Text(_label(row), weight=ft.FontWeight.BOLD if is_unread else ft.FontWeight.NORMAL),
            subtitle=ft.Text(str(row.get("created_at", ""))[:16].replace("T", " ")),
            trailing=actions,
        ))

    body = ft.Column(
        expand=True, scroll=ft.ScrollMode.AUTO, spacing=theme.Space.M,
        controls=[
            ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
                ft.Text("Your activity", theme_style=theme.Text.TITLE),
                ft.TextButton("Mark all read", on_click=mark_all),
            ]),
            ft.Text(message, color=ft.Colors.ERROR) if message else ft.Container(),
            ft.ProgressRing() if busy and not rows else ft.Container(),
            ft.Text("Follow requests", theme_style=theme.Text.TITLE) if requests else ft.Container(),
            *request_tiles,
            ft.Divider() if requests else ft.Container(),
            ft.Text("Activity", theme_style=theme.Text.TITLE) if rows else ft.Container(),
            *(tiles or ([] if requests else [ft.Text("You're all caught up.", color=ft.Colors.ON_SURFACE_VARIANT)])),
        ],
    )
    return Screen("Notifications", body)
