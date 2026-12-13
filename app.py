"""App-level state, theme preference and route tree."""

import theme
import flet as ft
import flet_audio as fa

from components.screen import CompactContext
from services.media import MediaPicker
from state import AppState, StateContext
from storage import Storage
from views.auth import LoginScreen, RecoveryScreen, SetupScreen, SignupScreen, WelcomeScreen
from views.create_post import CreatePostScreen
from views.explore import ExploreScreen
from views.home import HomeScreen
from views.messages import ConversationScreen, MessagesScreen
from views.notifications import NotificationsScreen
from views.profile import ProfileEditScreen, ProfileScreen
from views.settings import SettingsScreen
from views.saved import SavedPostsScreen
from views.stories import StoryCreateScreen, StoryViewerScreen


def require_auth(screen):
    @ft.component
    def AuthenticatedRoute():
        state = ft.use_context(StateContext)
        if not state.user:
            return WelcomeScreen()
        return screen()
    return AuthenticatedRoute


ROUTES = [
    ft.Route(component=HomeScreen, children=[
        ft.Route(path="login", component=LoginScreen),
        ft.Route(path="signup", component=SignupScreen),
        ft.Route(path="recover", component=RecoveryScreen),
        ft.Route(path="setup", component=SetupScreen),
        ft.Route(path="explore", component=require_auth(ExploreScreen)),
        ft.Route(path="create", component=require_auth(CreatePostScreen)),
        ft.Route(path="messages", component=require_auth(MessagesScreen)),
        ft.Route(path="messages/:id", component=require_auth(ConversationScreen)),
        ft.Route(path="notifications", component=require_auth(NotificationsScreen)),
        ft.Route(path="settings", component=require_auth(SettingsScreen)),
        ft.Route(path="saved", component=require_auth(SavedPostsScreen)),
        ft.Route(path="stories/new", component=require_auth(StoryCreateScreen), modal=True),
        ft.Route(path="story/:id", component=require_auth(StoryViewerScreen), modal=True),
        ft.Route(path="profile", component=ProfileScreen, children=[
            ft.Route(path="edit", component=require_auth(ProfileEditScreen), modal=True),
            ft.Route(path=":id", component=ProfileScreen),
        ]),
    ]),
]


def is_compact(width) -> bool:
    return not width or width < theme.COMPACT_BREAKPOINT


@ft.component
def App():
    page = ft.context.page
    compact, set_compact = ft.use_state(lambda: is_compact(page.width))
    state, _ = ft.use_state(lambda: AppState(Storage(), MediaPicker(), fa.Audio()))

    def watch_width():
        def on_resize(e):
            set_compact(is_compact(e.width))
        page.on_resize = on_resize
        return lambda: setattr(page, "on_resize", None)

    def apply_theme():
        page.theme_mode = ft.ThemeMode.DARK if state.settings.get("theme") == "dark" else ft.ThemeMode.LIGHT

    ft.use_effect(watch_width, [])
    ft.use_effect(state.initialize, [])
    ft.use_effect(apply_theme, [state.settings.get("theme")])

    return StateContext(
        state,
        lambda: CompactContext(compact, lambda: ft.Router(ROUTES, manage_views=True)),
    )
