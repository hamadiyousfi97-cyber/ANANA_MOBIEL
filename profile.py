"""User profile, public post grid, follow actions and own-profile editor."""

import logging

import flet as ft
import theme
from components.screen import Screen
from services.response_shapes import id_from_response
from state import StateContext

log = logging.getLogger(f"app.{__name__}")


@ft.component
def ProfileScreen():
    state = ft.use_context(StateContext)
    page = ft.context.page
    route_id = ft.use_route_params().get("id")
    profile_id = route_id or state.user_id
    is_owner = bool(state.user_id and profile_id == state.user_id)
    profile, set_profile = ft.use_state(state.profile if is_owner else {})
    posts, set_posts = ft.use_state([])
    metrics, set_metrics = ft.use_state((0, 0))
    follows, set_follows = ft.use_state(False)
    requested, set_requested = ft.use_state(False)
    private, set_private = ft.use_state(False)
    status, set_status = ft.use_state("loading")
    message, set_message = ft.use_state("")

    async def load():
        set_status("loading")
        try:
            loaded_profile = state.profile if is_owner else await state.load_profile(profile_id)
            set_profile(loaded_profile)
            set_posts(await state.profile_posts(profile_id))
            set_metrics(await state.profile_metrics(profile_id))
            set_private(await state.is_private_profile(profile_id, loaded_profile))
            if not is_owner:
                set_follows_value, set_requested_value = await state.profile_follow_status(profile_id)
                set_follows(set_follows_value)
                set_requested(set_requested_value)
            set_status("ready")
            set_message("")
        except Exception as exc:
            set_status("error")
            set_message(str(exc))

    ft.use_effect(load, [profile_id, state.profile.get("id")])

    async def follow_action():
        try:
            result = await state.follow(profile_id, private)
            if result == "requested":
                set_requested(True)
            else:
                set_follows(True)
            set_message("Follow request sent." if result == "requested" else "Following.")
            metrics_now = await state.profile_metrics(profile_id)
            set_metrics(metrics_now)
        except Exception as exc:
            set_message(str(exc))

    async def unfollow_action():
        try:
            await state.unfollow(profile_id)
            set_follows(False)
            set_message("You unfollowed this account.")
        except Exception as exc:
            set_message(str(exc))

    async def start_message():
        try:
            result = await state.start_conversation(str(profile_id))
            conversation_id = id_from_response(
                result, "conversation_id", "conversation_uuid", "id",
                "create_direct_conversation", "result",
            )
            if conversation_id:
                page.navigate(f"/messages/{conversation_id}")
            else:
                set_message("Conversation wasn't returned by the database function.")
        except Exception as exc:
            set_message(str(exc))

    if not state.user:
        from views.auth import WelcomeScreen
        return WelcomeScreen()

    avatar_url = profile.get("avatar_url")
    avatar = ft.Image(src=avatar_url, width=88, height=88, fit=ft.BoxFit.COVER, border_radius=44) if avatar_url else ft.Container(
        width=88, height=88, border_radius=44, bgcolor=theme.Brand.CREAM,
        alignment=ft.Alignment.CENTER,
        content=ft.Text(str(profile.get("display_name") or profile.get("username") or "A")[:1].upper(), size=30, color=theme.Brand.PURPLE),
    )
    follower_count, following_count = metrics
    own_actions = [ft.OutlinedButton("Edit profile", icon=ft.Icons.EDIT, on_click=lambda: page.navigate("/profile/edit"))] if is_owner else [
        ft.FilledButton("Requested" if requested else "Following" if follows else "Follow", disabled=requested,
                        icon=ft.Icons.PERSON_ADD, on_click=unfollow_action if follows else follow_action),
        ft.OutlinedButton("Message", icon=ft.Icons.CHAT, on_click=start_message),
    ]

    tiles = []
    for post in posts:
        media_items = post.get("media_items", [])
        url = next((item.get("display_url") for item in media_items if item.get("display_url")), "")
        if url and str(next((item.get("media_type", "") for item in media_items if item.get("display_url")), "")) == "image":
            tile_content = ft.Image(src=url, fit=ft.BoxFit.COVER, expand=True)
        elif url:
            tile_content = ft.Container(expand=True, bgcolor=theme.Brand.PURPLE, alignment=ft.Alignment.CENTER, content=ft.Icon(ft.Icons.PLAY_CIRCLE, size=40, color=theme.Brand.WHITE))
        else:
            tile_content = ft.Container(expand=True, padding=theme.Space.M, bgcolor=theme.Brand.CREAM, alignment=ft.Alignment.CENTER,
                                        content=ft.Text(post.get("caption", "Text post"), max_lines=4, overflow=ft.TextOverflow.ELLIPSIS))
        tiles.append(ft.Container(
            aspect_ratio=1, border_radius=theme.Radius.M, clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            bgcolor=ft.Colors.SURFACE, content=tile_content,
        ))

    if status == "loading":
        content = ft.Container(expand=True, alignment=ft.Alignment.CENTER, content=ft.ProgressRing())
    elif status == "error":
        content = ft.Column(tight=True, controls=[ft.Text(message, color=ft.Colors.ERROR), ft.OutlinedButton("Retry", on_click=load)])
    else:
        content = ft.Column(spacing=theme.Space.L, controls=[
            ft.Image(src=profile.get("cover_image_url"), height=theme.Metrics.COVER_HEIGHT, fit=ft.BoxFit.COVER, border_radius=theme.Radius.M) if profile.get("cover_image_url") else ft.Container(height=theme.Metrics.COVER_HEIGHT, bgcolor=theme.Brand.CREAM, border_radius=theme.Radius.M),
            ft.Row(spacing=theme.Space.L, controls=[
                avatar,
                ft.Row(expand=True, alignment=ft.MainAxisAlignment.SPACE_AROUND, controls=[
                    ft.Column(tight=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[ft.Text(str(len(posts)), weight=ft.FontWeight.BOLD), ft.Text("posts", size=12)]),
                    ft.Column(tight=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[ft.Text(str(follower_count), weight=ft.FontWeight.BOLD), ft.Text("followers", size=12)]),
                    ft.Column(tight=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[ft.Text(str(following_count), weight=ft.FontWeight.BOLD), ft.Text("following", size=12)]),
                ]),
            ]),
            ft.Column(tight=True, spacing=theme.Space.XS, controls=[
                ft.Text(profile.get("display_name") or "", theme_style=theme.Text.TITLE),
                ft.Text("@" + str(profile.get("username", "")), color=ft.Colors.ON_SURFACE_VARIANT),
                ft.Text(profile.get("bio", "")),
                ft.Text(profile.get("website", ""), color=theme.Brand.PURPLE) if profile.get("website") else ft.Container(),
            ]),
            ft.Row(wrap=True, spacing=theme.Space.S, controls=own_actions),
            ft.TextButton("Settings", icon=ft.Icons.SETTINGS, on_click=lambda: page.navigate("/settings")) if is_owner else ft.Container(),
            ft.Text(message, color=ft.Colors.ERROR if message and "sent" not in message.lower() and "following" not in message.lower() else ft.Colors.ON_SURFACE_VARIANT) if message else ft.Container(),
            ft.Divider(),
            ft.Text("Posts", theme_style=theme.Text.TITLE),
            ft.GridView(max_extent=170, child_aspect_ratio=0.9, spacing=theme.Space.S, run_spacing=theme.Space.S, controls=tiles) if tiles else ft.Text("No posts yet.", color=ft.Colors.ON_SURFACE_VARIANT),
        ])
    return Screen("Profile", ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=theme.Space.L, controls=[content]), tab="/profile" if is_owner else None)


@ft.component
def ProfileEditScreen():
    state = ft.use_context(StateContext)
    page = ft.context.page
    profile = state.profile
    username, set_username = ft.use_state(str(profile.get("username", "")))
    display_name, set_display_name = ft.use_state(str(profile.get("display_name", "")))
    bio, set_bio = ft.use_state(str(profile.get("bio", "")))
    website, set_website = ft.use_state(str(profile.get("website", "")))
    cover, set_cover = ft.use_state(str(profile.get("cover_image_url", "")))
    message, set_message = ft.use_state("")
    busy, set_busy = ft.use_state(False)

    async def upload_avatar():
        try:
            files = await state.pick_media("image")
            if files:
                await state.upload_avatar(files[0])
                set_message("Profile photo updated.")
        except Exception as exc:
            set_message(str(exc))

    async def upload_cover():
        try:
            files = await state.pick_media("image")
            if files:
                await state.upload_cover(files[0])
                set_cover(str(state.profile.get("cover_image_url", "")))
                set_message("Cover image updated.")
        except Exception as exc:
            set_message(str(exc))

    async def save():
        if not username.strip() or not display_name.strip():
            set_message("Username and display name are required.")
            return
        set_busy(True)
        try:
            await state.update_profile({"username": username, "display_name": display_name, "bio": bio, "website": website, "cover_image_url": cover})
            set_message("Profile updated.")
            page.navigate("/profile")
        except Exception as exc:
            set_message(str(exc))
        finally:
            set_busy(False)

    return Screen("Edit profile", ft.Column(
        expand=True, scroll=ft.ScrollMode.AUTO, spacing=theme.Space.L,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        controls=[
            ft.FilledButton("Change profile photo", icon=ft.Icons.PHOTO_CAMERA, on_click=upload_avatar),
            ft.OutlinedButton("Change cover image", icon=ft.Icons.IMAGE, on_click=upload_cover),
            ft.TextField(label="Username", value=username, on_change=lambda e: set_username(e.control.value)),
            ft.TextField(label="Display name", value=display_name, on_change=lambda e: set_display_name(e.control.value)),
            ft.TextField(label="Biography", value=bio, multiline=True, min_lines=3, max_lines=5, on_change=lambda e: set_bio(e.control.value)),
            ft.TextField(label="Website", value=website, keyboard_type=ft.KeyboardType.URL, on_change=lambda e: set_website(e.control.value)),
            ft.TextField(label="Cover image URL", value=cover, on_change=lambda e: set_cover(e.control.value)),
            ft.Text(message, color=ft.Colors.ERROR if message and "updated" not in message.lower() else ft.Colors.ON_SURFACE_VARIANT),
            ft.FilledButton("Save profile", icon=ft.Icons.SAVE, disabled=busy, on_click=save),
        ],
    ), modal=True)
