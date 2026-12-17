from dataclasses import dataclass
import math
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QListWidgetItem, QWidget

from drivers.combine.scatterometer_controller import WaferScanConfig, LineScanConfig
from ..ui_generated.ui_scan_modal import Ui_ScanModal


ScanRequest = WaferScanConfig | LineScanConfig


# UI-only placeholder presets until saved-scan storage is implemented
_PLACEHOLDER_PRESETS: list[tuple[str, ScanRequest]] = [
    (
        "Standard 8x8 mm Wafer Scan",
        WaferScanConfig(
            x_start_mm=2.0, x_end_mm=10.0,
            y_start_mm=2.0, y_end_mm=10.0, y_step_mm=0.05,
            scan_speed_mm_s=1.0, accel_mm_s2=2.0, sample_rate_hz=100_000,
        ),
    ),
    (
        "Center Line Check (Y = 6.0 mm)",
        LineScanConfig(
            y_mm=6.0, x_start_mm=2.0, x_end_mm=10.0,
            scan_speed_mm_s=1.0, accel_mm_s2=2.0, sample_rate_hz=100_000,
        ),
    ),
]


class ScanModal(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ui = Ui_ScanModal()
        self.ui.setupUi(self)

        self._result: ScanRequest | None = None
        self._populate_placeholder_presets()
        self._connect_signals()
        self._update_ui_state()

    @property
    def selected_scan(self) -> ScanRequest | None:
        return self._result


    def _connect_signals(self) -> None:
        self.ui.radio_wafer_scan.toggled.connect(self._on_scan_type_changed)
        self.ui.chk_trigger_step.toggled.connect(self.ui.spin_trigger_step.setEnabled)

        self.ui.tab_mode.currentChanged.connect(lambda _: self._update_ui_state())
        self.ui.list_saved_scans.currentItemChanged.connect(self._on_saved_item_selected)
        self.ui.txt_search_saved.textChanged.connect(self._filter_saved_list)

        for spin in (
            self.ui.spin_wafer_x_start,
            self.ui.spin_wafer_x_end,
            self.ui.spin_wafer_y_start,
            self.ui.spin_wafer_y_end,
            self.ui.spin_wafer_y_step,
            self.ui.spin_line_x_start,
            self.ui.spin_line_x_end,
            self.ui.spin_speed,
        ):
            spin.valueChanged.connect(lambda _: self._update_ui_state())

        self.ui.btn_cancel.clicked.connect(self.reject)
        self.ui.btn_confirm_start.clicked.connect(self._on_confirm)

    def _on_scan_type_changed(self, is_wafer: bool) -> None:
        self.ui.stack_geometry.setCurrentIndex(0 if is_wafer else 1)
        self._update_ui_state()

    # --- Saved Presets Tab (UI Placeholder) ---

    def _populate_placeholder_presets(self) -> None:
        self.ui.list_saved_scans.clear()
        for name, cfg in _PLACEHOLDER_PRESETS:
            item = QListWidgetItem(name)
            item.setData(Qt.ItemDataRole.UserRole, cfg)
            self.ui.list_saved_scans.addItem(item)

    def _filter_saved_list(self, text: str) -> None:
        query = text.strip().lower()
        for row in range(self.ui.list_saved_scans.count()):
            item = self.ui.list_saved_scans.item(row)
            item.setHidden(query not in item.text().lower())

    def _on_saved_item_selected(self, current: QListWidgetItem | None) -> None:
        if current is None:
            self.ui.lbl_saved_details.setText("Select a saved scan above to inspect its parameters.")
        else:
            cfg: ScanRequest = current.data(Qt.ItemDataRole.UserRole)
            self.ui.lbl_saved_details.setText(self._format_preview(cfg))
        self._update_ui_state()

    # --- Helper Methods ---

    def _plan_scan(self) -> ScanRequest:
        trig_step = (
            self.ui.spin_trigger_step.value()
            if self.ui.chk_trigger_step.isChecked()
            else None
        )
        speed = self.ui.spin_speed.value()
        accel = self.ui.spin_accel.value()
        rate = self.ui.spin_sample_rate.value()

        if self.ui.radio_wafer_scan.isChecked():
            return WaferScanConfig(
                x_start_mm=self.ui.spin_wafer_x_start.value(),
                x_end_mm=self.ui.spin_wafer_x_end.value(),
                y_start_mm=self.ui.spin_wafer_y_start.value(),
                y_end_mm=self.ui.spin_wafer_y_end.value(),
                y_step_mm=self.ui.spin_wafer_y_step.value(),
                scan_speed_mm_s=speed,
                sample_rate_hz=rate,
                accel_mm_s2=accel,
                trigger_step_mm=trig_step,
                serpentine=self.ui.chk_serpentine.isChecked(),
            )

        return LineScanConfig(
            y_mm=self.ui.spin_line_y.value(),
            x_start_mm=self.ui.spin_line_x_start.value(),
            x_end_mm=self.ui.spin_line_x_end.value(),
            scan_speed_mm_s=speed,
            sample_rate_hz=rate,
            accel_mm_s2=accel,
            trigger_step_mm=trig_step,
        )

    def _update_ui_state(self) -> None:
        on_custom_tab = self.ui.tab_mode.currentIndex() == 0

        if on_custom_tab:
            cfg = self._plan_scan()
            if math.isclose(cfg.x_start_mm, cfg.x_end_mm, abs_tol=1e-6):
                self.ui.lbl_summary.setText("Invalid: X Start and X End must be different.")
                self.ui.btn_confirm_start.setEnabled(False)
                return

            if isinstance(cfg, WaferScanConfig):
                lines = int(abs(cfg.y_end_mm - cfg.y_start_mm) // cfg.y_step_mm) + 1
                self.ui.lbl_summary.setText(
                    f"Wafer scan: {lines} lines, X={cfg.x_start_mm:.2f}→{cfg.x_end_mm:.2f} mm @ {cfg.scan_speed_mm_s:.2f} mm/s"
                )
            else:
                self.ui.lbl_summary.setText(
                    f"Line scan: Y={cfg.y_mm:.2f} mm, X={cfg.x_start_mm:.2f}→{cfg.x_end_mm:.2f} mm @ {cfg.scan_speed_mm_s:.2f} mm/s"
                )
            self.ui.btn_confirm_start.setEnabled(True)
        else:
            item = self.ui.list_saved_scans.currentItem()
            has_selection = item is not None and not item.isHidden()
            self.ui.btn_confirm_start.setEnabled(has_selection)
            self.ui.lbl_summary.setText(
                f"Preset selected: {item.text()}" if has_selection else "Select a saved scan to continue."
            )

    def _on_confirm(self) -> None:
        if self.ui.tab_mode.currentIndex() == 0:
            self._result = self._build_custom_request()
        else:
            item = self.ui.list_saved_scans.currentItem()
            if item is None:
                return
            self._result = item.data(Qt.ItemDataRole.UserRole)
        self.accept()

    @staticmethod
    def _format_preview(cfg: ScanRequest) -> str:
        if isinstance(cfg, WaferScanConfig):
            return (
                f"Type: 2D Wafer Scan\n"
                f"X: {cfg.x_start_mm:.3f} → {cfg.x_end_mm:.3f} mm\n"
                f"Y: {cfg.y_start_mm:.3f} → {cfg.y_end_mm:.3f} mm (step {cfg.y_step_mm:.3f} mm)\n"
                f"Speed: {cfg.scan_speed_mm_s:.2f} mm/s | Rate: {cfg.sample_rate_hz:,} Hz"
            )
        return (
            f"Type: Single Line Scan\n"
            f"Y: {cfg.y_mm:.3f} mm | X: {cfg.x_start_mm:.3f} → {cfg.x_end_mm:.3f} mm\n"
            f"Speed: {cfg.scan_speed_mm_s:.2f} mm/s | Rate: {cfg.sample_rate_hz:,} Hz"
        )