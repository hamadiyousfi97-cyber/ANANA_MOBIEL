"""Welcome, registration, sign-in, password recovery and Supabase setup."""

import re

import flet as ft
import theme
from components.screen import Screen
from state import StateContext


def _panel(title: str, intro: str, controls: list[ft.Control]):
    return ft.Container(
        width=500, padding=theme.Space.XL, border_radius=theme.Radius.L,
        bgcolor=ft.Colors.SURFACE, border=ft.Border.all(1, ft.Colors.OUTLINE),
        content=ft.Column(
            tight=True, spacing=theme.Space.M,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[
                ft.Container(height=theme.Space.S, bgcolor=theme.Brand.GOLD, border_radius=theme.Radius.S),
                ft.Text(title, theme_style=theme.Text.TITLE),
                ft.Text(intro, color=ft.Colors.ON_SURFACE_VARIANT),
                *controls,
            ],
        ),
    )


@ft.component
def WelcomeScreen():
    state = ft.use_context(StateContext)
    page = ft.context.page
    message = "Join your friends, share everyday moments, and keep the conversation going."
    return Screen(
        "Welcome",
        ft.Container(
            expand=True, alignment=ft.Alignment.CENTER,
            content=_panel("Your people, your moments.", message, [
                ft.FilledButton("Sign in", icon=ft.Icons.LOGIN, on_click=lambda: page.navigate("/login")),
                ft.OutlinedButton("Create an account", on_click=lambda: page.navigate("/signup")),
                ft.TextButton("Configure Supabase", on_click=lambda: page.navigate("/setup")),
            ]),
        ),
    )


@ft.component
def SetupScreen():
    state = ft.use_context(StateContext)
    project_url, set_project_url = ft.use_state(state.project_url)
    key, set_key = ft.use_state(state.publishable_key)
    message, set_message = ft.use_state("")
    saving, set_saving = ft.use_state(False)

    async def save():
        set_saving(True)
        try:
            await state.configure(project_url, key)
            set_message(f"Connected. {state.schema_status}")
        except Exception as exc:
            set_message(str(exc))
        finally:
            set_saving(False)

    return Screen("Connect Supabase", ft.Column(
        expand=True, scroll=ft.ScrollMode.AUTO, spacing=theme.Space.L,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        controls=[
            ft.Text("Use your existing project", theme_style=theme.Text.TITLE),
            ft.Text("Enter the project URL and public publishable/anon key. Never enter a service_role key.", color=ft.Colors.ON_SURFACE_VARIANT),
            ft.TextField(label="Supabase project URL", value=project_url, hint_text="https://your-project.supabase.co", on_change=lambda e: set_project_url(e.control.value)),
            ft.TextField(label="Publishable / anon key", value=key, password=True, can_reveal_password=True, on_change=lambda e: set_key(e.control.value)),
            ft.FilledButton("Connect and inspect exposed schema", icon=ft.Icons.LINK, disabled=saving, on_click=save),
            ft.Text(message, color=ft.Colors.ERROR if "couldn't" in message.lower() or "invalid" in message.lower() else ft.Colors.ON_SURFACE_VARIANT),
            ft.Text("Schema inspection is read-only. Existing RLS policies remain in force.", theme_style=theme.Text.LABEL, color=ft.Colors.ON_SURFACE_VARIANT),
        ],
    ))


@ft.component
def LoginScreen():
    state = ft.use_context(StateContext)
    page = ft.context.page
    email, set_email = ft.use_state("")
    password, set_password = ft.use_state("")
    message, set_message = ft.use_state("")
    busy, set_busy = ft.use_state(False)

    async def submit():
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email.strip()):
            set_message("Enter a valid email address.")
            return
        if not password:
            set_message("Enter your password.")
            return
        set_busy(True)
        set_message("")
        try:
            await state.sign_in(email, password)
            page.navigate("/")
        except Exception as exc:
            set_message(str(exc))
        finally:
            set_busy(False)

    return Screen("Sign in", ft.Container(
        expand=True, alignment=ft.Alignment.CENTER,
        content=_panel("Welcome back", "Sign in to your ANANA account.", [
            ft.TextField(label="Email", value=email, keyboard_type=ft.KeyboardType.EMAIL, autofocus=True, on_change=lambda e: set_email(e.control.value), on_submit=lambda e: submit()),
            ft.TextField(label="Password", value=password, password=True, can_reveal_password=True, on_change=lambda e: set_password(e.control.value), on_submit=lambda e: submit()),
            ft.Text(message, color=ft.Colors.ERROR),
            ft.FilledButton("Sign in", icon=ft.Icons.LOGIN, disabled=busy, on_click=submit),
            ft.TextButton("Forgot password?", on_click=lambda: page.navigate("/recover")),
            ft.TextButton("Create an account", on_click=lambda: page.navigate("/signup")),
            ft.TextButton("Supabase setup", on_click=lambda: page.navigate("/setup")),
        ]),
    ))


@ft.component
def SignupScreen():
    state = ft.use_context(StateContext)
    page = ft.context.page
    email, set_email = ft.use_state("")
    username, set_username = ft.use_state("")
    display_name, set_display_name = ft.use_state("")
    password, set_password = ft.use_state("")
    message, set_message = ft.use_state("")
    busy, set_busy = ft.use_state(False)

    async def submit():
        clean_name = username.strip().lower()
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email.strip()):
            set_message("Enter a valid email address.")
        elif not re.fullmatch(r"[a-z0-9_.]{3,24}", clean_name):
            set_message("Username must be 3–24 characters: letters, numbers, _ or .")
        elif not display_name.strip():
            set_message("Enter your display name.")
        elif len(password) < 8:
            set_message("Choose a password with at least 8 characters.")
        else:
            set_busy(True)
            set_message("")
            try:
                result = await state.sign_up(email, password, clean_name, display_name)
                if result.get("access_token"):
                    page.navigate("/")
                else:
                    set_message("Check your email to confirm the account, then sign in.")
            except Exception as exc:
                set_message(str(exc))
            finally:
                set_busy(False)

    return Screen("Create account", ft.Column(
        expand=True, scroll=ft.ScrollMode.AUTO, spacing=theme.Space.L,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[_panel("Join ANANA", "Create your account to share and connect.", [
            ft.TextField(label="Email", value=email, keyboard_type=ft.KeyboardType.EMAIL, on_change=lambda e: set_email(e.control.value)),
            ft.TextField(label="Username", value=username, on_change=lambda e: set_username(e.control.value)),
            ft.TextField(label="Display name", value=display_name, on_change=lambda e: set_display_name(e.control.value)),
            ft.TextField(label="Password", value=password, password=True, can_reveal_password=True, helper="At least 8 characters", on_change=lambda e: set_password(e.control.value)),
            ft.Text(message, color=ft.Colors.ERROR if message and "check your email" not in message.lower() else ft.Colors.ON_SURFACE_VARIANT),
            ft.FilledButton("Create account", icon=ft.Icons.PERSON_ADD, disabled=busy, on_click=submit),
            ft.TextButton("Already have an account? Sign in", on_click=lambda: page.navigate("/login")),
        ])],
    ))


@ft.component
def RecoveryScreen():
    state = ft.use_context(StateContext)
    email, set_email = ft.use_state("")
    message, set_message = ft.use_state("")
    busy, set_busy = ft.use_state(False)

    async def submit():
        if "@" not in email:
            set_message("Enter the email used for your account.")
            return
        set_busy(True)
        try:
            await state.recover_password(email)
            set_message("If an account exists, password recovery instructions have been sent.")
        except Exception as exc:
            set_message(str(exc))
        finally:
            set_busy(False)

    return Screen("Password recovery", ft.Column(
        spacing=theme.Space.L, horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        controls=[
            ft.Text("Reset your password", theme_style=theme.Text.TITLE),
            ft.Text("We'll send a recovery link to your account email."),
            ft.TextField(label="Email", value=email, keyboard_type=ft.KeyboardType.EMAIL, on_change=lambda e: set_email(e.control.value)),
            ft.FilledButton("Send recovery email", disabled=busy, on_click=submit),
            ft.Text(message, color=ft.Colors.ON_SURFACE_VARIANT),
        ],
    ))
