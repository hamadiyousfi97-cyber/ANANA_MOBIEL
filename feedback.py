"""Small dialogs used to report action results without a global snackbar overlay."""

import flet as ft


def show_message(message: str, *, title: str = "ANANA"):
    ft.context.page.show_dialog(
        ft.AlertDialog(
            modal=True,
            title=ft.Text(title),
            content=ft.Text(message),
            actions=[ft.TextButton("OK", on_click=ft.context.page.pop_dialog)],
        )
    )
