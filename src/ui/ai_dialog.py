"""Dark-mode AI Settings dialog for configuring Darija -> English AI rewrite."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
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

from src.ai_service import (
    AISettings,
    PROVIDER_CONFIGS,
    rewrite_intervention_with_ai,
)


class AISettingsDialog(QDialog):
    """Modal dialog to configure AI provider, API key, and model."""

    def __init__(self, current: AISettings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("AI Mode Settings (Darija -> Professional English)")
        self.setMinimumWidth(480)
        self._result_settings = AISettings(
            provider=current.provider,
            api_key=current.api_key,
            model=current.model,
            custom_url=current.custom_url,
        )
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 14)
        root.setSpacing(12)

        intro = QLabel(
            "Configure your AI provider to automatically rewrite Darija / rough shopfloor "
            "notes into short, professional English. Your API key is stored locally in settings.json."
        )
        intro.setWordWrap(True)
        intro.setObjectName("AppSubtitle")
        root.addWidget(intro)

        form = QFormLayout()
        form.setSpacing(10)

        self.provider_combo = QComboBox()
        self.provider_combo.addItems(list(PROVIDER_CONFIGS.keys()))
        idx = self.provider_combo.findText(self._result_settings.provider)
        if idx >= 0:
            self.provider_combo.setCurrentIndex(idx)
        self.provider_combo.currentTextChanged.connect(self._on_provider_changed)

        key_row = QHBoxLayout()
        key_row.setSpacing(6)
        self.api_key_edit = QLineEdit(self._result_settings.api_key)
        self.api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key_edit.setPlaceholderText("Paste API key (not needed for Ollama)")

        self.show_key_chk = QCheckBox("Show")
        self.show_key_chk.toggled.connect(self._on_toggle_show_key)
        key_row.addWidget(self.api_key_edit, 1)
        key_row.addWidget(self.show_key_chk)

        self.model_edit = QLineEdit(self._result_settings.model)
        self.custom_url_edit = QLineEdit(self._result_settings.custom_url)
        self.custom_url_edit.setPlaceholderText("Optional (leave blank for provider default)")

        form.addRow("Provider:", self.provider_combo)
        form.addRow("API Key:", key_row)
        form.addRow("Model:", self.model_edit)
        form.addRow("Custom Endpoint:", self.custom_url_edit)
        root.addLayout(form)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.test_btn = QPushButton("Test Connection")
        self.test_btn.clicked.connect(self._on_test)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)

        save_btn = QPushButton("Save Settings")
        save_btn.setObjectName("PrimaryButton")
        save_btn.clicked.connect(self._on_save)

        btn_row.addWidget(self.test_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(save_btn)
        root.addLayout(btn_row)

    def _on_provider_changed(self, provider: str) -> None:
        cfg = PROVIDER_CONFIGS.get(provider)
        if cfg:
            self.model_edit.setText(cfg["default_model"])

    def _on_toggle_show_key(self, checked: bool) -> None:
        self.api_key_edit.setEchoMode(
            QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
        )

    def get_settings(self) -> AISettings:
        return AISettings(
            provider=self.provider_combo.currentText().strip(),
            api_key=self.api_key_edit.text().strip(),
            model=self.model_edit.text().strip(),
            custom_url=self.custom_url_edit.text().strip(),
        )

    def _on_test(self) -> None:
        cfg = self.get_settings()
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            res = rewrite_intervention_with_ai(
                "printer mabghatch tprinti ticket f ROB 1",
                "bdlt ribbon u dert restart l spooler",
                cfg,
            )
        except Exception as exc:  # noqa: BLE001
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "AI Connection Failed", str(exc))
            return
        finally:
            if QApplication.overrideCursor() is not None:
                QApplication.restoreOverrideCursor()

        QMessageBox.information(
            self,
            "AI Connection Successful",
            "Test Darija rewrite succeeded:\n\n"
            f"Issue: {res.issue}\n"
            f"Intervention: {res.intervention}",
        )

    def _on_save(self) -> None:
        self._result_settings = self.get_settings()
        self.accept()
