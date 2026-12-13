"""Design tokens. Views use these names, never raw colours, sizes or paddings."""

import flet as ft

SEED = "#FFC21A"  # ANANA golden yellow


class Brand:
    GOLD = "#FFC21A"
    PURPLE = "#4A123F"
    CREAM = "#FFF0D8"
    PINK = "#FBE9E9"
    WHITE = "#FFFFFF"
    DARK_SURFACE = "#24151F"
    DARK_ON_SURFACE = "#FFF0D8"


class Space:
    XS = 4
    S = 8
    M = 12
    L = 16
    XL = 24
    XXL = 32


class Radius:
    S = 8
    M = 12
    L = 16


class Metrics:
    AVATAR_SMALL = 40
    AVATAR_MEDIUM = 58
    AVATAR_NOTIFICATION = 42
    NOTIFICATION_DOT_SIZE = 8
    AVATAR_LARGE = 88
    STORY_TILE_WIDTH = 76
    STORY_RING_RADIUS = 40
    STORY_RING_WIDTH = 2
    STORY_BUTTON_SIZE = 64
    FEED_MEDIA_HEIGHT = 390
    STORY_PREVIEW_HEIGHT = 280
    STORY_MEDIA_HEIGHT = 540
    COVER_HEIGHT = 150
    GRID_EXTENT = 170
    GRID_TILE_HEIGHT = 160
    BORDER = 1


class Text:
    DISPLAY = ft.TextThemeStyle.DISPLAY_SMALL  # big numbers
    TITLE = ft.TextThemeStyle.TITLE_MEDIUM  # section and row titles
    BODY = ft.TextThemeStyle.BODY_MEDIUM
    LABEL = ft.TextThemeStyle.LABEL_MEDIUM  # captions, secondary info


MAX_CONTENT_WIDTH = 720  # content column on wide screens
COMPACT_BREAKPOINT = 600  # below: bottom NavigationBar + FAB; above: NavigationRail


def build_theme() -> ft.Theme:
    return ft.Theme(
        color_scheme=ft.ColorScheme(
            primary=Brand.GOLD,
            on_primary=Brand.PURPLE,
            secondary=Brand.PURPLE,
            on_secondary=Brand.WHITE,
            surface=Brand.WHITE,
            on_surface=Brand.PURPLE,
            outline=Brand.PINK,
        ),
        scaffold_bgcolor=Brand.CREAM,
    )


def build_dark_theme() -> ft.Theme:
    return ft.Theme(
        color_scheme=ft.ColorScheme(
            primary=Brand.GOLD,
            on_primary=Brand.PURPLE,
            secondary=Brand.CREAM,
            on_secondary=Brand.PURPLE,
            surface=Brand.DARK_SURFACE,
            on_surface=Brand.DARK_ON_SURFACE,
            outline=Brand.PURPLE,
        ),
        scaffold_bgcolor=Brand.DARK_SURFACE,
    )
