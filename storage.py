"""Device/browser persistence for Supabase connection settings and auth session."""

import json

import flet as ft

PREFIX = "anana.v1."


class Storage:
    def __init__(self):
        self.prefs = ft.SharedPreferences()
        self.web = ft.context.page.web
        self.secure = None
        if not self.web:
            import flet_secure_storage as fss
            self.secure = fss.SecureStorage()

    async def get(self, key: str):
        if key == "session" and self.secure:
            return await self.secure.get(PREFIX + key)
        return await self.prefs.get(PREFIX + key)

    async def set(self, key: str, value):
        if key == "session" and self.secure:
            await self.secure.set(PREFIX + key, str(value))
        else:
            await self.prefs.set(PREFIX + key, value)

    async def remove(self, key: str):
        if key == "session" and self.secure:
            await self.secure.remove(PREFIX + key)
        else:
            await self.prefs.remove(PREFIX + key)

    async def get_json(self, key: str):
        raw = await self.get(key)
        if not raw:
            return None
        try:
            return json.loads(raw)
        except (TypeError, ValueError):
            return None

    async def set_json(self, key: str, value):
        await self.set(key, json.dumps(value))
