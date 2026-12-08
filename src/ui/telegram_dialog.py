"""Dark-mode Telegram Voice Bot Settings dialog."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.telegram_bot import TelegramApiClient, TelegramConfig, parse_allowed_ids


class TelegramSettingsDialog(QDialog):
    """Modal dialog for configuring the Telegram Darija Voice-to-M6 Bot."""

    def __init__(
        self,
        current: TelegramConfig,
        raw_allowed_ids: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Telegram Voice Bot Settings")
        self.setMinimumWidth(520)
        self._current = current
        self._raw_allowed_ids = raw_allowed_ids or ", ".join(
            str(uid) for uid in current.allowed_user_ids
        )
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 14)
        root.setSpacing(12)

        guide = QLabel(
            "Send Darija voice notes to your Telegram bot — each audio is recognized by Gemini "
            "using your M6 data and converted into 1 M6 row.\n"
            "Setup: open @BotFather in Telegram -> send /newbot -> paste the Bot Token below."
        )
        guide.setWordWrap(True)
        guide.setObjectName("AppSubtitle")
        root.addWidget(guide)

        form = QFormLayout()
        form.setSpacing(10)

        tok_row = QHBoxLayout()
        tok_row.setSpacing(6)
        self.token_edit = QLineEdit(self._current.bot_token)
        self.token_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.token_edit.setPlaceholderText("123456789:AAH...")

        show_chk = QCheckBox("Show")
        show_chk.toggled.connect(
            lambda checked: self.token_edit.setEchoMode(
                QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
            )
        )
        tok_row.addWidget(self.token_edit, 1)
        tok_row.addWidget(show_chk)

        self.allowed_edit = QLineEdit(self._raw_allowed_ids)
        self.allowed_edit.setPlaceholderText(
            "Optional: your Telegram User ID (send /id to the bot to see it)"
        )

        self.auto_append_chk = QCheckBox(
            "Auto-append directly to M6 without clicking Confirm in Telegram"
        )
        self.auto_append_chk.setChecked(self._current.auto_append)

        self.desktop_preview_chk = QCheckBox(
            "Also add incoming voice rows to the Desktop Preview table"
        )
        self.desktop_preview_chk.setChecked(self._current.send_to_desktop_preview)

        form.addRow("Bot Token:", tok_row)
        form.addRow("Allowed User IDs:", self.allowed_edit)
        form.addRow("", self.auto_append_chk)
        form.addRow("", self.desktop_preview_chk)
        root.addLayout(form)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        test_btn = QPushButton("Test Bot Token")
        test_btn.clicked.connect(self._on_test)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)

        save_btn = QPushButton("Save Settings")
        save_btn.setObjectName("PrimaryButton")
        save_btn.clicked.connect(self.accept)

        btn_row.addWidget(test_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(save_btn)
        root.addLayout(btn_row)

    def get_config(self) -> tuple[TelegramConfig, str]:
        raw_ids = self.allowed_edit.text().strip()
        cfg = TelegramConfig(
            bot_token=self.token_edit.text().strip(),
            allowed_user_ids=parse_allowed_ids(raw_ids),
            auto_append=self.auto_append_chk.isChecked(),
            send_to_desktop_preview=self.desktop_preview_chk.isChecked(),
        )
        return cfg, raw_ids

    def _on_test(self) -> None:
        token = self.token_edit.text().strip()
        if not token:
            QMessageBox.warning(self, "Missing Token", "Please paste your Telegram Bot Token first.")
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            me = TelegramApiClient(token).get_me()
        except Exception as exc:  # noqa: BLE001
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Telegram Connection Failed", str(exc))
            return
        finally:
            if QApplication.overrideCursor() is not None:
                QApplication.restoreOverrideCursor()

        QMessageBox.information(
            self,
            "Telegram Bot Connected",
            f"Connected successfully to @{me.get('username')} ({me.get('first_name')})!\n\n"
            "Save settings and click 'Start Telegram Bot' to begin sending Darija voice notes.",
        )
