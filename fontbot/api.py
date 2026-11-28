"""Thin async client over the Telegram Bot API (no framework dependency)."""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx

log = logging.getLogger(__name__)


class TelegramError(Exception):
    def __init__(self, method: str, code: int, description: str, parameters: dict | None = None):
        self.method = method
        self.code = code
        self.description = description
        self.parameters = parameters or {}
        super().__init__(f"{method} failed ({code}): {description}")

    @property
    def blocked(self) -> bool:
        return self.code == 403

    @property
    def retry_after(self) -> float:
        return float(self.parameters.get("retry_after", 0) or 0)


class TelegramAPI:
    def __init__(
        self,
        token: str,
        base_url: str = "https://api.telegram.org",
        transport: httpx.AsyncBaseTransport | None = None,
        timeout: float = 45.0,
    ) -> None:
        self.base = f"{base_url.rstrip('/')}/bot{token}/"
        self._client = httpx.AsyncClient(base_url=self.base, transport=transport, timeout=timeout)

    async def close(self) -> None:
        await self._client.aclose()

    async def call(
        self,
        method: str,
        params: dict[str, Any] | None = None,
        files: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> Any:
        payload: dict[str, Any] = {}
        for key, value in (params or {}).items():
            if value is None:
                continue
            payload[key] = json.dumps(value) if isinstance(value, (dict, list)) else value
        response = await self._client.post(method, data=payload, files=files, timeout=timeout)
        try:
            body = response.json()
        except ValueError:  # pragma: no cover - non-JSON reply from a proxy
            raise TelegramError(method, response.status_code, response.text[:200])
        if not body.get("ok"):
            raise TelegramError(
                method,
                int(body.get("error_code", response.status_code)),
                str(body.get("description", "unknown error")),
                body.get("parameters"),
            )
        return body.get("result")

    # ---- high level helpers ---------------------------------------------
    async def get_me(self) -> dict[str, Any]:
        return await self.call("getMe")

    async def get_updates(self, offset: int | None, timeout: int = 30) -> list[dict[str, Any]]:
        return await self.call(
            "getUpdates",
            {
                "offset": offset,
                "timeout": timeout,
                "allowed_updates": ["message", "callback_query"],
            },
            timeout=timeout + 10,
        )

    async def send_message(
        self,
        chat_id: int,
        text: str,
        keyboard: dict | None = None,
        parse_mode: str | None = "HTML",
        disable_preview: bool = True,
    ) -> dict[str, Any]:
        return await self.call(
            "sendMessage",
            {
                "chat_id": chat_id,
                "text": text,
                "parse_mode": parse_mode,
                "reply_markup": keyboard,
                "link_preview_options": {"is_disabled": True} if disable_preview else None,
            },
        )

    async def edit_message(
        self,
        chat_id: int,
        message_id: int,
        text: str,
        keyboard: dict | None = None,
    ) -> dict[str, Any] | None:
        try:
            return await self.call(
                "editMessageText",
                {
                    "chat_id": chat_id,
                    "message_id": message_id,
                    "text": text,
                    "parse_mode": "HTML",
                    "reply_markup": keyboard,
                    "link_preview_options": {"is_disabled": True},
                },
            )
        except TelegramError as exc:
            if "not modified" in exc.description.lower():
                return None
            raise

    async def delete_message(self, chat_id: int, message_id: int) -> None:
        try:
            await self.call("deleteMessage", {"chat_id": chat_id, "message_id": message_id})
        except TelegramError:
            pass

    async def answer_callback(self, callback_id: str, text: str | None = None, alert: bool = False) -> None:
        await self.call(
            "answerCallbackQuery",
            {"callback_query_id": callback_id, "text": text, "show_alert": alert},
        )

    async def send_document(
        self,
        chat_id: int,
        filename: str,
        data: bytes,
        caption: str | None = None,
    ) -> dict[str, Any]:
        return await self.call(
            "sendDocument",
            {"chat_id": chat_id, "caption": caption, "parse_mode": "HTML"},
            files={"document": (filename, data, "text/plain; charset=utf-8")},
        )

    async def copy_message(self, chat_id: int, from_chat_id: int, message_id: int) -> Any:
        return await self.call(
            "copyMessage",
            {"chat_id": chat_id, "from_chat_id": from_chat_id, "message_id": message_id},
        )

    async def set_my_commands(self, commands: list[dict[str, str]], scope: dict | None = None) -> None:
        await self.call("setMyCommands", {"commands": commands, "scope": scope})

    async def send_chat_action(self, chat_id: int, action: str = "typing") -> None:
        try:
            await self.call("sendChatAction", {"chat_id": chat_id, "action": action})
        except TelegramError:  # a failed typing indicator must never break a reply
            pass
