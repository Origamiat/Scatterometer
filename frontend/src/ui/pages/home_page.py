from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget

from ..controller_service import ControllerService

from drivers.combine.scatterometer_controller import SystemStatus
from ..ui_generated.ui_home_page import Ui_HomePage
from ..widgets.utils import embed_widget
from ..widgets.wafer_visualizer import WaferVisualizer
from ..stores.scan_store import ScanRecord, ScanStore


class HomePage(QWidget):
    start_scan_requested = Signal()
    calibration_requested = Signal()

    def __init__(self, controller: ControllerService, scan_store: ScanStore, parent=None):
        super().__init__(parent)
        self._controller = controller
        self._scan_store = scan_store

        self.ui = Ui_HomePage()
        self.ui.setupUi(self)


        self.wafer = WaferVisualizer(wafer_radius_mm=12.5, show_export_button=False)
        embed_widget(self.ui.wafer_placeholder, self.wafer)

        self.ui.btn_quick_start_scan.clicked.connect(self.start_scan_requested)
        self.ui.btn_run_cal_check.clicked.connect(self.calibration_requested)

        self._controller.status_changed.connect(self._on_status_changed)
        self._scan_store.active_scan_updated.connect(self._on_active_scan_updated)
        self._on_status_changed(self._controller.status)

    def _on_status_changed(self, status: SystemStatus) -> None:
        self.ui.lbl_teensy_status.setText("Connected" if status.is_connected else "Disconnected")
        self.ui.lbl_laser_status.setText("On" if status.laser_on else "Off")
        self.ui.lbl_stage_status.setText(status.state.value)

    def _on_active_scan_updated(self, record: ScanRecord) -> None:
        if not record.lines:
            self.wafer.clear()
            return
