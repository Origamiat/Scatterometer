from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from enum import Enum
import queue
import threading
import time
from typing import Callable, Iterator, Literal, TypeVar
from collections import deque
import numpy as np

from drivers.microprocessor.MicroprocessorOutput import MicroprocessorDataResponse
from drivers.microprocessor.ScannerInterface import ScannerError, ScannerInterface
from drivers.stage.stage_interface import LineScanPlan, StageInterface
from drivers.combine.line_processor import LineProcessor, PacketFlags, ProcessedLine

T = TypeVar("T")


class ControllerError(RuntimeError):
    """Top-level controller error for UI to catch and display."""


class ControllerState(Enum):
    DISCONNECTED = "DISCONNECTED"
    IDLE = "IDLE"
    MOVING = "MOVING"
    HOMING = "HOMING"
    SCANNING = "SCANNING"


@dataclass(frozen=True)
class SystemStatus:
    state: ControllerState
    x_mm: float | None
    y_mm: float | None
    laser_on: bool
    sensor_on: bool
    speed_mm_s: float | None = None

    @property
    def is_connected(self) -> bool:
        return self.state is not ControllerState.DISCONNECTED

    @property
    def is_busy(self) -> bool:
        return self.state in (
            ControllerState.MOVING,
            ControllerState.HOMING,
            ControllerState.SCANNING,
        )


@dataclass(frozen=True)
class WaferScanConfig:
    x_start_mm: float
    x_end_mm: float
    y_start_mm: float
    y_end_mm: float
    y_step_mm: float
    scan_speed_mm_s: float
    sample_rate_hz: int = 100_000
    scan_flags: int = 0
    accel_mm_s2: float | None = None
    trigger_step_mm: float | None = None
    serpentine: bool = True

@dataclass(frozen=True)
class LineScanConfig:
    """Parameters for a single-line scan (mirrors ScatterometerController.scan_line)."""
    y_mm: float
    x_start_mm: float
    x_end_mm: float
    scan_speed_mm_s: float
    sample_rate_hz: int = 100_000
    scan_flags: int = 0
    accel_mm_s2: float | None = None
    trigger_step_mm: float | None = None


class ScatterometerController:

    _POST_SWEEP_DRAIN_S = 0.15
    _POLL_INTERVAL_S = 0.15

    def __init__(
        self,
        stage: StageInterface,
        scanner: ScannerInterface,
        processor: LineProcessor | None = None,
    ) -> None:
        self._stage = stage
        self._scanner = scanner
        self._processor = processor or LineProcessor()

        self._op_lock = threading.Lock()       
        self._status_lock = threading.Lock()   
        self._abort_event = threading.Event()
        self._stop_poller = threading.Event()
        self._poller_thread: threading.Thread | None = None
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ControllerOp")

        self._state = ControllerState.DISCONNECTED
        self._position: tuple[float, float] | None = None
        self._laser_on = False
        self._sensor_on = False

        self._live_lock = threading.Lock()
        self._live_chunks: deque[np.ndarray] = deque(maxlen=20)  # 20 * 1024 = 20,480 recent samples
        self._live_sample_cursor: int = 0
        self._live_peak: float = 0.0


    @property
    def is_connected(self) -> bool:
        return self._stage.is_connected and self._scanner.is_connected

    @property
    def status(self) -> SystemStatus:
        """Instant, thread-safe snapshot (safe to call from UI timer every 50-100 ms)."""
        with self._status_lock:
            x, y = self._position if self._position is not None else (None, None)
            # speed = self._stage.get_speed() if self._stage.is_connected else None
            return SystemStatus(
                state=self._state,
                x_mm=x,
                y_mm=y,
                laser_on=self._laser_on,
                sensor_on=self._sensor_on,
            )

    def run_async(
        self,
        fn: Callable[[], T],
        on_done: Callable[[T], None] | None = None,
        on_error: Callable[[Exception], None] | None = None,
    ) -> Future[T]:
        """Run any controller method off the UI thread without managing threads in the UI."""
        def wrapped() -> T:
            try:
                result = fn()
            except Exception as exc:
                if on_error is not None:
                    on_error(exc)
                raise
            if on_done is not None:
                on_done(result)
            return result

        return self._executor.submit(wrapped)

    # --- Lifecycle & Safety ---

    def connect(self) -> None:
        """Connect both subsystems and start background position polling."""
        with self._op_lock:
            try:
                self._stage.connect()
                if self._scanner.connect() is False:
                    raise ScannerError("Could not find/open Teensy microprocessor over USB.")
                self._scanner.clear_queues()
                pos = self._stage.get_position()
                with self._status_lock:
                    self._position = pos
                    self._state = ControllerState.IDLE
                self._start_poller()
            except Exception as exc:
                self._teardown()
                raise ControllerError(f"Hardware connection failed: {exc}") from exc

    def disconnect(self) -> None:
        """Stop poller, safely power down laser/sensor, stop motion, and disconnect."""
        self._abort_event.set()
        self._stop_poller_thread()
        self._teardown()

    def close(self) -> None:
        """Call once on app exit to disconnect hardware and shut down the worker."""
        self.disconnect()
        self._executor.shutdown(wait=False)

    def emergency_stop(self) -> None:
        """Thread-safe immediate stop; never blocks on _op_lock."""
        self._abort_event.set()
        self._safe_call(lambda: self._stage.stop(immediate=True))
        if self._scanner.is_connected:
            self._safe_call(self._scanner.abort)
            self._safe_call(lambda: self.set_laser(False))
            self._safe_call(lambda: self.set_sensor(False))

    # --- Individual Stage & Microprocessor Controls (Facade) ---

    def get_position(self) -> tuple[float, float]:
        """Read fresh (x_mm, y_mm) from stage and refresh cached status."""
        self._require_connected()
        pos = self._stage.get_position()
        with self._status_lock:
            self._position = pos
        return pos

    def home(self) -> None:
        """Home both axes with laser forced off."""
        with self._operation(ControllerState.HOMING):
            self.set_laser(False)
            self._stage.home(wait=True)

    def move_to(self, x_mm: float, y_mm: float) -> None:
        with self._operation(ControllerState.MOVING):
            self._stage.move_to(x_mm, y_mm, wait=True)

    def jog(self, dx_mm: float = 0.0, dy_mm: float = 0.0) -> None:
        with self._operation(ControllerState.MOVING):
            self._stage.move_by(dx_mm=dx_mm, dy_mm=dy_mm, wait=True)

    def set_motion_profile(
        self,
        velocity_mm_s: float,
        accel_mm_s2: float,
        axis: Literal["x", "y", "both"] = "both",
    ) -> None:
        with self._operation(ControllerState.MOVING):
            self._stage.set_motion_profile(velocity_mm_s, accel_mm_s2, axis=axis)

    def set_laser(self, enabled: bool) -> None:
        self._require_connected()
        self._scanner.set_laser(enabled)
        with self._status_lock:
            self._laser_on = enabled

    def set_sensor(self, enabled: bool) -> None:
        self._require_connected()
        self._scanner.set_sensor(enabled)
        with self._status_lock:
            self._sensor_on = enabled

    def abort_scanner(self) -> None:
        self._require_connected()
        self._scanner.abort()

    def scan_line(
        self,
        cfg: LineScanConfig
    ) -> ProcessedLine:
        """Execute one hardware-triggered scan line and return aligned intensity data."""
        with self._operation(ControllerState.SCANNING):
            self._abort_event.clear()
            return self._scan_line_unlocked(
                y_mm=cfg.y_mm,
                x_start_mm= cfg.x_start_mm,
                x_end_mm=cfg.x_end_mm,
                speed_mm_s=cfg.scan_speed_mm_s,
                sample_rate_hz=cfg.sample_rate_hz,
                scan_flags=cfg.scan_flags,
                accel_mm_s2=cfg.accel_mm_s2,
                trigger_step_mm=cfg.trigger_step_mm,
            )

    def scan_wafer(
        self,
        cfg: WaferScanConfig,
        on_line_complete: Callable[[int, int, ProcessedLine], None] | None = None,
    ) -> list[ProcessedLine]:
        """Run a full 2D raster scan across Y."""
        if cfg.y_step_mm <= 0:
            raise ValueError("y_step_mm must be positive.")

        y_positions = self._build_y_positions(cfg.y_start_mm, cfg.y_end_mm, cfg.y_step_mm)
        results: list[ProcessedLine] = []

        with self._operation(ControllerState.SCANNING):
            self._abort_event.clear()
            self.set_sensor(True)
            self.set_laser(True)
            try:
                for idx, y_mm in enumerate(y_positions):
                    if self._abort_event.is_set():
                        break

                    reverse = cfg.serpentine and (idx % 2 == 1)
                    x0 = cfg.x_end_mm if reverse else cfg.x_start_mm
                    x1 = cfg.x_start_mm if reverse else cfg.x_end_mm

                    line = self._scan_line_unlocked(
                        y_mm=y_mm,
                        x_start_mm=x0,
                        x_end_mm=x1,
                        speed_mm_s=cfg.scan_speed_mm_s,
                        sample_rate_hz=cfg.sample_rate_hz,
                        scan_flags=cfg.scan_flags,
                        accel_mm_s2=cfg.accel_mm_s2,
                        trigger_step_mm=cfg.trigger_step_mm,
                    )
                    results.append(line)
                    if on_line_complete is not None:
                        on_line_complete(idx, len(y_positions), line)
            finally:
                self._safe_call(lambda: self.set_laser(False))
                self._safe_call(lambda: self.set_sensor(False))

        return results

    def get_live_waveform(self, max_samples: int = 10_240) -> tuple[np.ndarray, np.ndarray, float]:
        """Return (sample_indices, intensities, peak_value) for the 30 FPS live graph."""
        with self._live_lock:
            if not self._live_chunks:
                return np.empty(0, dtype=np.float32), np.empty(0, dtype=np.float32), self._live_peak
            chunks = list(self._live_chunks)
            cursor = self._live_sample_cursor
            peak = self._live_peak

        y = np.concatenate(chunks)
        if len(y) > max_samples:
            y = y[-max_samples:]
        x = np.arange(cursor - len(y), cursor, dtype=np.float32)
        return x, y.astype(np.float32, copy=False), peak

    # --- Internal Implementation ---

    def _scan_line_unlocked(
        self,
        y_mm: float,
        x_start_mm: float,
        x_end_mm: float,
        speed_mm_s: float,
        sample_rate_hz: int,
        scan_flags: int,
        accel_mm_s2: float | None,
        trigger_step_mm: float | None,
    ) -> ProcessedLine:
        self._stage.plan_line_scan(
            y_mm=y_mm,
            x_start_mm=x_start_mm,
            x_end_mm=x_end_mm,
            speed_mm_s=speed_mm_s,
            accel_mm_s2=accel_mm_s2,
            trigger_step_mm=trigger_step_mm,
        )

        self._scanner.clear_queues()
        packets: list[MicroprocessorDataResponse] = []
        sweep_done = threading.Event()
        collector_error: list[Exception] = []

        collector = threading.Thread(
            target=self._collect_packets,
            args=(packets, sweep_done, collector_error),
            name="LinePacketCollector",
            daemon=True,
        )

        def on_stage_armed(_plan: LineScanPlan) -> None:
            if self._abort_event.is_set():
                raise ControllerError("Scan aborted before arming Teensy.")
            collector.start()
            self._scanner.run_scan(scan_rate=sample_rate_hz, flags=scan_flags)

        try:
            plan = self._stage.run_line_scan(
                y_mm=y_mm,
                x_start_mm=x_start_mm,
                x_end_mm=x_end_mm,
                speed_mm_s=speed_mm_s,
                accel_mm_s2=accel_mm_s2,
                trigger_step_mm=trigger_step_mm,
                on_armed=on_stage_armed,
            )
        except Exception:
            sweep_done.set()
            if collector.is_alive():
                collector.join(timeout=1.0)
            self._safe_call(self._scanner.abort)
            raise

        sweep_done.set()
        if collector.is_alive():
            collector.join(timeout=2.0)

        if collector_error:
            raise ControllerError(f"Packet collection failed: {collector_error[0]}") from collector_error[0]

        self._check_scanner_errors()
        return self._processor.process_line(plan, packets)

    def _collect_packets(
        self,
        packets: list[MicroprocessorDataResponse],
        sweep_done: threading.Event,
        collector_error: list[Exception],
    ) -> None:
        quiet_since: float | None = None
        try:
            while not self._abort_event.is_set():
                try:
                    pkt = self._scanner.data_queue.get(timeout=0.05)
                    packets.append(pkt)
                    with self._live_lock:
                        self._live_chunks.append(pkt.intensities)
                        self._live_sample_cursor += len(pkt.intensities)
                        pkt_max = float(pkt.intensities.max())
                        if pkt_max > self._live_peak:
                            self._live_peak = pkt_max
                    quiet_since = None
                    if PacketFlags(pkt.flags) & PacketFlags.LINE_END:
                        break
                except queue.Empty:
                    if sweep_done.is_set():
                        now = time.monotonic()
                        if quiet_since is None:
                            quiet_since = now
                        elif now - quiet_since >= self._POST_SWEEP_DRAIN_S:
                            break
        except Exception as exc:
            collector_error.append(exc)

    @contextmanager
    def _operation(self, state: ControllerState) -> Iterator[None]:
        self._require_connected()
        if not self._op_lock.acquire(blocking=False):
            raise ControllerError(f"Controller is busy ({self.status.state.value}).")
        with self._status_lock:
            self._state = state
        try:
            yield
        finally:
            if self._stage.is_connected:
                self._safe_call(self._refresh_cached_position)
            with self._status_lock:
                self._state = ControllerState.IDLE if self.is_connected else ControllerState.DISCONNECTED
            self._op_lock.release()

    def _start_poller(self) -> None:
        self._stop_poller.clear()
        self._poller_thread = threading.Thread(
            target=self._poll_position_loop,
            name="StagePositionPoller",
            daemon=True,
        )
        self._poller_thread.start()

    def _stop_poller_thread(self) -> None:
        self._stop_poller.set()
        if self._poller_thread is not None and self._poller_thread.is_alive():
            self._poller_thread.join(timeout=1.0)
        self._poller_thread = None

    def _poll_position_loop(self) -> None:
        while not self._stop_poller.is_set():
            if self._stage.is_connected:
                self._safe_call(self._refresh_cached_position)
            self._stop_poller.wait(self._POLL_INTERVAL_S)

    def _refresh_cached_position(self) -> None:
        pos = self._stage.get_position()
        with self._status_lock:
            self._position = pos

    def _teardown(self) -> None:
        if self._scanner.is_connected:
            self._safe_call(lambda: self._scanner.set_laser(False))
            self._safe_call(lambda: self._scanner.set_sensor(False))
            self._safe_call(self._scanner.disconnect)
        if self._stage.is_connected:
            self._safe_call(lambda: self._stage.stop(immediate=False))
            self._safe_call(self._stage.disconnect)
        with self._status_lock:
            self._state = ControllerState.DISCONNECTED
            self._position = None
            self._laser_on = False
            self._sensor_on = False

    def _require_connected(self) -> None:
        if not self.is_connected:
            raise ControllerError("Both stage and scanner must be connected first.")

    def _check_scanner_errors(self) -> None:
        codes: list[int] = []
        while True:
            try:
                codes.append(self._scanner.error_queue.get_nowait())
            except queue.Empty:
                break
        if codes:
            raise ScannerError(f"Teensy reported error codes during scan: {codes}")

    @staticmethod
    def _safe_call(fn: Callable[[], None]) -> None:
        try:
            fn()
        except Exception:
            pass

    @staticmethod
    def _build_y_positions(y_start: float, y_end: float, step: float) -> list[float]:
        direction = 1.0 if y_end >= y_start else -1.0
        span = abs(y_end - y_start)
        count = int(span // step) + 1
        return [y_start + direction * i * step for i in range(count)]