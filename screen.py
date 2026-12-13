
"""Shared responsive shell for every ANANA route."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass

import theme
import flet as ft

from state import StateContext

CompactContext = ft.create_context(True)


@dataclass(frozen=True)
class Tab:
    path: str
    label: str
    icon: ft.IconData
    selected_icon: ft.IconData


TABS = [
    Tab("/", "Home", ft.Icons.HOME_OUTLINED, ft.Icons.HOME),
    Tab("/explore", "Explore", ft.Icons.SEARCH, ft.Icons.SEARCH),
    Tab("/create", "Create", ft.Icons.ADD_CIRCLE_OUTLINE, ft.Icons.ADD_CIRCLE),
    Tab("/messages", "Messages", ft.Icons.CHAT_BUBBLE_OUTLINE, ft.Icons.CHAT),
    Tab(
        "/notifications",
        "Notifications",
        ft.Icons.NOTIFICATIONS_OUTLINED,
        ft.Icons.NOTIFICATIONS,
    ),
    Tab("/profile", "Profile", ft.Icons.PERSON_OUTLINE, ft.Icons.PERSON),
]


@dataclass(frozen=True)
class PrimaryAction:
    label: str
    icon: ft.IconData
    on_click: Callable


@ft.component
def Screen(
    title: str,
    body: ft.Control,
    *,
    tab: str | None = None,
    actions: list[ft.Control] | None = None,
    primary: PrimaryAction | None = None,
    modal: bool = False,
):
    compact = ft.use_context(CompactContext)
    state = ft.use_context(StateContext)
    page = ft.context.page

    tab_index = next(
        (i for i, item in enumerate(TABS) if item.path == tab),
        None,
    )

    show_tabs = tab_index is not None and len(TABS) > 1

    def make_icon(icon, unread):
        if unread > 0:
            return ft.Icon(
                icon,
                badge=ft.Badge(
                    label=str(unread) if unread <= 99 else "99+",
                    bgcolor=ft.Colors.RED,
                    text_color=ft.Colors.WHITE,
                ),
            )
        return icon

    def go_to_tab(e):
        page.navigate(TABS[e.control.selected_index].path)

    async def back_to_first_tab(e):
        await e.control.confirm_pop(False)
        page.navigate(TABS[0].path)

    def watch_unread_counts():
        if not state.user_id:
            state.unread_messages_count = 0
            state.unread_notifications_count = 0
            return None

        async def poll():
            while True:
                await state.refresh_unread_messages_count()
                await state.refresh_unread_notifications_count()
                await asyncio.sleep(8)

        task = asyncio.create_task(poll())

        def cleanup():
            task.cancel()

        return cleanup

    ft.use_effect(
        watch_unread_counts,
        [state.user_id],
    )

    main = ft.SafeArea(
        expand=True,
        content=ft.Container(
            expand=True,
            alignment=ft.Alignment.TOP_CENTER,
            padding=ft.Padding.symmetric(horizontal=theme.Space.L),
            content=ft.Container(
                content=body,
                max_width=theme.MAX_CONTENT_WIDTH,
                expand=True,
            ),
        ),
    )

    if show_tabs and not compact:
        main = ft.Row(
            expand=True,
            spacing=0,
            controls=[
                ft.NavigationRail(
                    selected_index=tab_index,
                    label_type=ft.NavigationRailLabelType.ALL,
                    destinations=[
                        ft.NavigationRailDestination(
                            icon=(
                                make_icon(
                                    item.icon,
                                    state.unread_messages_count,
                                )
                                if item.path == "/messages"
                                else make_icon(
                                    item.icon,
                                    state.unread_notifications_count,
                                )
                                if item.path == "/notifications"
                                else item.icon
                            ),
                            selected_icon=(
                                make_icon(
                                    item.selected_icon,
                                    state.unread_messages_count,
                                )
                                if item.path == "/messages"
                                else make_icon(
                                    item.selected_icon,
                                    state.unread_notifications_count,
                                )
                                if item.path == "/notifications"
                                else item.selected_icon
                            ),
                            label=item.label,
                        )
                        for item in TABS
                    ],
                    on_change=go_to_tab,
                ),
                ft.VerticalDivider(width=1),
                main,
            ],
        )

    bar_actions = list(actions or [])

    if primary and not compact:
        bar_actions.append(
            ft.FilledButton(
                primary.label,
                icon=primary.icon,
                on_click=primary.on_click,
            )
        )

    if bar_actions:
        bar_actions.append(ft.Container(width=theme.Space.S))

    return ft.View(
        route="/" if tab_index is not None else ft.use_view_path(),
        can_pop=not tab_index,
        on_confirm_pop=back_to_first_tab if tab_index else None,
        fullscreen_dialog=modal,
        padding=0,
        spacing=0,
        appbar=ft.AppBar(
            title=ft.Text(title),
            actions=bar_actions,
        ),
        navigation_bar=(
            ft.NavigationBar(
                selected_index=tab_index,
                destinations=[
                    ft.NavigationBarDestination(
                        icon=(
                            make_icon(
                                item.icon,
                                state.unread_messages_count,
                            )
                            if item.path == "/messages"
                            else make_icon(
                                item.icon,
                                state.unread_notifications_count,
                            )
                            if item.path == "/notifications"
                            else item.icon
                        ),
                        selected_icon=(
                            make_icon(
                                item.selected_icon,
                                state.unread_messages_count,
                            )
                            if item.path == "/messages"
                            else make_icon(
                                item.selected_icon,
                                state.unread_notifications_count,
                            )
                            if item.path == "/notifications"
                            else item.selected_icon
                        ),
                        label=item.label,
                    )
                    for item in TABS
                ],
                on_change=go_to_tab,
            )
            if show_tabs and compact
            else None
        ),
        floating_action_button=(
            ft.FloatingActionButton(
                icon=primary.icon,
                tooltip=primary.label,
                on_click=primary.on_click,
            )
            if primary and compact
            else None
        ),
        controls=[main],
    )
    