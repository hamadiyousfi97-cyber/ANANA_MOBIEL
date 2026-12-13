"""Small file-picker adapter; picker is created only after Flet has a page context."""

import flet as ft


class MediaPicker:
    def __init__(self):
        self.picker = ft.FilePicker()

    async def pick(self, file_type: ft.FilePickerFileType, multiple: bool = False):
        return await self.picker.pick_files(
            file_type=file_type,
            allow_multiple=multiple,
            with_data=True,
            cancel_upload_on_window_blur=False,
        )
