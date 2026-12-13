
"""Conversation list and private conversation detail with safe periodic refresh."""

import asyncio
import logging

import flet as ft
import theme
from components.screen import Screen
from services.response_shapes import id_from_response, rows_from_response
from state import StateContext

log = logging.getLogger(f"app.{__name__}")


@ft.component
def MessagesScreen():
    state = ft.use_context(StateContext)
    page = ft.context.page

    conversations, set_conversations = ft.use_state([])
    query, set_query = ft.use_state("")
    people, set_people = ft.use_state([])
    message, set_message = ft.use_state("")
    busy, set_busy = ft.use_state(False)

    async def load():
        try:
            set_conversations(await state.load_conversations())
            set_message("")
        except Exception as exc:
            set_message(str(exc))

    def subscribe_to_conversations():
        async def auto_refresh():
            while True:
                await load()
                await asyncio.sleep(8)

        if not state.user_id:
            return None

        task = asyncio.create_task(auto_refresh())

        def cleanup():
            task.cancel()

        return cleanup

    ft.use_effect(
        subscribe_to_conversations,
        [state.user_id],
    )

    async def find_people():
        if not query.strip():
            set_people([])
            return

        set_busy(True)

        try:
            set_people(
                rows_from_response(
                    await state.search_users(query)
                )
            )
        except Exception as exc:
            set_message(str(exc))
        finally:
            set_busy(False)

    async def open_chat(person_id: str):
        try:
            result = await state.start_conversation(
                str(person_id)
            )

            conv_id = id_from_response(
                result,
                "conversation_id",
                "conversation_uuid",
                "id",
                "create_direct_conversation",
                "result",
            )

            if conv_id:
                page.navigate(f"/messages/{conv_id}")
            else:
                set_message(
                    "Conversation was not returned. "
                    "Check create_direct_conversation()."
                )

        except Exception as exc:
            set_message(str(exc))

    if not state.user:
        from views.auth import WelcomeScreen
        return WelcomeScreen()

    rows = []

    for item in conversations:
        participants = item.get("participants", {})
        other = next(iter(participants.values()), {})

        username = other.get("username") or "A"
        display_name = (
            other.get("display_name")
            or username
        )

        avatar_url = (
            other.get("avatar_url")
            or other.get("photo_url")
            or other.get("profile_image")
            or other.get("profile_picture")
            or other.get("image_url")
            or other.get("avatar")
            or ""
        )

        if avatar_url and str(avatar_url).startswith(
            ("http://", "https://")
        ):
            avatar_content = ft.Image(
                src=str(avatar_url),
                width=44,
                height=44,
                fit=ft.BoxFit.COVER,
            )
        else:
            avatar_content = ft.Text(
                str(username)[:1].upper(),
                color=theme.Brand.PURPLE,
            )

        last_message = item.get("last_message", {})

        rows.append(
            ft.Container(
                padding=ft.Padding.symmetric(
                    horizontal=theme.Space.S,
                    vertical=theme.Space.S,
                ),
                content=ft.Row(
                    spacing=theme.Space.M,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Container(
                            width=44,
                            height=44,
                            border_radius=22,
                            bgcolor=theme.Brand.CREAM,
                            alignment=ft.Alignment.CENTER,
                            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                            content=avatar_content,
                        ),
                        ft.Column(
                            expand=True,
                            spacing=4,
                            alignment=ft.MainAxisAlignment.CENTER,
                            controls=[
                                ft.Text(
                                    display_name,
                                    max_lines=1,
                                    overflow=ft.TextOverflow.ELLIPSIS,
                                ),
                                ft.Text(
                                    last_message.get("content")
                                    or "Start a conversation",
                                    max_lines=1,
                                    overflow=ft.TextOverflow.ELLIPSIS,
                                    size=12,
                                ),
                            ],
                        ),
                        ft.Column(
                            tight=True,
                            horizontal_alignment=ft.CrossAxisAlignment.END,
                            controls=[
                                ft.Text(
                                    str(item.get("updated_at", ""))[:10],
                                    size=11,
                                ),
                                (
                                    ft.Container(
                                        padding=theme.Space.XS,
                                        border_radius=theme.Radius.S,
                                        bgcolor=theme.Brand.GOLD,
                                        content=ft.Text(
                                            str(item.get("unread_count")),
                                            size=10,
                                        ),
                                    )
                                    if item.get("unread_count")
                                    else ft.Container()
                                ),
                            ],
                        ),
                    ],
                ),
                on_click=lambda e, conversation_id=item.get("id"):
                    page.navigate(
                        f"/messages/{conversation_id}"
                    ),
            )
        )

    people_rows = rows_from_response(people)

    search_rows = [
        ft.ListTile(
            title=ft.Text(
                person.get("display_name")
                or person.get("username", "")
            ),
            subtitle=ft.Text(
                "@" + str(person.get("username", ""))
            ),
            trailing=ft.IconButton(
                icon=ft.Icons.CHAT,
                tooltip="Start conversation",
                disabled=not person.get("id"),
                on_click=lambda e, target=person.get("id"):
                    open_chat(str(target)) if target else None,
            ),
        )
        for person in people_rows
        if person.get("id")
        and str(person.get("id")) != state.user_id
    ]

    body = ft.Column(
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=theme.Space.M,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        controls=[
            ft.Text(
                "Start a conversation",
                theme_style=theme.Text.TITLE,
            ),
            ft.Row(
                controls=[
                    ft.TextField(
                        label="Find someone by username",
                        value=query,
                        prefix_icon=ft.Icons.SEARCH,
                        expand=True,
                        on_change=lambda e: set_query(
                            e.control.value
                        ),
                        on_submit=lambda e: find_people(),
                    ),
                    ft.IconButton(
                        icon=ft.Icons.SEARCH,
                        tooltip="Search",
                        on_click=find_people,
                    ),
                ],
            ),
            ft.ProgressBar() if busy else ft.Container(),
            *search_rows,
            (
                ft.Text(
                    message,
                    color=ft.Colors.ERROR,
                )
                if message
                else ft.Container()
            ),
            ft.Divider(),
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                controls=[
                    ft.Text(
                        "Messages",
                        theme_style=theme.Text.TITLE,
                    ),
                    ft.IconButton(
                        icon=ft.Icons.REFRESH,
                        tooltip="Refresh conversations",
                        on_click=load,
                    ),
                ],
            ),
            *(
                rows
                or [
                    ft.Text(
                        "No conversations yet.",
                        color=ft.Colors.ON_SURFACE_VARIANT,
                    )
                ]
            ),
        ],
    )

    return Screen(
        "Messages",
        body,
        tab="/messages",
    )


@ft.component
def ConversationScreen():
    state = ft.use_context(StateContext)
    conversation_id = ft.use_route_params().get("id", "")

    messages, set_messages = ft.use_state([])
    draft, set_draft = ft.use_state("")
    error, set_error = ft.use_state("")
    sending, set_sending = ft.use_state(False)

    async def refresh():
        try:
            set_messages(
                await state.load_messages(conversation_id)
            )
            set_error("")
        except Exception as exc:
            set_error(str(exc))

    def subscribe_by_refresh():
        async def poll():
            while True:
                await asyncio.sleep(8)
                await refresh()

        task = asyncio.create_task(poll())
        return lambda: task.cancel()

    ft.use_effect(refresh, [conversation_id])
    ft.use_effect(
        subscribe_by_refresh,
        [conversation_id],
    )

    async def send():
        text = draft.strip()

        if not text or sending:
            return

        set_sending(True)

        try:
            await state.send_message(
                conversation_id,
                text,
            )
            set_draft("")
            await refresh()
        except Exception as exc:
            set_error(str(exc))
        finally:
            set_sending(False)

    if not state.user:
        from views.auth import WelcomeScreen
        return WelcomeScreen()

    bubbles = []

    for item in messages:
        own = (
            str(item.get("sender_id", ""))
            == state.user_id
        )

        bubbles.append(
            ft.Row(
                alignment=(
                    ft.MainAxisAlignment.END
                    if own
                    else ft.MainAxisAlignment.START
                ),
                controls=[
                    ft.Container(
                        padding=theme.Space.M,
                        border_radius=theme.Radius.L,
                        bgcolor=(
                            theme.Brand.CREAM
                            if own
                            else ft.Colors.SURFACE
                        ),
                        border=ft.Border.all(
                            1,
                            ft.Colors.OUTLINE,
                        ),
                        content=ft.Column(
                            tight=True,
                            spacing=theme.Space.XS,
                            controls=[
                                ft.Text(
                                    item.get("content", "")
                                ),
                                ft.Text(
                                    str(
                                        item.get("created_at", "")
                                    )[:16].replace("T", " "),
                                    size=10,
                                    color=ft.Colors.ON_SURFACE_VARIANT,
                                ),
                                (
                                    ft.Text(
                                        "Seen"
                                        if (
                                            item.get("read_at")
                                            or item.get("is_read")
                                        )
                                        else "Sent",
                                        size=10,
                                        color=ft.Colors.ON_SURFACE_VARIANT,
                                    )
                                    if own
                                    else ft.Container()
                                ),
                            ],
                        ),
                    )
                ],
            )
        )

    body = ft.Column(
        expand=True,
        spacing=theme.Space.M,
        controls=[
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                controls=[
                    ft.Text(
                        "Private conversation",
                        theme_style=theme.Text.TITLE,
                    ),
                    ft.IconButton(
                        icon=ft.Icons.REFRESH,
                        tooltip="Refresh",
                        on_click=refresh,
                    ),
                ],
            ),
            ft.Text(
                "Messages refresh every 8 seconds. "
                "Access is enforced by your existing RLS policies.",
                size=12,
                color=ft.Colors.ON_SURFACE_VARIANT,
            ),
            (
                ft.Text(
                    error,
                    color=ft.Colors.ERROR,
                )
                if error
                else ft.Container()
            ),
            ft.ListView(
                expand=True,
                auto_scroll=True,
                spacing=theme.Space.S,
                controls=(
                    bubbles
                    or [
                        ft.Text(
                            "Say hello to start the conversation.",
                            color=ft.Colors.ON_SURFACE_VARIANT,
                        )
                    ]
                ),
            ),
            ft.Row(
                controls=[
                    ft.TextField(
                        label="Message",
                        value=draft,
                        on_change=lambda e: set_draft(
                            e.control.value
                        ),
                        on_submit=lambda e: send(),
                        expand=True,
                    ),
                    ft.IconButton(
                        icon=ft.Icons.SEND,
                        tooltip="Send",
                        disabled=sending,
                        on_click=send,
                    ),
                ],
            ),
        ],
    )

    return Screen(
        "Conversation",
        body,
    )
    