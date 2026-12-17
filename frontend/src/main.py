import sys
import pyqtgraph as pg
from PySide6.QtWidgets import QApplication
from qt_material import apply_stylesheet

from frontend.src.drivers.combine.scatterometer_controller import ScatterometerController
from frontend.src.drivers.microprocessor.UsbScanner import UsbScanner
from frontend.src.drivers.stage.kcd101_stage import KDC101Stage
from frontend.src.drivers.stage.stage_interface import StageConfig
from frontend.src.ui.controller_service import ControllerService
from frontend.src.ui.main_window import MainWindow
from frontend.src.ui.stores.scan_store import ScanStore


def main() -> None:
    app = QApplication(sys.argv)
    apply_stylesheet(app, theme="dark_blue.xml")
    pg.setConfigOptions(antialias=True, background="#232629", foreground="#e0e0e0")

    stage_cfg = StageConfig(x_addr="27263909", y_addr="27263896")
    stage = KDC101Stage(stage_cfg)
    scanner = UsbScanner()

    controller = ScatterometerController(stage=stage, scanner=scanner)
    service = ControllerService(controller=controller)
    scan_store = ScanStore()

    controller.connect()

    window = MainWindow(controller=service, scan_store=scan_store)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()