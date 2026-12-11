from __future__ import annotations

import asyncio
import threading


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

    def send_approval_sync(self, pending_id: int, text: str) -> None:
        if not self.settings.telegram_bot_token or not self.settings.telegram_chat_id:
            raise RuntimeError("Telegram bot token and chat ID are required")
        from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup

        async def send():
            keyboard = InlineKeyboardMarkup([[
                InlineKeyboardButton("Approve", callback_data=f"approve:{pending_id}"),
                InlineKeyboardButton("Edit", callback_data=f"edit:{pending_id}"),
                InlineKeyboardButton("Reject", callback_data=f"reject:{pending_id}"),
            ]])
            await Bot(self.settings.telegram_bot_token).send_message(
                chat_id=self.settings.telegram_chat_id,
                text=text,
                reply_markup=keyboard,
            )

        asyncio.run(send())

    def start_listener(self, db, router) -> None:
        if not self.settings.telegram_bot_token or not self.settings.telegram_chat_id:
            raise RuntimeError("Telegram bot token and chat ID are required")
        from telegram import Update
        from telegram.ext import ApplicationBuilder, CallbackQueryHandler, ContextTypes

        async def callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
            query = update.callback_query
            if not query:
                return
            if str(query.from_user.id) != str(self.settings.telegram_chat_id):
                await query.answer("Unauthorized", show_alert=True)
                return
            action, pending_id_text = query.data.split(":", 1)
            pending_id = int(pending_id_text)
            pending = next((row for row in db.list_pending() if row["id"] == pending_id), None)
            if not pending:
                await query.answer("Pending action not found", show_alert=True)
                return
            if action == "reject":
                db.update_pending(pending_id, "rejected")
                await query.edit_message_text("Notice rejected.")
            elif action == "edit":
                db.update_pending(pending_id, "awaiting_edit")
                await query.edit_message_text("Send corrected notice JSON, or reject this action.")
            else:
                db.update_pending(pending_id, "approved")
                await query.edit_message_text("Notice approved.")

        application = ApplicationBuilder().token(self.settings.telegram_bot_token).build()
        application.add_handler(CallbackQueryHandler(callback))

        def run():
            application.run_polling(drop_pending_updates=True)

        thread = threading.Thread(target=run, daemon=True)
        thread.start()
