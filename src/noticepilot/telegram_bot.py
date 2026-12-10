from __future__ import annotations

import asyncio


class FakeTelegramClient:
    def __init__(self):
        self.messages: list[str] = []

    async def send_message(self, text: str) -> None:
        self.messages.append(text)

    def send_sync(self, text: str) -> None:
        self.messages.append(text)


class TelegramClient:
    def __init__(self, settings):
        self.settings = settings

    def send_sync(self, text: str) -> None:
        if not self.settings.telegram_bot_token or not self.settings.telegram_chat_id:
            raise RuntimeError("Telegram bot token and chat ID are required")
        from telegram import Bot

        async def send():
            await Bot(self.settings.telegram_bot_token).send_message(chat_id=self.settings.telegram_chat_id, text=text)

        asyncio.run(send())
