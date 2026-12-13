"""Pending follow requests visible to the signed-in target account."""

from typing import Any

from services.backend import SupabaseBackend


class FollowRequestService:
    def __init__(self, backend: SupabaseBackend):
        self.api = backend

    def _column(self, table: str, *candidates: str) -> str:
        columns = self.api.schema.get(table, set())
        return next((name for name in candidates if name in columns), candidates[0])

    async def pending(self, user_id: str) -> list[dict[str, Any]]:
        requester_col = self._column("follow_requests", "requester_id", "requester_user_id", "from_user_id")
        target_col = self._column("follow_requests", "target_id", "target_user_id", "recipient_id")
        order = "created_at.desc" if "created_at" in self.api.schema.get("follow_requests", set()) else None
        rows = await self.api.select(
            "follow_requests",
            filters={target_col: f"eq.{user_id}"},
            order=order,
            limit=100,
        )
        for row in rows:
            row["requester_id"] = str(row.get(requester_col, ""))
        ids = list(dict.fromkeys(row["requester_id"] for row in rows if row["requester_id"]))
        profiles = {}
        if ids:
            profiles = {
                str(row.get("id")): row
                for row in await self.api.select(
                    "profiles", filters={"id": f"in.({','.join(ids)})"}, limit=len(ids)
                )
            }
        for row in rows:
            row["requester"] = profiles.get(row["requester_id"], {})
        return rows
