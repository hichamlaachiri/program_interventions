"""Telegram Bot for converting Moroccan Darija voice notes (and text) directly into M6 rows.

Uses only Python's standard library (urllib) — no extra dependencies required.
Each voice note (or text message) sent to the bot is parsed by Gemini against the live
M6 dataset and turned into 1 structured M6 row with inline approval or auto-append.
"""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable

from src.ai_service import AISettings, ParsedVoiceRow, parse_voice_or_text_to_m6_row
from src.excel_service import append_rows_to_m6, load_m6_dataset
from src.models import InterventionRow, M6Dataset


@dataclass
class TelegramConfig:
    bot_token: str = ""
    allowed_user_ids: list[int] = field(default_factory=list)
    auto_append: bool = False
    send_to_desktop_preview: bool = True


def parse_allowed_ids(raw: str) -> list[int]:
    """Parse comma/space-separated Telegram numeric user IDs."""
    ids: list[int] = []
    for part in raw.replace(";", ",").replace(" ", ",").split(","):
        cleaned = part.strip()
        if cleaned.lstrip("-").isdigit():
            ids.append(int(cleaned))
    return ids


class TelegramApiClient:
    """Minimal stdlib client for the Telegram Bot HTTP API."""

    def __init__(self, bot_token: str) -> None:
        self.bot_token = bot_token.strip()
        self.base_url = f"https://api.telegram.org/bot{self.bot_token}"
        self.file_base_url = f"https://api.telegram.org/file/bot{self.bot_token}"

    def _call(self, method: str, payload: dict[str, Any] | None = None, timeout: int = 35) -> dict[str, Any]:
        url = f"{self.base_url}/{method}"
        data = json.dumps(payload or {}).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            parsed = json.loads(resp.read().decode("utf-8", errors="replace"))
        if not parsed.get("ok"):
            raise RuntimeError(f"Telegram API error ({method}): {parsed}")
        return parsed

    def get_me(self) -> dict[str, Any]:
        return self._call("getMe", timeout=15)["result"]

    def get_updates(self, offset: int | None = None, timeout: int = 20) -> list[dict[str, Any]]:
        payload: dict[str, Any] = {"timeout": timeout, "allowed_updates": ["message", "callback_query"]}
        if offset is not None:
            payload["offset"] = offset
        return self._call("getUpdates", payload=payload, timeout=timeout + 10)["result"]

    def send_message(
        self,
        chat_id: int,
        text: str,
        reply_markup: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"chat_id": chat_id, "text": text}
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup
        return self._call("sendMessage", payload=payload, timeout=15)["result"]

    def edit_message_text(
        self,
        chat_id: int,
        message_id: int,
        text: str,
        reply_markup: dict[str, Any] | None = None,
    ) -> None:
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
        }
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup
        self._call("editMessageText", payload=payload, timeout=15)

    def answer_callback_query(self, callback_query_id: str, text: str = "") -> None:
        payload: dict[str, Any] = {"callback_query_id": callback_query_id}
        if text:
            payload["text"] = text
        try:
            self._call("answerCallbackQuery", payload=payload, timeout=10)
        except Exception:  # noqa: BLE001
            pass

    def download_file_bytes(self, file_id: str) -> bytes:
        file_info = self._call("getFile", payload={"file_id": file_id}, timeout=15)["result"]
        file_path = file_info["file_path"]
        url = f"{self.file_base_url}/{urllib.parse.quote(file_path)}"
        with urllib.request.urlopen(url, timeout=30) as resp:
            return resp.read()


def format_row_preview_message(parsed: ParsedVoiceRow, header: str = "New M6 Row Preview") -> str:
    r = parsed.row
    lines = [
        f"📋 {header}",
        f"• Date: {r.date_code}",
        f"• Programmer: {r.programmer}",
        f"• Project: {r.project}",
        f"• Family: {r.family}",
        f"• Shift: {r.shift}",
        f"• Equipment: {r.equipment}",
        f"• Issue: {r.issue_description}",
        f"• Intervention: {r.intervention_description}",
        f"• Time: {r.time_minutes} min | Timing: (blank) | Maint: {r.maintenance_resp}",
    ]
    if parsed.transcript:
        lines.append(f"\n🗣️ Heard: {parsed.transcript}")
    return "\n".join(lines)


class TelegramM6BotRunner:
    """Long-polling Telegram bot converting each Darija voice note into an M6 row."""

    def __init__(
        self,
        *,
        tg_config: TelegramConfig,
        ai_settings: AISettings,
        get_dataset: Callable[[], M6Dataset],
        get_excel_path: Callable[[], str],
        get_default_programmer: Callable[[], str],
        get_default_shift: Callable[[], str],
        on_log: Callable[[str], None] | None = None,
        on_row_preview: Callable[[InterventionRow], None] | None = None,
        on_row_saved: Callable[[list[int]], None] | None = None,
    ) -> None:
        self.tg_config = tg_config
        self.ai_settings = ai_settings
        self.get_dataset = get_dataset
        self.get_excel_path = get_excel_path
        self.get_default_programmer = get_default_programmer
        self.get_default_shift = get_default_shift
        self.on_log = on_log or (lambda _msg: None)
        self.on_row_preview = on_row_preview
        self.on_row_saved = on_row_saved

        self.client = TelegramApiClient(tg_config.bot_token)
        self.stop_event = threading.Event()
        self._pending_drafts: dict[str, ParsedVoiceRow] = {}
        self._offset: int | None = None

    def stop(self) -> None:
        self.stop_event.set()

    def _is_authorized(self, user_id: int | None) -> bool:
        if not self.tg_config.allowed_user_ids:
            return True
        return user_id is not None and user_id in self.tg_config.allowed_user_ids

    def run_forever(self) -> None:
        me = self.client.get_me()
        bot_username = me.get("username", "M6Bot")
        self.on_log(f"Telegram bot @{bot_username} connected and listening for Darija voice notes...")

        while not self.stop_event.is_set():
            try:
                updates = self.client.get_updates(offset=self._offset, timeout=15)
                for upd in updates:
                    self._offset = int(upd["update_id"]) + 1
                    if "message" in upd:
                        self._handle_message(upd["message"])
                    elif "callback_query" in upd:
                        self._handle_callback(upd["callback_query"])
            except urllib.error.URLError as exc:
                if not self.stop_event.is_set():
                    self.on_log(f"Telegram network hiccup: {exc.reason}. Retrying in 4s...")
                    self.stop_event.wait(4)
            except Exception as exc:  # noqa: BLE001
                if not self.stop_event.is_set():
                    self.on_log(f"Telegram polling error: {exc}. Retrying in 4s...")
                    self.stop_event.wait(4)

        self.on_log("Telegram bot stopped.")

    def _handle_message(self, message: dict[str, Any]) -> None:
        chat_id = int(message["chat"]["id"])
        user = message.get("from") or {}
        user_id = user.get("id")

        text = str(message.get("text") or "").strip()
        if text.lower().startswith("/id"):
            self.client.send_message(chat_id, f"Your Telegram User ID is: {user_id}")
            return

        if not self._is_authorized(user_id):
            self.client.send_message(
                chat_id,
                f"⛔ Unauthorized (User ID: {user_id}). Add this ID in Telegram Settings.",
            )
            return

        if text.lower().startswith(("/start", "/help")):
            self.client.send_message(
                chat_id,
                "👋 M6 Shopfloor Voice Bot Ready!\n\n"
                "Send a voice note (or text) in Darija with the details (Project, Family, Equipment, "
                "Issue, Fix, Time) — each audio becomes 1 M6 row in natural B1 English.\n\n"
                f"Your User ID: {user_id}",
            )
            return

        voice = message.get("voice")
        audio = message.get("audio")
        if not voice and not audio and not text:
            return

        status_msg = self.client.send_message(
            chat_id,
            "🎙️ Listening & matching with M6 data..." if (voice or audio) else "🤖 Extracting M6 row...",
        )
        status_msg_id = int(status_msg["message_id"])

        try:
            audio_bytes: bytes | None = None
            audio_mime = "audio/ogg"
            if voice:
                audio_bytes = self.client.download_file_bytes(voice["file_id"])
                audio_mime = str(voice.get("mime_type") or "audio/ogg")
            elif audio:
                audio_bytes = self.client.download_file_bytes(audio["file_id"])
                audio_mime = str(audio.get("mime_type") or "audio/mpeg")

            dataset = self.get_dataset()
            parsed = parse_voice_or_text_to_m6_row(
                dataset=dataset,
                ai_settings=self.ai_settings,
                default_programmer=self.get_default_programmer(),
                default_shift=self.get_default_shift(),
                audio_bytes=audio_bytes,
                audio_mime=audio_mime,
                text_message="" if audio_bytes else text,
            )

            if self.tg_config.auto_append:
                excel_path = self.get_excel_path()
                written = append_rows_to_m6(excel_path, [parsed.row])
                if self.on_row_saved:
                    self.on_row_saved(written)
                row_num = written[0] if written else "?"
                self.client.edit_message_text(
                    chat_id,
                    status_msg_id,
                    format_row_preview_message(parsed, header=f"✅ Auto-Saved to M6 (Row {row_num})"),
                )
                self.on_log(f"Telegram voice -> auto-saved to M6 row {row_num}.")
            else:
                draft_id = uuid.uuid4().hex[:10]
                self._pending_drafts[draft_id] = parsed
                if self.tg_config.send_to_desktop_preview and self.on_row_preview:
                    self.on_row_preview(parsed.row)
                markup = {
                    "inline_keyboard": [
                        [
                            {"text": "✅ Append to M6", "callback_data": f"append:{draft_id}"},
                            {"text": "❌ Cancel", "callback_data": f"cancel:{draft_id}"},
                        ]
                    ]
                }
                self.client.edit_message_text(
                    chat_id,
                    status_msg_id,
                    format_row_preview_message(parsed),
                    reply_markup=markup,
                )
                self.on_log(
                    f"Telegram voice parsed -> {parsed.row.project} / {parsed.row.family} / {parsed.row.equipment}."
                )
        except Exception as exc:  # noqa: BLE001
            self.client.edit_message_text(
                chat_id,
                status_msg_id,
                f"❌ Failed to process audio:\n{exc}",
            )
            self.on_log(f"Telegram voice processing error: {exc}")

    def _handle_callback(self, callback_query: dict[str, Any]) -> None:
        cb_id = str(callback_query["id"])
        data = str(callback_query.get("data") or "")
        msg = callback_query.get("message") or {}
        chat_id = int(msg["chat"]["id"])
        message_id = int(msg["message_id"])
        user_id = (callback_query.get("from") or {}).get("id")

        if not self._is_authorized(user_id):
            self.client.answer_callback_query(cb_id, "Unauthorized")
            return

        if ":" not in data:
            self.client.answer_callback_query(cb_id)
            return

        action, draft_id = data.split(":", 1)
        parsed = self._pending_drafts.pop(draft_id, None)
        if parsed is None:
            self.client.answer_callback_query(cb_id, "Draft expired or already handled.")
            return

        if action == "cancel":
            self.client.answer_callback_query(cb_id, "Cancelled")
            self.client.edit_message_text(chat_id, message_id, "❌ Intervention draft cancelled.")
            return

        if action == "append":
            self.client.answer_callback_query(cb_id, "Saving to M6...")
            try:
                excel_path = self.get_excel_path()
                written = append_rows_to_m6(excel_path, [parsed.row])
                if self.on_row_saved:
                    self.on_row_saved(written)
                row_num = written[0] if written else "?"
                self.client.edit_message_text(
                    chat_id,
                    message_id,
                    format_row_preview_message(parsed, header=f"✅ Appended to M6 (Row {row_num})"),
                )
                self.on_log(f"Telegram draft approved -> appended to M6 row {row_num}.")
            except Exception as exc:  # noqa: BLE001
                # Restore draft so user can retry
                self._pending_drafts[draft_id] = parsed
                markup = {
                    "inline_keyboard": [
                        [
                            {"text": "🔄 Retry Append to M6", "callback_data": f"append:{draft_id}"},
                            {"text": "❌ Cancel", "callback_data": f"cancel:{draft_id}"},
                        ]
                    ]
                }
                self.client.edit_message_text(
                    chat_id,
                    message_id,
                    f"{format_row_preview_message(parsed)}\n\n⚠️ Save failed: {exc}",
                    reply_markup=markup,
                )
                self.on_log(f"Telegram append failed: {exc}")


def run_standalone_telegram_bot() -> None:
    """Entry point for running the Telegram Voice Bot headless using settings.json."""
    from src.config import DEFAULT_EXCEL_PATH, load_settings

    settings = load_settings()
    token = str(settings.get("telegram_bot_token", "")).strip()
    if not token:
        print("ERROR: telegram_bot_token is not set in settings.json.")
        print("Open the desktop app -> click 'Telegram Bot' / 'TG Settings' to save your Bot Token first.")
        return

    excel_path = str(settings.get("excel_path", DEFAULT_EXCEL_PATH))
    print(f"Loading M6 dataset from: {excel_path}")
    dataset = load_m6_dataset(excel_path)
    print(f"M6 loaded={dataset.loaded}, total_rows={dataset.total_rows}, last_row={dataset.last_data_row}")

    ai_settings = AISettings(
        provider=str(settings.get("ai_provider", "Gemini (Google AI Studio)")),
        api_key=str(settings.get("ai_api_key", "")),
        model=str(settings.get("ai_model", "gemini-2.5-flash")),
        custom_url=str(settings.get("ai_custom_url", "")),
    )
    tg_config = TelegramConfig(
        bot_token=token,
        allowed_user_ids=parse_allowed_ids(str(settings.get("telegram_allowed_ids", ""))),
        auto_append=bool(settings.get("telegram_auto_append", False)),
        send_to_desktop_preview=False,
    )

    runner = TelegramM6BotRunner(
        tg_config=tg_config,
        ai_settings=ai_settings,
        get_dataset=lambda: dataset,
        get_excel_path=lambda: excel_path,
        get_default_programmer=lambda: str(settings.get("last_programmer", "HICHAM LACHIRI")),
        get_default_shift=lambda: str(settings.get("last_shift", "Morning")),
        on_log=lambda msg: print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True),
    )
    try:
        runner.run_forever()
    except KeyboardInterrupt:
        runner.stop()
