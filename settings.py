"""Account, privacy, theme, project connection and app information."""

import flet as ft
import theme
from components.screen import Screen
from state import StateContext

APP_VERSION = "1.0.0"


@ft.component
def SettingsScreen():
    state = ft.use_context(StateContext)
    page = ft.context.page
    private, set_private = ft.use_state(False)
    message, set_message = ft.use_state("")
    theme_value = str(state.settings.get("theme", "light"))

    async def load_privacy():
        if not state.user_id:
            return
        try:
            set_private(await state.is_private_profile(state.user_id, state.profile))
        except Exception as exc:
            set_message(str(exc))

    ft.use_effect(load_privacy, [state.user_id])

    async def privacy_changed(e):
        value = bool(e.control.value)
        try:
            await state.set_private_profile(value)
            set_private(value)
            set_message("Privacy setting saved.")
        except Exception as exc:
            set_message(str(exc))

    async def theme_changed(e):
        value = "dark" if e.control.value else "light"
        await state.update_theme(value)

    async def logout():
        try:
            await state.sign_out()
            page.navigate("/")
        except Exception as exc:
            set_message(str(exc))

    if not state.user:
        from views.auth import WelcomeScreen
        return WelcomeScreen()

    schema_items = []
    for table, columns in sorted(state.backend.schema.items()):
        schema_items.append(ft.ExpansionTile(
            title=ft.Text(table), subtitle=ft.Text(f"{len(columns)} exposed columns"),
            controls=[ft.Container(padding=ft.Padding.only(left=theme.Space.L, bottom=theme.Space.M), content=ft.Text(", ".join(sorted(columns)), selectable=True))],
        ))

    body = ft.Column(
        expand=True, scroll=ft.ScrollMode.AUTO, spacing=theme.Space.M,
        controls=[
            ft.Text("Account", theme_style=theme.Text.TITLE),
            ft.ListTile(leading=ft.Icon(ft.Icons.EDIT), title=ft.Text("Edit profile"), on_click=lambda: page.navigate("/profile/edit")),
            ft.ListTile(leading=ft.Icon(ft.Icons.BOOKMARK_BORDER), title=ft.Text("Saved posts"), on_click=lambda: page.navigate("/saved")),
            ft.ListTile(leading=ft.Icon(ft.Icons.LOCK_OUTLINE), title=ft.Text("Private account"), subtitle=ft.Text("Follow requests are subject to your existing RLS policies."), trailing=ft.Switch(value=private, on_change=privacy_changed)),
            ft.Divider(),
            ft.Text("Appearance", theme_style=theme.Text.TITLE),
            ft.ListTile(leading=ft.Icon(ft.Icons.DARK_MODE), title=ft.Text("Dark mode"), trailing=ft.Switch(value=theme_value == "dark", on_change=theme_changed)),
            ft.Divider(),
            ft.Text("Supabase project", theme_style=theme.Text.TITLE),
            ft.Text(state.project_url or "Not configured", color=ft.Colors.ON_SURFACE_VARIANT),
            ft.Text(state.schema_status, color=ft.Colors.ON_SURFACE_VARIANT),
            ft.TextButton("Update project connection", icon=ft.Icons.SETTINGS, on_click=lambda: page.navigate("/setup")),
            *(schema_items or [ft.Text("Connect the project to inspect its exposed schema.", size=12, color=ft.Colors.ON_SURFACE_VARIANT)]),
            ft.Text("Connections use the publishable key and existing RLS. Schema inspection is read-only; Realtime publication settings are not changed.", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
            ft.Divider(),
            ft.Text("Session", theme_style=theme.Text.TITLE),
            ft.Text((state.user or {}).get("email", ""), color=ft.Colors.ON_SURFACE_VARIANT),
            ft.OutlinedButton("Log out", icon=ft.Icons.LOGOUT, on_click=logout),
            ft.Divider(),
            ft.Text("ANANA Social", weight=ft.FontWeight.BOLD),
            ft.Text(f"Version {APP_VERSION}", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
            ft.Text("The official ANANA logo asset was not provided with this project brief.", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
            ft.Text(message, color=ft.Colors.ERROR if message and "saved" not in message.lower() else ft.Colors.ON_SURFACE_VARIANT) if message else ft.Container(),
            ft.Container(height=theme.Space.XL),
        ],
    )
    return Screen("Settings", body)
