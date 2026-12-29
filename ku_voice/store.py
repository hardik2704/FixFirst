from __future__ import annotations

import uuid

from .brain import Call


class CallStore:
    def __init__(self) -> None:
        self.calls: dict[str, Call] = {}

    def new_id(self) -> str:
        return uuid.uuid4().hex[:12]

    def put(self, call: Call) -> None:
        self.calls[call.id] = call

    def get(self, call_id: str) -> Call | None:
        return self.calls.get(call_id)
