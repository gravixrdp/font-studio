"""A fake Telegram Bot API served through httpx.MockTransport.

It speaks the real wire format: the client posts form data (or multipart) to
/bot<token>/<method> and gets back the JSON envelope Telegram would return.
"""

from __future__ import annotations

import json
import time
import urllib.parse
from typing import Any

import httpx


class FakeTelegram:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.next_message_id = 1000
        self.updates: list[dict[str, Any]] = []
        self.blocked: set[int] = set()
        self.me = {
            "id": 900001,
            "is_bot": True,
            "first_name": "Font Studio",
            "username": "font_studio_bot",
        }
        self.fail_edits = False

    # ---- transport -------------------------------------------------------
    def handler(self, request: httpx.Request) -> httpx.Response:
        method = request.url.path.rsplit("/", 1)[-1]
        content_type = request.headers.get("content-type", "")
        if "multipart/form-data" in content_type:
            body = request.content.decode("utf-8", "replace")
            params: dict[str, Any] = {"_multipart": len(request.content), "_body": body}
        else:
            parsed = urllib.parse.parse_qs(
                request.content.decode("utf-8"), keep_blank_values=True
            )
            params = {key: values[0] for key, values in parsed.items()}
        self.calls.append((method, params))
        result = self.dispatch(method, params)
        if isinstance(result, httpx.Response):
            return result
        return httpx.Response(200, json={"ok": True, "result": result})

    def dispatch(self, method: str, params: dict[str, Any]) -> Any:
        if method == "getMe":
            return self.me
        if method == "getUpdates":
            batch, self.updates = self.updates, []
            return batch
        if method in {"sendMessage", "copyMessage", "sendDocument"}:
            target = int(params.get("chat_id") or 0)
            if target in self.blocked:
                return httpx.Response(
                    403,
                    json={
                        "ok": False,
                        "error_code": 403,
                        "description": "Forbidden: bot was blocked by the user",
                    },
                )
            self.next_message_id += 1
            return {
                "message_id": self.next_message_id,
                "date": int(time.time()),
                "chat": {"id": target, "type": "private"},
                "text": params.get("text", ""),
            }
        if method == "editMessageText":
            if self.fail_edits:
                return httpx.Response(
                    400,
                    json={"ok": False, "error_code": 400, "description": "message is not modified"},
                )
            self.next_message_id += 1
            return {
                "message_id": int(params.get("message_id") or 0),
                "date": int(time.time()),
                "text": params.get("text", ""),
            }
        return True

    # ---- inspection ------------------------------------------------------
    def methods(self) -> list[str]:
        return [method for method, _ in self.calls]

    def of(self, method: str) -> list[dict[str, Any]]:
        return [params for name, params in self.calls if name == method]

    def texts(self, method: str = "sendMessage") -> list[str]:
        return [params.get("text", "") for params in self.of(method)]

    def last_keyboard(self) -> dict[str, Any] | None:
        for params in reversed(self.of("sendMessage")):
            if "reply_markup" in params:
                return json.loads(params["reply_markup"])
        return None

    def clear(self) -> None:
        self.calls.clear()


# ---- update builders -----------------------------------------------------
def _sender(user_id: int, username: str | None = "tester", first_name: str = "Tester") -> dict:
    return {
        "id": user_id,
        "is_bot": False,
        "first_name": first_name,
        "username": username,
    }


def message_update(
    update_id: int,
    user_id: int,
    text: str,
    *,
    username: str | None = "tester",
    first_name: str = "Tester",
    message_id: int | None = None,
) -> dict[str, Any]:
    return {
        "update_id": update_id,
        "message": {
            "message_id": message_id or update_id,
            "from": _sender(user_id, username, first_name),
            "chat": {"id": user_id, "type": "private"},
            "date": int(time.time()),
            "text": text,
        },
    }


def callback_update(
    update_id: int,
    user_id: int,
    data: str,
    *,
    message_id: int = 1000,
    username: str | None = "tester",
) -> dict[str, Any]:
    return {
        "update_id": update_id,
        "callback_query": {
            "id": f"cb-{update_id}",
            "from": _sender(user_id, username),
            "message": {
                "message_id": message_id,
                "chat": {"id": user_id, "type": "private"},
                "date": int(time.time()),
            },
            "chat_instance": "test-instance",
            "data": data,
        },
    }
