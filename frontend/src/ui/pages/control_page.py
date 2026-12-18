import numpy as np
from PySide6.QtWidgets import QDialog, QWidget
from ui.components.scan_modal import ScanModal
from ..controller_service import ControllerService
from ..stores.scan_store import ScanRecord, ScanStore
from drivers.combine.scatterometer_controller import (
    LineScanConfig,
    SystemStatus,
    WaferScanConfig,
)
from ..ui_generated.ui_control_page import Ui_ControlPage
from ..widgets.utils import embed_widget
from ..widgets.wafer_visualizer import WaferVisualizer
from ..widgets.graph_visualizer import GraphVisualizer


class ControlPage(QWidget):
    def __init__(self, controller: ControllerService, scan_store: ScanStore, parent=None):
        super().__init__(parent)
        self._controller = controller
        self._scan_store = scan_store

        self.ui = Ui_ControlPage()
        self.ui.setupUi(self)

        self.wafer = WaferVisualizer(wafer_radius_mm=300.0, show_export_button=False)
        self.graph = GraphVisualizer(x_label="Sample", y_label="Intensity")
        embed_widget(self.ui.wafer_placeholder, self.wafer)
        embed_widget(self.ui.graph_placeholder, self.graph)

        self.ui.btn_start_scan.clicked.connect(self._on_start_scan_clicked)
        self.ui.btn_abort_scan.clicked.connect(self._controller.emergency_stop)
        self.ui.btn_home.clicked.connect(self._controller.home)

        self._controller.status_changed.connect(self._on_status_changed)
        self._controller.live_waveform_updated.connect(self._on_live_waveform)
        self._controller.line_completed.connect(self._on_line_completed)
        self._scan_store.active_scan_updated.connect(self._on_active_scan_updated)

        self._on_status_changed(self._controller.status)

    def _on_start_scan_clicked(self) -> None:
        dlg = ScanModal(self)
        if dlg.exec() != QDialog.DialogCode.Accepted or dlg.selected_scan is None:
            return

        req = dlg.selected_scan
        if isinstance(req, WaferScanConfig):
            self._controller.start_scan(req)
        elif isinstance(req, LineScanConfig):
            self._controller.start_line_scan(req)

    def _on_status_changed(self, status: SystemStatus) -> None:
        self.ui.lbl_x_coord.setText(f"{status.x_mm:.3f} mm" if status.x_mm is not None else "---")
        self.ui.lbl_y_coord.setText(f"{status.y_mm:.3f} mm" if status.y_mm is not None else "---")

    def _on_live_waveform(self, x: np.ndarray, y: np.ndarray, peak: float) -> None:
        if not self.isVisible():
            return
        self.graph.set_data(x, y)
        self.ui.lbl_peak_intensity.setText(f"{peak:.1f}")

    def _on_line_completed(self, line_idx: int, total_lines: int, _line) -> None:
        pct = int(((line_idx + 1) / max(total_lines, 1)) * 100)
        self.ui.progress_scan.setValue(pct)

    def _on_active_scan_updated(self, record: ScanRecord) -> None:
        if not record.lines:
            self.wafer.clear()
            self.ui.lbl_count_total.setText("0")
            return
        particles = [p for line in record.lines for p in line.particles]
        if not particles:
            self.wafer.clear()
            self.ui.lbl_count_total.setText("0")
            return
        xs = np.array([p.x_mm for p in particles], dtype=np.float64)
        ys = np.array([p.y_mm for p in particles], dtype=np.float64)
        self.wafer.set_particles(xs, ys)
        self.ui.lbl_count_total.setText(str(len(particles)))