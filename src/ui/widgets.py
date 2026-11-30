"""Custom dark-mode MultiSelectComboBox widget for Project, Family, and Equipment."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class MultiSelectComboBox(QWidget):
    """Dropdown widget supporting multiple checkbox selections, live search, and custom values."""

    selectionChanged = Signal(list)

    def __init__(
        self,
        placeholder: str = "All (Random)",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._placeholder = placeholder
        self._items: list[str] = []
        self._updating_list = False

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.display_btn = QPushButton(f"{self._placeholder}   ▾")
        self.display_btn.setObjectName("MultiSelectButton")
        self.display_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.display_btn.clicked.connect(self._toggle_popup)
        layout.addWidget(self.display_btn)

        # Floating popup panel
        self.popup = QFrame(self, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.popup.setObjectName("MultiSelectPopup")
        popup_layout = QVBoxLayout(self.popup)
        popup_layout.setContentsMargins(8, 8, 8, 8)
        popup_layout.setSpacing(6)

        # Search / Add Custom row
        search_row = QHBoxLayout()
        search_row.setSpacing(4)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Search or type custom...")
        self.search_edit.textChanged.connect(self._filter_items)
        self.search_edit.returnPressed.connect(self._add_custom_from_search)

        self.add_custom_btn = QPushButton("+ Add")
        self.add_custom_btn.setObjectName("RowActionButton")
        self.add_custom_btn.setToolTip("Add custom value and select it")
        self.add_custom_btn.clicked.connect(self._add_custom_from_search)

        search_row.addWidget(self.search_edit, 1)
        search_row.addWidget(self.add_custom_btn)
        popup_layout.addLayout(search_row)

        # Select All / Clear row
        quick_row = QHBoxLayout()
        quick_row.setSpacing(6)
        select_all_btn = QPushButton("Select All")
        select_all_btn.setObjectName("RowActionButton")
        select_all_btn.clicked.connect(self.select_all)

        clear_btn = QPushButton("Clear (All Random)")
        clear_btn.setObjectName("RowActionButton")
        clear_btn.clicked.connect(self.clear_selection)

        quick_row.addWidget(select_all_btn)
        quick_row.addWidget(clear_btn)
        quick_row.addStretch(1)
        popup_layout.addLayout(quick_row)

        # Checkable list
        self.list_widget = QListWidget()
        self.list_widget.setObjectName("MultiSelectList")
        self.list_widget.setMinimumHeight(180)
        self.list_widget.setMaximumHeight(280)
        self.list_widget.itemChanged.connect(self._on_item_changed)
        self.list_widget.itemClicked.connect(self._on_item_clicked)
        popup_layout.addWidget(self.list_widget)

        self._update_display_text()

    def set_items(self, items: list[str], preserve_selection: bool = True) -> None:
        """Replace available options while optionally preserving currently checked items."""
        previously_selected = {s.lower() for s in self.selected_items()} if preserve_selection else set()
        self._items = list(items)

        self._updating_list = True
        try:
            self.list_widget.clear()
            for text in self._items:
                item = QListWidgetItem(text)
                item.setFlags(
                    item.flags()
                    | Qt.ItemFlag.ItemIsUserCheckable
                    | Qt.ItemFlag.ItemIsEnabled
                )
                checked = text.lower() in previously_selected
                item.setCheckState(
                    Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
                )
                self.list_widget.addItem(item)
        finally:
            self._updating_list = False

        self._filter_items(self.search_edit.text())
        self._update_display_text()

    def selected_items(self) -> list[str]:
        """Return list of checked item texts."""
        result: list[str] = []
        for idx in range(self.list_widget.count()):
            item = self.list_widget.item(idx)
            if item.checkState() == Qt.CheckState.Checked:
                result.append(item.text())
        return result

    def set_selected_items(self, values: list[str]) -> None:
        """Programmatically check the specified values (adding any missing custom values)."""
        wanted_lower = {v.strip().lower(): v.strip() for v in values if v.strip()}
        existing_lower = {self.list_widget.item(i).text().lower() for i in range(self.list_widget.count())}

        self._updating_list = True
        try:
            for key, original in wanted_lower.items():
                if key not in existing_lower:
                    item = QListWidgetItem(original)
                    item.setFlags(
                        item.flags()
                        | Qt.ItemFlag.ItemIsUserCheckable
                        | Qt.ItemFlag.ItemIsEnabled
                    )
                    item.setCheckState(Qt.CheckState.Checked)
                    self.list_widget.addItem(item)
                    self._items.append(original)

            for idx in range(self.list_widget.count()):
                item = self.list_widget.item(idx)
                is_wanted = item.text().lower() in wanted_lower
                item.setCheckState(
                    Qt.CheckState.Checked if is_wanted else Qt.CheckState.Unchecked
                )
        finally:
            self._updating_list = False

        self._update_display_text()

    def select_all(self) -> None:
        self._updating_list = True
        try:
            for idx in range(self.list_widget.count()):
                item = self.list_widget.item(idx)
                if not item.isHidden():
                    item.setCheckState(Qt.CheckState.Checked)
        finally:
            self._updating_list = False
        self._update_display_text()
        self.selectionChanged.emit(self.selected_items())

    def clear_selection(self) -> None:
        self._updating_list = True
        try:
            for idx in range(self.list_widget.count()):
                self.list_widget.item(idx).setCheckState(Qt.CheckState.Unchecked)
        finally:
            self._updating_list = False
        self._update_display_text()
        self.selectionChanged.emit([])

    def _toggle_popup(self) -> None:
        if self.popup.isVisible():
            self.popup.hide()
            return
        self.search_edit.clear()
        width = max(self.width(), 270)
        self.popup.setFixedWidth(width)
        global_pos = self.mapToGlobal(self.rect().bottomLeft())
        self.popup.move(global_pos)
        self.popup.show()
        self.search_edit.setFocus()

    def _filter_items(self, text: str) -> None:
        needle = text.strip().lower()
        for idx in range(self.list_widget.count()):
            item = self.list_widget.item(idx)
            item.setHidden(bool(needle) and needle not in item.text().lower())

    def _add_custom_from_search(self) -> None:
        custom = self.search_edit.text().strip()
        if not custom:
            return
        # If it already exists, check it; otherwise add & check it
        for idx in range(self.list_widget.count()):
            item = self.list_widget.item(idx)
            if item.text().lower() == custom.lower():
                item.setCheckState(Qt.CheckState.Checked)
                self.search_edit.clear()
                return

        self._updating_list = True
        try:
            item = QListWidgetItem(custom)
            item.setFlags(
                item.flags()
                | Qt.ItemFlag.ItemIsUserCheckable
                | Qt.ItemFlag.ItemIsEnabled
            )
            item.setCheckState(Qt.CheckState.Checked)
            self.list_widget.addItem(item)
            self._items.append(custom)
        finally:
            self._updating_list = False

        self.search_edit.clear()
        self._update_display_text()
        self.selectionChanged.emit(self.selected_items())

    def _on_item_clicked(self, item: QListWidgetItem) -> None:
        # Allow clicking anywhere on the row (not only the tiny checkbox square) to toggle
        # Wait: Qt toggles checkbox automatically if user clicks the indicator; to keep UX smooth
        # without double-toggling, only rely on checkbox or handle cleanly via itemChanged.
        _ = item

    def _on_item_changed(self, _item: QListWidgetItem) -> None:
        if self._updating_list:
            return
        self._update_display_text()
        self.selectionChanged.emit(self.selected_items())

    def _update_display_text(self) -> None:
        selected = self.selected_items()
        if not selected:
            label = self._placeholder
            tooltip = f"{self._placeholder} (click to select one or multiple)"
        elif len(selected) <= 2:
            label = ", ".join(selected)
            tooltip = label
        else:
            label = f"{selected[0]}, {selected[1]} (+{len(selected) - 2} more)"
            tooltip = ", ".join(selected)

        self.display_btn.setText(f"{label}   ▾")
        self.display_btn.setToolTip(tooltip)
