"""Main PySide6 window for M6 Shopfloor Intervention Generator & Tracker."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from PySide6.QtCore import QDate, QThread, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.ai_service import (
    AISettings,
    DEFAULT_AI_PROVIDER,
    RewriteResult,
    rewrite_intervention_with_ai,
)
from src.config import (
    APP_TITLE,
    DEFAULT_EXCEL_PATH,
    SHAREPOINT_DIRECT_URL,
    SHAREPOINT_URL,
    load_settings,
    save_settings,
)
from src.excel_service import (
    append_rows_to_m6,
    build_seed_dataset,
    format_rows_for_sharepoint,
    load_m6_dataset,
)
from src.generator import InterventionGenerator, _is_hardware_text
from src.models import InterventionRow, M6Dataset, format_wk_date, parse_wk_date
from src.sharepoint_excel import is_sharepoint_url
from src.telegram_bot import TelegramConfig, TelegramM6BotRunner, parse_allowed_ids
from src.ui.ai_dialog import AISettingsDialog
from src.ui.telegram_dialog import TelegramSettingsDialog
from src.ui.widgets import MultiSelectComboBox


class _TelegramBotThread(QThread):
    """Background thread running the Telegram Darija Voice-to-M6 Bot."""

    logMessage = Signal(str)
    rowReceived = Signal(object)  # InterventionRow
    rowsSaved = Signal(list)  # list[int]
    botStopped = Signal()

    def __init__(self, runner: TelegramM6BotRunner) -> None:
        super().__init__()
        self.runner = runner
        self.runner.on_log = self.logMessage.emit
        self.runner.on_row_preview = self.rowReceived.emit
        self.runner.on_row_saved = self.rowsSaved.emit

    def run(self) -> None:
        try:
            self.runner.run_forever()
        except Exception as exc:  # noqa: BLE001
            self.logMessage.emit(f"Telegram bot error: {exc}")
        finally:
            self.botStopped.emit()

    def stop_bot(self) -> None:
        self.runner.stop()


class _LoadDatasetWorker(QThread):
    """Background thread for loading local or SharePoint M6 dataset without freezing UI."""

    loaded = Signal(object, str)  # (M6Dataset, path)

    def __init__(self, path: str) -> None:
        super().__init__()
        self._path = path

    def run(self) -> None:
        ds = load_m6_dataset(self._path)
        self.loaded.emit(ds, self._path)


class _AIRewriteWorker(QThread):
    """Background thread for non-blocking AI Darija -> English rewrites."""

    succeeded = Signal(object)  # list[tuple[int | None, RewriteResult]]
    failed = Signal(str)

    def __init__(
        self,
        tasks: list[tuple[int | None, str, str, dict[str, str]]],
        ai_settings: AISettings,
    ) -> None:
        super().__init__()
        self._tasks = tasks
        self._ai_settings = ai_settings

    def run(self) -> None:
        results: list[tuple[int | None, RewriteResult]] = []
        try:
            for row_idx, raw_issue, raw_intervention, ctx in self._tasks:
                res = rewrite_intervention_with_ai(
                    raw_issue,
                    raw_intervention,
                    self._ai_settings,
                    context=ctx,
                )
                results.append((row_idx, res))
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))
            return
        self.succeeded.emit(results)


PREVIEW_COLUMNS = [
    "Select",
    "Date",
    "Programmer",
    "Project",
    "Family",
    "Shift",
    "Equipment",
    "Issue Description",
    "Intervention / Root Cause Description",
    "Time",
    "Timing",
    "Maint. Resp (Y/N)",
    "Actions",
]


class MainWindow(QMainWindow):
    """Primary desktop window for generating, previewing, and saving M6 interventions."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_TITLE)
        self.resize(1440, 860)
        self.setMinimumSize(1100, 680)

        self.settings = load_settings()
        initial_path = self.settings.get("excel_path", DEFAULT_EXCEL_PATH)
        if is_sharepoint_url(initial_path):
            self.dataset: M6Dataset = build_seed_dataset(
                source_path=initial_path,
                error_message="Connecting to SharePoint M6...",
            )
        else:
            self.dataset = load_m6_dataset(initial_path)
        self.generator = InterventionGenerator(self.dataset)
        self.ai_settings = AISettings(
            provider=str(self.settings.get("ai_provider", DEFAULT_AI_PROVIDER)),
            api_key=str(self.settings.get("ai_api_key", "")),
            model=str(self.settings.get("ai_model", "gemini-2.5-flash")),
            custom_url=str(self.settings.get("ai_custom_url", "")),
        )
        self._ai_worker: _AIRewriteWorker | None = None
        self.tg_allowed_ids_raw: str = str(self.settings.get("telegram_allowed_ids", ""))
        self.tg_config = TelegramConfig(
            bot_token=str(self.settings.get("telegram_bot_token", "")),
            allowed_user_ids=parse_allowed_ids(self.tg_allowed_ids_raw),
            auto_append=bool(self.settings.get("telegram_auto_append", False)),
            send_to_desktop_preview=bool(self.settings.get("telegram_desktop_preview", True)),
        )
        self._telegram_thread: _TelegramBotThread | None = None
        self._load_worker: _LoadDatasetWorker | None = None
        self.preview_rows: list[InterventionRow] = []
        self._syncing_date = False
        self._updating_table = False

        self._build_ui()
        self._populate_controls_from_dataset()
        self._update_status_badge()

        if is_sharepoint_url(initial_path):
            self.statusBar().showMessage("Connecting to SharePoint M6 via Excel Desktop...")
            QTimer.singleShot(150, self._on_reload_excel)

    def _build_ui(self) -> None:
        central = QWidget(self)
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(16, 14, 16, 12)
        root.setSpacing(12)

        # --- Header ---
        header_row = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)

        title_lbl = QLabel(APP_TITLE)
        title_lbl.setObjectName("AppTitle")
        subtitle_lbl = QLabel(
            "Smart shopfloor intervention generator & Excel tracker for worksheet M6"
        )
        subtitle_lbl.setObjectName("AppSubtitle")
        title_box.addWidget(title_lbl)
        title_box.addWidget(subtitle_lbl)

        self.status_badge = QLabel()
        self.status_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)

        header_row.addLayout(title_box, 1)
        header_row.addWidget(self.status_badge, 0, Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(header_row)

        # --- Excel Path & SharePoint Card ---
        file_card = QFrame()
        file_card.setObjectName("Card")
        file_layout = QHBoxLayout(file_card)
        file_layout.setContentsMargins(12, 10, 12, 10)
        file_layout.setSpacing(8)

        path_lbl = QLabel("Tracker (SharePoint / Local):")
        path_lbl.setObjectName("FieldLabel")
        self.excel_path_edit = QLineEdit(
            self.settings.get("excel_path", DEFAULT_EXCEL_PATH)
        )
        self.excel_path_edit.setPlaceholderText(SHAREPOINT_DIRECT_URL)

        self.use_sp_btn = QPushButton("Use SharePoint")
        self.use_sp_btn.setToolTip(f"Switch directly to live SharePoint file:\n{SHAREPOINT_DIRECT_URL}")
        self.use_sp_btn.clicked.connect(self._on_use_sharepoint)

        self.browse_btn = QPushButton("Browse Local...")
        self.browse_btn.clicked.connect(self._on_browse_excel)

        self.reload_btn = QPushButton("Reload M6")
        self.reload_btn.clicked.connect(self._on_reload_excel)

        self.sharepoint_btn = QPushButton("Open in Browser")
        self.sharepoint_btn.setObjectName("SharePointButton")
        self.sharepoint_btn.clicked.connect(self._on_open_sharepoint)

        file_layout.addWidget(path_lbl)
        file_layout.addWidget(self.excel_path_edit, 1)
        file_layout.addWidget(self.use_sp_btn)
        file_layout.addWidget(self.browse_btn)
        file_layout.addWidget(self.reload_btn)
        file_layout.addWidget(self.sharepoint_btn)
        root.addWidget(file_card)

        # --- Top Control Panel Card ---
        ctrl_card = QFrame()
        ctrl_card.setObjectName("Card")
        ctrl_outer = QVBoxLayout(ctrl_card)
        ctrl_outer.setContentsMargins(14, 12, 14, 12)
        ctrl_outer.setSpacing(10)

        ctrl_title = QLabel("INTERVENTION PARAMETERS")
        ctrl_title.setObjectName("SectionTitle")
        ctrl_outer.addWidget(ctrl_title)

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(8)

        # Row 0: Date (WKxx-d + Date Picker), Programmer, Shift
        date_lbl = QLabel("Date (WKxx-d)")
        date_lbl.setObjectName("FieldLabel")
        date_container = QHBoxLayout()
        date_container.setSpacing(6)
        self.wk_date_edit = QLineEdit(format_wk_date(date.today()))
        self.wk_date_edit.setFixedWidth(96)
        self.wk_date_edit.setToolTip("ISO week format: WK<week>-<day 1..7>, e.g. WK49-1")
        self.wk_date_edit.textChanged.connect(self._on_wk_text_changed)

        self.date_picker = QDateEdit(QDate.currentDate())
        self.date_picker.setCalendarPopup(True)
        self.date_picker.setDisplayFormat("yyyy-MM-dd")
        self.date_picker.dateChanged.connect(self._on_calendar_date_changed)

        today_btn = QPushButton("Today")
        today_btn.setFixedWidth(64)
        today_btn.clicked.connect(self._on_reset_today)

        date_container.addWidget(self.wk_date_edit)
        date_container.addWidget(self.date_picker, 1)
        date_container.addWidget(today_btn)

        prog_lbl = QLabel("Programmer")
        prog_lbl.setObjectName("FieldLabel")
        self.programmer_combo = QComboBox()
        self.programmer_combo.setEditable(True)

        shift_lbl = QLabel("Shift")
        shift_lbl.setObjectName("FieldLabel")
        self.shift_combo = QComboBox()
        self.shift_combo.setEditable(True)

        grid.addWidget(date_lbl, 0, 0)
        grid.addLayout(date_container, 1, 0)
        grid.addWidget(prog_lbl, 0, 1)
        grid.addWidget(self.programmer_combo, 1, 1)
        grid.addWidget(shift_lbl, 0, 2)
        grid.addWidget(self.shift_combo, 1, 2)

        # Row 2: Project (Multi-Select), Family (Multi-Select + All toggle), Equipment (Multi-Select + All toggle)
        proj_lbl = QLabel("Project (Multi-select)")
        proj_lbl.setObjectName("FieldLabel")
        self.project_combo = MultiSelectComboBox(placeholder="All Projects (Random)")
        self.project_combo.selectionChanged.connect(self._on_project_changed)

        fam_header = QHBoxLayout()
        fam_lbl = QLabel("Family (Multi-select)")
        fam_lbl.setObjectName("FieldLabel")
        self.all_families_chk = QCheckBox("All Families")
        self.all_families_chk.toggled.connect(self._refresh_family_options)
        fam_header.addWidget(fam_lbl)
        fam_header.addStretch(1)
        fam_header.addWidget(self.all_families_chk)

        self.family_combo = MultiSelectComboBox(placeholder="All Families (Random)")

        eq_header = QHBoxLayout()
        eq_lbl = QLabel("Equipment (Multi-select)")
        eq_lbl.setObjectName("FieldLabel")
        self.all_equipment_chk = QCheckBox("All Equipment")
        self.all_equipment_chk.toggled.connect(self._refresh_equipment_options)
        eq_header.addWidget(eq_lbl)
        eq_header.addStretch(1)
        eq_header.addWidget(self.all_equipment_chk)

        self.equipment_combo = MultiSelectComboBox(placeholder="All Equipment (Random)")

        grid.addWidget(proj_lbl, 2, 0)
        grid.addWidget(self.project_combo, 3, 0)
        grid.addLayout(fam_header, 2, 1)
        grid.addWidget(self.family_combo, 3, 1)
        grid.addLayout(eq_header, 2, 2)
        grid.addWidget(self.equipment_combo, 3, 2)

        # Row 4: Rows to Generate + Generate Button
        gen_bar = QHBoxLayout()
        gen_bar.setSpacing(10)

        rows_lbl = QLabel("Rows to Generate:")
        rows_lbl.setObjectName("FieldLabel")
        self.row_count_spin = QSpinBox()
        self.row_count_spin.setRange(1, 20)
        self.row_count_spin.setValue(int(self.settings.get("row_count", 3)))
        self.row_count_spin.setFixedWidth(72)

        rules_hint = QLabel(
            "Rules: Time sampled from M6 numeric values  |  Timing = blank  |  Maint. Resp = 80% N / 20% Y"
        )
        rules_hint.setObjectName("AppSubtitle")

        self.generate_btn = QPushButton("Generate Interventions")
        self.generate_btn.setObjectName("PrimaryButton")
        self.generate_btn.clicked.connect(self._on_generate)

        gen_bar.addWidget(rows_lbl)
        gen_bar.addWidget(self.row_count_spin)
        gen_bar.addWidget(rules_hint, 1)
        gen_bar.addWidget(self.generate_btn)

        ctrl_outer.addLayout(grid)
        ctrl_outer.addLayout(gen_bar)
        root.addWidget(ctrl_card)

        # --- AI Mode Card (Darija -> Short Professional English) ---
        ai_card = QFrame()
        ai_card.setObjectName("Card")
        ai_outer = QVBoxLayout(ai_card)
        ai_outer.setContentsMargins(14, 10, 14, 10)
        ai_outer.setSpacing(8)

        ai_header = QHBoxLayout()
        ai_title = QLabel("AI MODE  —  Write in Darija, Rewrite Short & Professional in English")
        ai_title.setObjectName("SectionTitle")

        self.ai_mode_chk = QCheckBox("Enable AI Mode")
        self.ai_mode_chk.setChecked(bool(self.settings.get("ai_mode_enabled", True)))
        self.ai_mode_chk.toggled.connect(self._on_toggle_ai_mode)

        self.ai_settings_btn = QPushButton("AI Settings")
        self.ai_settings_btn.clicked.connect(self._on_open_ai_settings)

        self.tg_toggle_btn = QPushButton("Start Telegram Bot")
        self.tg_toggle_btn.setObjectName("SharePointButton")
        self.tg_toggle_btn.setToolTip("Listen for Darija voice notes in Telegram -> 1 audio = 1 M6 row")
        self.tg_toggle_btn.clicked.connect(self._on_toggle_telegram_bot)

        self.tg_settings_btn = QPushButton("TG Settings")
        self.tg_settings_btn.clicked.connect(self._on_open_telegram_settings)

        ai_header.addWidget(ai_title, 1)
        ai_header.addWidget(self.ai_mode_chk)
        ai_header.addWidget(self.ai_settings_btn)
        ai_header.addWidget(self.tg_toggle_btn)
        ai_header.addWidget(self.tg_settings_btn)
        ai_outer.addLayout(ai_header)

        self.ai_input_widget = QWidget()
        ai_inputs = QHBoxLayout(self.ai_input_widget)
        ai_inputs.setContentsMargins(0, 0, 0, 0)
        ai_inputs.setSpacing(8)

        self.ai_issue_edit = QLineEdit()
        self.ai_issue_edit.setPlaceholderText(
            "Issue (Darija): e.g. printer mabghatch tprinti ticket f ROB 1..."
        )
        self.ai_issue_edit.returnPressed.connect(self._on_ai_rewrite_add)

        self.ai_intervention_edit = QLineEdit()
        self.ai_intervention_edit.setPlaceholderText(
            "Intervention / Fix (Darija, optional): e.g. bdlt ribbon u restartit spooler..."
        )
        self.ai_intervention_edit.returnPressed.connect(self._on_ai_rewrite_add)

        self.ai_rewrite_btn = QPushButton("AI Rewrite && Add Row")
        self.ai_rewrite_btn.setObjectName("AiButton")
        self.ai_rewrite_btn.clicked.connect(self._on_ai_rewrite_add)

        ai_inputs.addWidget(self.ai_issue_edit, 1)
        ai_inputs.addWidget(self.ai_intervention_edit, 1)
        ai_inputs.addWidget(self.ai_rewrite_btn)
        ai_outer.addWidget(self.ai_input_widget)
        self.ai_input_widget.setVisible(self.ai_mode_chk.isChecked())
        root.addWidget(ai_card)

        # --- Generated Preview Card ---
        preview_card = QFrame()
        preview_card.setObjectName("Card")
        preview_layout = QVBoxLayout(preview_card)
        preview_layout.setContentsMargins(14, 12, 14, 12)
        preview_layout.setSpacing(8)

        preview_header = QHBoxLayout()
        self.preview_title = QLabel("GENERATED PREVIEW (0 rows) — Double-click any cell to edit")
        self.preview_title.setObjectName("SectionTitle")

        self.ai_polish_btn = QPushButton("AI Polish Selected")
        self.ai_polish_btn.setObjectName("AiButton")
        self.ai_polish_btn.setToolTip(
            "Rewrite Issue & Intervention of all checked preview rows into short, professional English"
        )
        self.ai_polish_btn.clicked.connect(self._on_ai_polish_selected)

        select_all_btn = QPushButton("Select All")
        select_all_btn.clicked.connect(lambda: self._set_all_checked(True))
        deselect_all_btn = QPushButton("Deselect All")
        deselect_all_btn.clicked.connect(lambda: self._set_all_checked(False))
        clear_btn = QPushButton("Clear Preview")
        clear_btn.clicked.connect(self._on_clear_preview)

        preview_header.addWidget(self.preview_title, 1)
        preview_header.addWidget(self.ai_polish_btn)
        preview_header.addWidget(select_all_btn)
        preview_header.addWidget(deselect_all_btn)
        preview_header.addWidget(clear_btn)
        preview_layout.addLayout(preview_header)

        self.table = QTableWidget(0, len(PREVIEW_COLUMNS))
        self.table.setHorizontalHeaderLabels(PREVIEW_COLUMNS)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked
            | QAbstractItemView.EditTrigger.EditKeyPressed
        )
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(38)
        self.table.itemChanged.connect(self._on_table_item_changed)

        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        hdr.setStretchLastSection(False)
        col_widths = [54, 78, 125, 95, 125, 74, 110, 235, 290, 56, 58, 106, 156]
        for idx, width in enumerate(col_widths):
            self.table.setColumnWidth(idx, width)
        hdr.setSectionResizeMode(7, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(8, QHeaderView.ResizeMode.Stretch)

        preview_layout.addWidget(self.table, 1)
        root.addWidget(preview_card, 1)

        # --- Bottom Action Bar ---
        bottom_bar = QHBoxLayout()
        bottom_bar.setSpacing(10)

        self.copy_sp_btn = QPushButton("Copy Rows for SharePoint Web Paste")
        self.copy_sp_btn.clicked.connect(self._on_copy_sharepoint)

        self.validate_btn = QPushButton("Validate && Append to M6")
        self.validate_btn.setObjectName("SuccessButton")
        self.validate_btn.clicked.connect(self._on_validate_append)

        bottom_bar.addStretch(1)
        bottom_bar.addWidget(self.copy_sp_btn)
        bottom_bar.addWidget(self.validate_btn)
        root.addLayout(bottom_bar)

        self.statusBar().showMessage("Ready.")

    # --- Dataset & Controls Population ---

    def _populate_controls_from_dataset(self) -> None:
        self._set_combo_items(
            self.programmer_combo,
            self.dataset.programmers,
            preferred=self.settings.get("last_programmer", ""),
        )
        self._set_combo_items(
            self.shift_combo,
            self.dataset.shifts,
            preferred=self.settings.get("last_shift", ""),
        )
        self.project_combo.set_items(self.dataset.projects, preserve_selection=True)
        if not self.project_combo.selected_items():
            saved_projects = self.settings.get("last_projects")
            if isinstance(saved_projects, list) and saved_projects:
                self.project_combo.set_selected_items(saved_projects)
            else:
                legacy_proj = str(self.settings.get("last_project", "")).strip()
                if legacy_proj and legacy_proj.lower() != "all":
                    self.project_combo.set_selected_items([legacy_proj])

        self._refresh_family_options()
        self._refresh_equipment_options()

    @staticmethod
    def _set_combo_items(combo: QComboBox, items: list[str], preferred: str = "") -> None:
        current = preferred or combo.currentText()
        combo.blockSignals(True)
        combo.clear()
        combo.addItems(items)
        if current:
            idx = combo.findText(current, Qt.MatchFlag.MatchFixedString)
            if idx >= 0:
                combo.setCurrentIndex(idx)
            else:
                combo.setCurrentText(current)
        elif items:
            combo.setCurrentIndex(0)
        combo.blockSignals(False)

    @staticmethod
    def _merge_lists_unique(lists: list[list[str]]) -> list[str]:
        merged: list[str] = []
        seen: set[str] = set()
        for lst in lists:
            for item in lst:
                key = item.strip().lower()
                if key and key not in seen:
                    seen.add(key)
                    merged.append(item.strip())
        return merged

    def _refresh_family_options(self) -> None:
        selected_projects = self.project_combo.selected_items()
        if self.all_families_chk.isChecked() or not selected_projects:
            families = self.dataset.all_families
        else:
            families = self._merge_lists_unique(
                [
                    self.dataset.families_by_project.get(proj, [])
                    for proj in selected_projects
                ]
            )
            if not families:
                families = self.dataset.all_families
        self.family_combo.set_items(families, preserve_selection=True)

    def _refresh_equipment_options(self) -> None:
        selected_projects = self.project_combo.selected_items()
        if self.all_equipment_chk.isChecked() or not selected_projects:
            equipment = self.dataset.all_equipment
        else:
            equipment = self._merge_lists_unique(
                [
                    self.dataset.equipment_by_project.get(proj, [])
                    for proj in selected_projects
                ]
            )
            if not equipment:
                equipment = self.dataset.all_equipment
        self.equipment_combo.set_items(equipment, preserve_selection=True)

    def _update_status_badge(self) -> None:
        if self.dataset.loaded:
            mode = "SharePoint M6" if is_sharepoint_url(self.dataset.source_path) else "Local M6"
            self.status_badge.setObjectName("StatusBadgeOk")
            self.status_badge.setText(
                f"{mode} Loaded  •  {self.dataset.total_rows} rows (last row: {self.dataset.last_data_row})"
            )
            self.status_badge.setToolTip(self.dataset.source_path)
        else:
            self.status_badge.setObjectName("StatusBadgeWarn")
            self.status_badge.setText("Tracker not connected  •  Using M6 seed data")
            self.status_badge.setToolTip(self.dataset.error_message)
        self.status_badge.style().unpolish(self.status_badge)
        self.status_badge.style().polish(self.status_badge)

    def _persist_current_settings(self) -> None:
        self.settings["excel_path"] = self.excel_path_edit.text().strip()
        self.settings["last_programmer"] = self.programmer_combo.currentText().strip()
        self.settings["last_projects"] = self.project_combo.selected_items()
        self.settings["last_shift"] = self.shift_combo.currentText().strip()
        self.settings["row_count"] = self.row_count_spin.value()
        self.settings["ai_mode_enabled"] = self.ai_mode_chk.isChecked()
        self.settings["ai_provider"] = self.ai_settings.provider
        self.settings["ai_api_key"] = self.ai_settings.api_key
        self.settings["ai_model"] = self.ai_settings.model
        self.settings["ai_custom_url"] = self.ai_settings.custom_url
        self.settings["telegram_bot_token"] = self.tg_config.bot_token
        self.settings["telegram_allowed_ids"] = self.tg_allowed_ids_raw
        self.settings["telegram_auto_append"] = self.tg_config.auto_append
        self.settings["telegram_desktop_preview"] = self.tg_config.send_to_desktop_preview
        save_settings(self.settings)

    # --- Telegram Voice Bot Handlers ---

    def _on_open_telegram_settings(self) -> None:
        dlg = TelegramSettingsDialog(self.tg_config, self.tg_allowed_ids_raw, self)
        if dlg.exec() == TelegramSettingsDialog.DialogCode.Accepted:
            self.tg_config, self.tg_allowed_ids_raw = dlg.get_config()
            self._persist_current_settings()
            self.statusBar().showMessage("Telegram Voice Bot settings saved.", 5000)

    def _on_toggle_telegram_bot(self) -> None:
        if self._telegram_thread is not None and self._telegram_thread.isRunning():
            self.tg_toggle_btn.setEnabled(False)
            self.tg_toggle_btn.setText("Stopping...")
            self._telegram_thread.stop_bot()
            self.statusBar().showMessage("Stopping Telegram bot (waiting for poll cycle)...", 4000)
            return

        if not self.tg_config.bot_token.strip():
            QMessageBox.information(
                self,
                "Configure Telegram Bot",
                "Paste your Telegram Bot Token (from @BotFather) in TG Settings first.",
            )
            self._on_open_telegram_settings()
            if not self.tg_config.bot_token.strip():
                return

        if not self._ensure_ai_ready():
            return

        runner = TelegramM6BotRunner(
            tg_config=self.tg_config,
            ai_settings=self.ai_settings,
            get_dataset=lambda: self.dataset,
            get_excel_path=lambda: self.excel_path_edit.text().strip(),
            get_default_programmer=lambda: self.programmer_combo.currentText().strip() or "HICHAM LACHIRI",
            get_default_shift=lambda: self.shift_combo.currentText().strip() or "Morning",
        )
        self._telegram_thread = _TelegramBotThread(runner)
        self._telegram_thread.logMessage.connect(
            lambda msg: self.statusBar().showMessage(msg, 7000)
        )
        self._telegram_thread.rowReceived.connect(self._on_telegram_row_received)
        self._telegram_thread.rowsSaved.connect(self._on_telegram_rows_saved)
        self._telegram_thread.botStopped.connect(self._on_telegram_bot_stopped)
        self._telegram_thread.start()

        self.tg_toggle_btn.setText("Stop Telegram Bot (Live)")
        self.statusBar().showMessage("Starting Telegram Darija Voice Bot...", 5000)

    def _on_telegram_row_received(self, row: InterventionRow) -> None:
        self.preview_rows.append(row)
        self._rebuild_table()
        self.statusBar().showMessage(
            f"Telegram voice row added to preview: {row.project} / {row.family} / {row.equipment}",
            7000,
        )

    def _on_telegram_rows_saved(self, written_rows: list[int]) -> None:
        if written_rows:
            self.dataset.last_data_row = max(self.dataset.last_data_row, written_rows[-1])
            self.dataset.total_rows += len(written_rows)
            self._update_status_badge()

    def _on_telegram_bot_stopped(self) -> None:
        self.tg_toggle_btn.setEnabled(True)
        self.tg_toggle_btn.setText("Start Telegram Bot")

    # --- AI Mode Handlers ---

    def _on_toggle_ai_mode(self, checked: bool) -> None:
        self.ai_input_widget.setVisible(checked)
        self._persist_current_settings()

    def _on_open_ai_settings(self) -> None:
        dlg = AISettingsDialog(self.ai_settings, self)
        if dlg.exec() == AISettingsDialog.DialogCode.Accepted:
            self.ai_settings = dlg.get_settings()
            self._persist_current_settings()
            self.statusBar().showMessage(
                f"AI Settings saved ({self.ai_settings.provider} / {self.ai_settings.model}).",
                5000,
            )

    def _ensure_ai_ready(self) -> bool:
        if self._ai_worker is not None and self._ai_worker.isRunning():
            self.statusBar().showMessage("AI rewrite is already running, please wait...", 3000)
            return False
        if (
            self.ai_settings.provider != "Ollama (Local Offline)"
            and not self.ai_settings.api_key.strip()
        ):
            QMessageBox.information(
                self,
                "Configure AI Settings",
                "Please enter your AI API key (Gemini, Groq, or OpenAI) or select Ollama (Local) in AI Settings.",
            )
            self._on_open_ai_settings()
            if (
                self.ai_settings.provider != "Ollama (Local Offline)"
                and not self.ai_settings.api_key.strip()
            ):
                return False
        return True

    def _set_ai_busy(self, busy: bool, message: str = "") -> None:
        self.ai_rewrite_btn.setEnabled(not busy)
        self.ai_polish_btn.setEnabled(not busy)
        if busy:
            self.ai_rewrite_btn.setText("Rewriting...")
            if message:
                self.statusBar().showMessage(message)
        else:
            self.ai_rewrite_btn.setText("AI Rewrite && Add Row")

    def _on_ai_rewrite_add(self) -> None:
        raw_issue = self.ai_issue_edit.text().strip()
        raw_intervention = self.ai_intervention_edit.text().strip()
        if not raw_issue and not raw_intervention:
            QMessageBox.information(
                self,
                "Empty Input",
                "Write your Issue and/or Intervention in Darija first, then click 'AI Rewrite & Add Row'.",
            )
            self.ai_issue_edit.setFocus()
            return

        if not self._ensure_ai_ready():
            return

        proj, fam, eq = self.generator._resolve_coherent_context(  # noqa: SLF001
            self.project_combo.selected_items(),
            self.family_combo.selected_items(),
            self.equipment_combo.selected_items(),
        )
        self._pending_ai_context = (proj, fam, eq)
        tasks = [(None, raw_issue, raw_intervention, {"project": proj, "family": fam, "equipment": eq})]

        self._set_ai_busy(True, "AI Mode: rewriting Darija into short professional English...")
        self._ai_worker = _AIRewriteWorker(tasks, self.ai_settings)
        self._ai_worker.succeeded.connect(self._on_ai_worker_succeeded)
        self._ai_worker.failed.connect(self._on_ai_worker_failed)
        self._ai_worker.start()

    def _on_ai_polish_selected(self) -> None:
        checked_indices = [idx for idx, r in enumerate(self.preview_rows) if r.selected]
        if not checked_indices:
            QMessageBox.information(
                self,
                "No Rows Selected",
                "Check at least one row in the preview table to polish with AI.",
            )
            return

        if not self._ensure_ai_ready():
            return

        tasks = [
            (
                idx,
                self.preview_rows[idx].issue_description,
                self.preview_rows[idx].intervention_description,
                {
                    "project": self.preview_rows[idx].project,
                    "family": self.preview_rows[idx].family,
                    "equipment": self.preview_rows[idx].equipment,
                },
            )
            for idx in checked_indices
        ]
        self._set_ai_busy(True, f"AI Mode: polishing {len(tasks)} selected row(s)...")
        self._ai_worker = _AIRewriteWorker(tasks, self.ai_settings)
        self._ai_worker.succeeded.connect(self._on_ai_worker_succeeded)
        self._ai_worker.failed.connect(self._on_ai_worker_failed)
        self._ai_worker.start()

    def _on_ai_worker_succeeded(self, results: list[tuple[int | None, RewriteResult]]) -> None:
        self._set_ai_busy(False)
        added = 0
        polished = 0
        for row_idx, res in results:
            if row_idx is None:
                proj, fam, eq = getattr(self, "_pending_ai_context", ("JLR", "MEGA 551", "ROB"))
                is_hw = _is_hardware_text(res.issue, res.intervention, eq)
                new_row = InterventionRow(
                    date_code=self.wk_date_edit.text().strip() or format_wk_date(),
                    programmer=self.programmer_combo.currentText().strip() or "HICHAM LACHIRI",
                    project=proj,
                    family=fam,
                    shift=self.shift_combo.currentText().strip() or "Morning",
                    equipment=eq,
                    issue_description=res.issue,
                    intervention_description=res.intervention,
                    time_minutes=self.generator.sample_time("medium"),
                    timing="",
                    maintenance_resp=self.generator.sample_maintenance_resp(is_hw),
                    comment="",
                    selected=True,
                )
                self.preview_rows.append(new_row)
                self.ai_issue_edit.clear()
                self.ai_intervention_edit.clear()
                added += 1
            elif 0 <= row_idx < len(self.preview_rows):
                self.preview_rows[row_idx].issue_description = res.issue
                self.preview_rows[row_idx].intervention_description = res.intervention
                polished += 1

        self._rebuild_table()
        if added:
            self.statusBar().showMessage(
                "AI Mode: rewrote Darija into professional English and added row to preview.",
                6000,
            )
        elif polished:
            self.statusBar().showMessage(
                f"AI Mode: polished {polished} checked row(s) in professional English.",
                6000,
            )

    def _on_ai_worker_failed(self, error_msg: str) -> None:
        self._set_ai_busy(False)
        self.statusBar().showMessage(f"AI rewrite failed: {error_msg}", 8000)
        QMessageBox.critical(self, "AI Rewrite Error", error_msg)

    # --- Date Sync Handlers ---

    def _on_calendar_date_changed(self, qdate: QDate) -> None:
        if self._syncing_date:
            return
        self._syncing_date = True
        try:
            py_date = date(qdate.year(), qdate.month(), qdate.day())
            self.wk_date_edit.setText(format_wk_date(py_date))
        finally:
            self._syncing_date = False

    def _on_wk_text_changed(self, text: str) -> None:
        if self._syncing_date:
            return
        parsed = parse_wk_date(text)
        if parsed is None:
            return
        self._syncing_date = True
        try:
            self.date_picker.setDate(QDate(parsed.year, parsed.month, parsed.day))
        finally:
            self._syncing_date = False

    def _on_reset_today(self) -> None:
        today = date.today()
        self._syncing_date = True
        try:
            self.date_picker.setDate(QDate(today.year, today.month, today.day))
            self.wk_date_edit.setText(format_wk_date(today))
        finally:
            self._syncing_date = False

    def _on_project_changed(self, _selected_projects: list[str]) -> None:
        self._refresh_family_options()
        self._refresh_equipment_options()

    # --- File & SharePoint Handlers ---

    def _on_use_sharepoint(self) -> None:
        self.excel_path_edit.setText(SHAREPOINT_DIRECT_URL)
        self._on_reload_excel()

    def _on_browse_excel(self) -> None:
        current = self.excel_path_edit.text().strip()
        start_dir = "" if is_sharepoint_url(current) else (str(Path(current).parent) if current else "")
        selected, _ = QFileDialog.getOpenFileName(
            self,
            "Select Programmers shopfloor interventions Tracker.xlsx",
            start_dir,
            "Excel Workbook (*.xlsx)",
        )
        if selected:
            self.excel_path_edit.setText(selected)
            self._on_reload_excel()

    def _on_reload_excel(self) -> None:
        path = self.excel_path_edit.text().strip()
        if self._load_worker is not None and self._load_worker.isRunning():
            self.statusBar().showMessage("Already loading M6 tracker, please wait...", 4000)
            return

        self.reload_btn.setEnabled(False)
        self.reload_btn.setText("Loading...")
        self.use_sp_btn.setEnabled(False)
        if is_sharepoint_url(path):
            self.status_badge.setObjectName("StatusBadgeWarn")
            self.status_badge.setText("Connecting to SharePoint M6...")
            self.status_badge.style().unpolish(self.status_badge)
            self.status_badge.style().polish(self.status_badge)
            self.statusBar().showMessage(
                "Connecting to SharePoint M6 via Excel Desktop (check taskbar if Microsoft asks to sign in)..."
            )
        else:
            self.statusBar().showMessage(f"Loading local M6 from {path}...")

        self._load_worker = _LoadDatasetWorker(path)
        self._load_worker.loaded.connect(self._on_dataset_loaded)
        self._load_worker.start()

    def _on_dataset_loaded(self, dataset: M6Dataset, path: str) -> None:
        self.reload_btn.setEnabled(True)
        self.reload_btn.setText("Reload M6")
        self.use_sp_btn.setEnabled(True)

        self.dataset = dataset
        self.generator = InterventionGenerator(self.dataset)
        self._populate_controls_from_dataset()
        self._update_status_badge()
        self._persist_current_settings()

        if self.dataset.loaded:
            self.statusBar().showMessage(
                f"Loaded M6 from {path} ({self.dataset.total_rows} existing rows, last row {self.dataset.last_data_row}).",
                6000,
            )
        else:
            self.statusBar().showMessage(self.dataset.error_message, 8000)

    def _on_open_sharepoint(self) -> None:
        QDesktopServices.openUrl(QUrl(SHAREPOINT_URL))
        self.statusBar().showMessage("Opened SharePoint Tracker in browser.", 4000)

    # --- Generation & Preview Table ---

    def _on_generate(self) -> None:
        self._persist_current_settings()
        count = self.row_count_spin.value()
        new_rows = self.generator.generate_batch(
            count,
            date_code=self.wk_date_edit.text().strip() or format_wk_date(),
            programmer=self.programmer_combo.currentText().strip() or "HICHAM LACHIRI",
            project=self.project_combo.selected_items(),
            family=self.family_combo.selected_items(),
            shift=self.shift_combo.currentText().strip() or "Morning",
            equipment=self.equipment_combo.selected_items(),
            use_all_families=self.all_families_chk.isChecked(),
            use_all_equipment=self.all_equipment_chk.isChecked(),
            existing_rows=self.preview_rows,
        )
        self.preview_rows.extend(new_rows)
        self._rebuild_table()
        self.statusBar().showMessage(
            f"Generated {len(new_rows)} intervention row(s). Review or double-click cells to edit.",
            5000,
        )

    def _rebuild_table(self) -> None:
        self._updating_table = True
        try:
            self.table.setRowCount(len(self.preview_rows))
            for r_idx, row in enumerate(self.preview_rows):
                self._populate_table_row(r_idx, row)
            checked_count = sum(1 for r in self.preview_rows if r.selected)
            self.preview_title.setText(
                f"GENERATED PREVIEW ({len(self.preview_rows)} rows, {checked_count} selected) — Double-click any cell to edit"
            )
        finally:
            self._updating_table = False

    def _populate_table_row(self, r_idx: int, row: InterventionRow) -> None:
        # Col 0: Centered Checkbox
        chk_container = QWidget()
        chk_layout = QHBoxLayout(chk_container)
        chk_layout.setContentsMargins(0, 0, 0, 0)
        chk_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        chk = QCheckBox()
        chk.setChecked(row.selected)
        chk.toggled.connect(lambda checked, idx=r_idx: self._on_row_check_toggled(idx, checked))
        chk_layout.addWidget(chk)
        self.table.setCellWidget(r_idx, 0, chk_container)

        cell_values = [
            row.date_code,
            row.programmer,
            row.project,
            row.family,
            row.shift,
            row.equipment,
            row.issue_description,
            row.intervention_description,
            str(row.time_minutes),
            row.timing,  # Always blank by default
            row.maintenance_resp,
        ]
        for col_offset, text in enumerate(cell_values, start=1):
            item = QTableWidgetItem(text)
            if col_offset in (1, 5, 9, 10, 11):
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(r_idx, col_offset, item)

        # Col 12: Re-roll & Remove buttons
        act_container = QWidget()
        act_layout = QHBoxLayout(act_container)
        act_layout.setContentsMargins(4, 2, 4, 2)
        act_layout.setSpacing(4)

        reroll_btn = QPushButton("Re-roll")
        reroll_btn.setObjectName("RowActionButton")
        reroll_btn.clicked.connect(lambda _=False, idx=r_idx: self._on_reroll_row(idx))

        del_btn = QPushButton("Remove")
        del_btn.setObjectName("RowDeleteButton")
        del_btn.clicked.connect(lambda _=False, idx=r_idx: self._on_remove_row(idx))

        act_layout.addWidget(reroll_btn)
        act_layout.addWidget(del_btn)
        self.table.setCellWidget(r_idx, 12, act_container)

    def _on_row_check_toggled(self, row_idx: int, checked: bool) -> None:
        if 0 <= row_idx < len(self.preview_rows):
            self.preview_rows[row_idx].selected = checked
            checked_count = sum(1 for r in self.preview_rows if r.selected)
            self.preview_title.setText(
                f"GENERATED PREVIEW ({len(self.preview_rows)} rows, {checked_count} selected) — Double-click any cell to edit"
            )

    def _on_table_item_changed(self, item: QTableWidgetItem) -> None:
        if self._updating_table:
            return
        r_idx = item.row()
        c_idx = item.column()
        if not (0 <= r_idx < len(self.preview_rows)):
            return

        row = self.preview_rows[r_idx]
        text = item.text().strip()

        if c_idx == 1:
            row.date_code = text
        elif c_idx == 2:
            row.programmer = text
        elif c_idx == 3:
            row.project = text
        elif c_idx == 4:
            row.family = text
        elif c_idx == 5:
            row.shift = text
        elif c_idx == 6:
            row.equipment = text
        elif c_idx == 7:
            row.issue_description = text
        elif c_idx == 8:
            row.intervention_description = text
        elif c_idx == 9:
            try:
                val = int(round(float(text)))
                if val < 1:
                    raise ValueError
                row.time_minutes = val
                self._updating_table = True
                item.setText(str(val))
                self._updating_table = False
            except ValueError:
                self._updating_table = True
                item.setText(str(row.time_minutes))
                self._updating_table = False
                self.statusBar().showMessage("Time must be a positive integer (minutes).", 4000)
        elif c_idx == 10:
            # Keep Timing strictly empty per M6 rules
            row.timing = ""
            if text:
                self._updating_table = True
                item.setText("")
                self._updating_table = False
                self.statusBar().showMessage("Timing is kept blank per M6 tracker rules.", 4000)
        elif c_idx == 11:
            norm = text.upper()
            if norm in ("Y", "N"):
                row.maintenance_resp = norm
                self._updating_table = True
                item.setText(norm)
                self._updating_table = False
            else:
                self._updating_table = True
                item.setText(row.maintenance_resp)
                self._updating_table = False
                self.statusBar().showMessage("Maintenance Resp must be 'Y' or 'N'.", 4000)

    def _on_reroll_row(self, row_idx: int) -> None:
        if not (0 <= row_idx < len(self.preview_rows)):
            return
        existing_others = [r for i, r in enumerate(self.preview_rows) if i != row_idx]
        used_keys = {
            (r.issue_description.strip().lower(), r.intervention_description.strip().lower())
            for r in existing_others
        }
        replacement = self.generator.generate_one(
            date_code=self.wk_date_edit.text().strip() or format_wk_date(),
            programmer=self.programmer_combo.currentText().strip() or "HICHAM LACHIRI",
            project=self.project_combo.selected_items(),
            family=self.family_combo.selected_items(),
            shift=self.shift_combo.currentText().strip() or "Morning",
            equipment=self.equipment_combo.selected_items(),
            use_all_families=self.all_families_chk.isChecked(),
            use_all_equipment=self.all_equipment_chk.isChecked(),
            used_keys=used_keys,
        )
        replacement.selected = self.preview_rows[row_idx].selected
        self.preview_rows[row_idx] = replacement
        self._rebuild_table()
        self.statusBar().showMessage(f"Re-rolled preview row #{row_idx + 1}.", 3500)

    def _on_remove_row(self, row_idx: int) -> None:
        if 0 <= row_idx < len(self.preview_rows):
            self.preview_rows.pop(row_idx)
            self._rebuild_table()

    def _set_all_checked(self, state: bool) -> None:
        for row in self.preview_rows:
            row.selected = state
        self._rebuild_table()

    def _on_clear_preview(self) -> None:
        self.preview_rows.clear()
        self._rebuild_table()

    # --- SharePoint Copy & Excel Append ---

    def _get_checked_rows(self) -> list[InterventionRow]:
        return [row for row in self.preview_rows if row.selected]

    def _on_copy_sharepoint(self) -> None:
        checked = self._get_checked_rows()
        if not checked:
            QMessageBox.information(
                self,
                "No Rows Selected",
                "Generate and check at least one row to copy for SharePoint Web Paste.",
            )
            return

        tsv = format_rows_for_sharepoint(checked)
        QApplication.clipboard().setText(tsv)
        self.statusBar().showMessage(
            f"Copied {len(checked)} row(s) as A:L tab-separated values for SharePoint Excel Online paste.",
            6000,
        )
        QMessageBox.information(
            self,
            "Copied for SharePoint",
            f"Copied {len(checked)} checked row(s) to clipboard (columns A:L, Timing blank).\n\n"
            "In Excel Online (M6 sheet), click column A of the first empty row and press Ctrl+V.",
        )

    def _on_validate_append(self) -> None:
        checked = self._get_checked_rows()
        if not checked:
            QMessageBox.information(
                self,
                "No Rows Selected",
                "Please generate and check at least one row before validating.",
            )
            return

        excel_path = self.excel_path_edit.text().strip()
        if not excel_path:
            QMessageBox.warning(
                self,
                "Missing Excel Path",
                "Please select the local Excel file path first.",
            )
            return

        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            written_rows = append_rows_to_m6(excel_path, checked)
        except FileNotFoundError:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(
                self,
                "File Not Found",
                f"Could not find Excel file:\n{excel_path}\n\n"
                "Use 'Use SharePoint' or 'Browse Local...' to select the tracker.",
            )
            return
        except PermissionError as exc:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(
                self,
                "Excel File Locked / Read-Only",
                f"Could not save to:\n{excel_path}\n\n{exc}",
            )
            return
        except Exception as exc:  # noqa: BLE001
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(
                self,
                "Save Error",
                f"Failed to append rows to M6:\n{exc}",
            )
            return
        finally:
            if QApplication.overrideCursor() is not None:
                QApplication.restoreOverrideCursor()

        # Remove validated rows from preview and reload M6 stats
        self.preview_rows = [row for row in self.preview_rows if not row.selected]
        self._rebuild_table()
        self._persist_current_settings()

        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self.dataset = load_m6_dataset(excel_path)
        finally:
            QApplication.restoreOverrideCursor()
        self.generator = InterventionGenerator(self.dataset)
        self._update_status_badge()

        row_list_str = (
            f"row {written_rows[0]}"
            if len(written_rows) == 1
            else f"rows {written_rows[0]}–{written_rows[-1]}"
        )
        self.statusBar().showMessage(
            f"Successfully appended {len(written_rows)} row(s) ({row_list_str}) to M6.",
            7000,
        )
        QMessageBox.information(
            self,
            "Appended to M6",
            f"Successfully appended {len(written_rows)} intervention(s) to worksheet 'M6' ({row_list_str}).\n\n"
            f"File: {excel_path}\n"
            "Column J (Timing) left blank and formatting cloned from the previous row.",
        )

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._telegram_thread is not None and self._telegram_thread.isRunning():
            self._telegram_thread.stop_bot()
            self._telegram_thread.wait(1500)
        self._persist_current_settings()
        super().closeEvent(event)
