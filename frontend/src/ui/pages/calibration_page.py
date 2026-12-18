import numpy as np
from PySide6.QtWidgets import QWidget
from ..controller_service import ControllerService
from ..ui_generated.ui_calibration_page import Ui_CalibrationPage
from ..widgets.utils import embed_widget
from ..widgets.graph_visualizer import GraphVisualizer


class CalibrationPage(QWidget):
    def __init__(self, controller: ControllerService, parent=None):
        super().__init__(parent)
        self._controller = controller
        self.ui = Ui_CalibrationPage()
        self.ui.setupUi(self)

        self.graph = GraphVisualizer(x_label="Sample", y_label="Intensity")
        embed_widget(self.ui.graph_placeholder, self.graph)

        self._controller.live_waveform_updated.connect(self._on_live_waveform)
        self.ui.btn_home.clicked.connect(self._controller.home)
        self.ui.btn_jog_x_neg.clicked.connect(lambda: self._controller.jog(dx_mm=-self.ui.spn_step_size_mm.value()))
        self.ui.btn_jog_x_pos.clicked.connect(lambda: self._controller.jog(dx_mm=self.ui.spn_step_size_mm.value()))
        self.ui.btn_jog_y_neg.clicked.connect(lambda: self._controller.jog(dy_mm=-self.ui.spn_step_size_mm.value()))
        self.ui.btn_jog_y_pos.clicked.connect(lambda: self._controller.jog(dy_mm=self.ui.spn_step_size_mm.value()))

    def _on_live_waveform(self, x: np.ndarray, y: np.ndarray, _peak: float) -> None:
        if not self.isVisible():
            return
        self.graph.set_data(x, y)

        