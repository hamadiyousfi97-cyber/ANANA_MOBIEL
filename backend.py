
"""Supabase REST/Auth/Storage access using only the project's publishable key."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

import httpx2 as httpx

from services.response_shapes import rows_from_response


class BackendError(Exception):
    """A useful, user-safe Supabase error."""


class SupabaseBackend:
    def __init__(self, project_url: str = "", anon_key: str = ""):
        self.project_url = project_url.rstrip("/")
        self.anon_key = anon_key.strip()
        self.access_token = ""
        self.schema: dict[str, set[str]] = {}

    @property
    def configured(self) -> bool:
        return bool(self.project_url and self.anon_key)

    def set_session(self, access_token: str = "") -> None:
        self.access_token = access_token or ""

    def headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers = {
            "apikey": self.anon_key,
            "Authorization": f"Bearer {self.access_token or self.anon_key}",
            "Content-Type": "application/json",
        }
        if extra:
            headers.update(extra)
        return headers

    def endpoint(self, path: str) -> str:
        if not self.configured:
            raise BackendError(
                "Set your Supabase project URL and publishable key in Settings first."
            )
        return f"{self.project_url}{path}"

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        payload: Any = None,
        content: bytes | None = None,
        headers: dict[str, str] | None = None,
        prefer: str | None = None,
    ) -> Any:
        request_headers = self.headers(headers)

        if prefer:
            request_headers["Prefer"] = prefer

        try:
            async with httpx.AsyncClient(timeout=25) as client:
                response = await client.request(
                    method,
                    self.endpoint(path),
                    params=params,
                    json=payload if content is None else None,
                    content=content,
                    headers=request_headers,
                )

            if response.status_code >= 400:
                detail = ""

                try:
                    body = response.json()
                    detail = (
                        body.get("message")
                        or body.get("msg")
                        or body.get("error_description")
                        or str(body.get("error", ""))
                    )
                except Exception:
                    detail = response.text[:240]

                raise BackendError(
                    detail
                    or f"Supabase returned HTTP {response.status_code}."
                )

            if not response.content:
                return None

            try:
                return response.json()
            except Exception:
                return response.text

        except BackendError:
            raise

        except httpx.HTTPError as exc:
            raise BackendError(
                "Couldn't reach Supabase. Check your connection and project URL."
            ) from exc

    async def inspect_schema(self) -> dict[str, set[str]]:
        """Read PostgREST's exposed OpenAPI document; no schema is modified."""

        document = await self.request(
            "GET",
            "/rest/v1/",
            headers={"Accept": "application/openapi+json"},
        )

        discovered: dict[str, set[str]] = {}

        definitions = (
            document.get("definitions", {})
            if isinstance(document, dict)
            else {}
        )

        for table, definition in definitions.items():
            properties = (
                definition.get("properties", {})
                if isinstance(definition, dict)
                else {}
            )

            if properties:
                discovered[table] = set(properties)

        self.schema = discovered
        return discovered

    def compatible_payload(
        self,
        table: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        columns = self.schema.get(table)

        return {
            key: value
            for key, value in payload.items()
            if columns is None or key in columns
        }

    async def select(
        self,
        table: str,
        *,
        filters: dict[str, str] | None = None,
        order: str | None = None,
        limit: int = 30,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {
            "select": "*",
            "limit": limit,
        }

        if order:
            params["order"] = order

        params.update(filters or {})

        result = await self.request(
            "GET",
            f"/rest/v1/{table}",
            params=params,
        )

        return rows_from_response(result)

    async def insert(
        self,
        table: str,
        payload: dict[str, Any],
        *,
        returning: bool = True,
    ) -> dict[str, Any] | None:
        body = self.compatible_payload(table, payload)

        result = await self.request(
            "POST",
            f"/rest/v1/{table}",
            payload=body,
            prefer=(
                "return=representation"
                if returning
                else "return=minimal"
            ),
        )

        rows = rows_from_response(result)
        return rows[0] if rows else None

    async def update(
        self,
        table: str,
        payload: dict[str, Any],
        filters: dict[str, str],
    ) -> Any:
        body = self.compatible_payload(table, payload)

        if not body:
            raise BackendError(
                f"No compatible columns found for updating {table}."
            )

        if not filters:
            raise BackendError(
                "Update cancelled: a filter is required."
            )

        result = await self.request(
            "PATCH",
            f"/rest/v1/{table}",
            params={
                **filters,
                "select": "id",
            },
            payload=body,
            prefer="return=representation",
        )

        return result

    async def delete(
        self,
        table: str,
        filters: dict[str, str],
    ) -> Any:
        return await self.request(
            "DELETE",
            f"/rest/v1/{table}",
            params=filters,
            prefer="return=minimal",
        )

    async def rpc(
        self,
        function: str,
        payload: dict[str, Any],
    ) -> Any:
        return await self.request(
            "POST",
            f"/rest/v1/rpc/{function}",
            payload=payload,
        )

    async def upload(
        self,
        bucket: str,
        path: str,
        data: bytes,
        mime: str,
        create_signed_url: bool = True,
    ) -> str:
        print("ANANA PROJECT:", self.project_url)
        print("ANANA BUCKET:", bucket)
        print("ANANA STORAGE PATH:", path)

        await self.request(
            "POST",
            f"/storage/v1/object/{bucket}/{path}",
            content=data,
            headers={
                "Content-Type": mime,
                "x-upsert": "false",
            },
        )

        if bucket == "avatars":
            return (
                f"{self.project_url}/storage/v1/object/"
                f"public/{bucket}/{path}"
            )

        if not create_signed_url:
            return path

        return await self.signed_url(bucket, path)

    async def remove_storage_object(
        self,
        bucket: str,
        path: str,
    ) -> None:
        await self.request(
            "DELETE",
            f"/storage/v1/object/{bucket}",
            payload={"prefixes": [path]},
        )

    async def signed_url(
        self,
        bucket: str,
        path: str,
        expires_in: int = 3600,
    ) -> str:

        if path.startswith(("http://", "https://")):
            return path

        safe_bucket = quote(bucket, safe="")
        safe_path = quote(path.lstrip("/"), safe="/")

        signed = await self.request(
            "POST",
            f"/storage/v1/object/sign/{safe_bucket}/{safe_path}",
            payload={"expiresIn": expires_in},
        )

        signed_path = (
            signed.get("signedURL", "")
            if isinstance(signed, dict)
            else ""
        )

        if not signed_path:
            raise BackendError(
                "Supabase did not return a signed media URL."
            )

        if signed_path.startswith(("http://", "https://")):
            return signed_path

        if signed_path.startswith("/"):
            return f"{self.project_url}/storage/v1{signed_path}"

        return f"{self.project_url}/storage/v1/{signed_path}"
        