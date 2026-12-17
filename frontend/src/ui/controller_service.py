from datetime import datetime
from typing import Literal
from PySide6.QtCore import QObject, QTimer, Signal
import numpy as np

from .stores.scan_store import ScanRecord
from drivers.combine.scatterometer_controller import (
    ControllerState,
    LineScanConfig,
    ScatterometerController,
    SystemStatus,
    WaferScanConfig,
)


class ControllerService(QObject):
    """Adapter between the UI and the controller. Wraps ScatterometerController methods
    to run in a worker thread and emit signals for the GUI thread.
    """

    status_changed = Signal(object)                        # SystemStatus
    live_waveform_updated = Signal(object, object, float)  # (x, y, peak)
    scan_started = Signal(object)                          # WaferScanConfig | LineScanConfig
    line_completed = Signal(int, int, object)              # (line_idx, total_lines, ProcessedLine)
    scan_finished = Signal(object)                         # ScanRecord
    error_occurred = Signal(str)                           # error message for toast / log
    _raw_scan_done = Signal(object, object)                # (config, list[ProcessedLine])

    def __init__(
        self,
        controller: ScatterometerController,
        poll_interval_ms: int = 100,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._controller = controller
        self._last_status: SystemStatus | None = None

        self._raw_scan_done.connect(self._on_scan_done_gui_thread)

        self._status_timer = QTimer(self)
        self._status_timer.setInterval(poll_interval_ms)
        self._status_timer.timeout.connect(self._poll_status)
        self._status_timer.start()

        self._live_timer = QTimer(self)
        self._live_timer.setInterval(33)  # ~30 FPS, only active while SCANNING
        self._live_timer.timeout.connect(self._poll_live_waveform)

    @property
    def status(self) -> SystemStatus:
        return self._controller.status

    def connect_hardware(self) -> None:
        self._run(self._controller.connect)

    def disconnect_hardware(self) -> None:
        self._run(self._controller.disconnect)

    def home(self) -> None:
        self._run(self._controller.home)

    def move_to(self, x_mm: float, y_mm: float) -> None:
        self._run(lambda: self._controller.move_to(x_mm, y_mm))

    def jog(self, dx_mm: float = 0.0, dy_mm: float = 0.0) -> None:
        self._run(lambda: self._controller.jog(dx_mm=dx_mm, dy_mm=dy_mm))

    def set_motion_profile(
        self,
        velocity_mm_s: float,
        accel_mm_s2: float,
        axis: Literal["x", "y", "both"] = "both",
    ) -> None:
        self._run(lambda: self._controller.set_motion_profile(velocity_mm_s, accel_mm_s2, axis))

    def set_laser(self, enabled: bool) -> None:
        self._run(lambda: self._controller.set_laser(enabled))

    def set_sensor(self, enabled: bool) -> None:
        self._run(lambda: self._controller.set_sensor(enabled))

    def start_scan(self, cfg: WaferScanConfig) -> None:
        self.scan_started.emit(cfg)
        self._controller.run_async(
            lambda: self._controller.scan_wafer(
                cfg,
                on_line_complete=lambda idx, total, line: self.line_completed.emit(idx, total, line),
            ),
            on_done=lambda lines: self._raw_scan_done.emit(cfg, lines),
            on_error=lambda exc: self.error_occurred.emit(str(exc)),
        )

    def start_line_scan(self, cfg: LineScanConfig) -> None:
        self.scan_started.emit(cfg)

        def on_line_done(line) -> None:
            self.line_completed.emit(0, 1, line)
            self._raw_scan_done.emit(cfg, [line])

        self._controller.run_async(
            lambda: self._controller.scan_line(
                y_mm=cfg.y_mm,
                x_start_mm=cfg.x_start_mm,
                x_end_mm=cfg.x_end_mm,
                speed_mm_s=cfg.scan_speed_mm_s,
                sample_rate_hz=cfg.sample_rate_hz,
                scan_flags=cfg.scan_flags,
                accel_mm_s2=cfg.accel_mm_s2,
                trigger_step_mm=cfg.trigger_step_mm,
            ),
            on_done=on_line_done,
            on_error=lambda exc: self.error_occurred.emit(str(exc)),
        )

    def emergency_stop(self) -> None:
        self._controller.emergency_stop()
        self._poll_status()

    def shutdown(self) -> None:
        self._live_timer.stop()
        self._status_timer.stop()
        self._controller.emergency_stop()
        self._controller.close()

    def get_live_waveform(self, max_samples: int = 10_240) -> tuple[np.ndarray, np.ndarray, float]:
        return self._controller.get_live_waveform(max_samples=max_samples)

    def _run(self, fn) -> None:
        self._controller.run_async(
            fn,
            on_error=lambda exc: self.error_occurred.emit(str(exc)),
        )

    def _poll_status(self) -> None:
        current = self._controller.status
        if current != self._last_status:
            self._last_status = current
            self.status_changed.emit(current)

            if current.state is ControllerState.SCANNING:
                if not self._live_timer.isActive():
                    self._live_timer.start()
            elif self._live_timer.isActive():
                self._live_timer.stop()
                self._poll_live_waveform()

    def _poll_live_waveform(self) -> None:
        x, y, peak = self._controller.get_live_waveform(max_samples=10_240)
        if len(y) > 0:
            self.live_waveform_updated.emit(x, y, peak)

    def _on_scan_done_gui_thread(
        self,
        cfg: WaferScanConfig | LineScanConfig,
        lines: list,
    ) -> None:
        record = ScanRecord(
            scan_id=datetime.now().strftime("scan_%Y%m%d_%H%M%S"),
            created_at=datetime.now(),
            config=cfg,
            lines=lines,
        )
        self.scan_finished.emit(record)