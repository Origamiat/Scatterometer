import math
import threading
import time
from typing import Callable, Literal

from .stage_interface import StageInterface, StageConfig, StageError


class SimulatedStage(StageInterface):
    """Software simulator implementing the exact same StageInterface and TRIG1 timing.

    Pass trigger_callback(x_mm, y_mm, pulse_idx) to link this stage to the
    SimulatedTeensySensor in Issue #5.
    """

    def __init__(
        self,
        config: StageConfig,
        trigger_callback: Callable[[float, float, int], None] | None = None,
        realtime_factor: float = 1.0,
    ) -> None:
        super().__init__(config)
        self._trigger_callback = trigger_callback
        self._realtime_factor = realtime_factor
        self._connected = False
        self._x_mm = 0.0
        self._y_mm = 0.0
        self._vel_x = config.default_velocity_mm_s
        self._vel_y = config.default_velocity_mm_s
        self._accel_x = config.default_accel_mm_s2
        self._accel_y = config.default_accel_mm_s2
        self._stop_event = threading.Event()

        # Trigger state
        self._trig_enabled = False
        self._trig_positions: list[float] = []
        self._trig_direction: Literal[1, -1] = 1

    @property
    def is_connected(self) -> bool:
        return self._connected

    def connect(self) -> None:
        self._connected = True

    def disconnect(self) -> None:
        self.stop(immediate=True)
        self._connected = False

    def home(self, wait: bool = True, force: bool = False) -> None:
        self._require_connected()
        self.disable_x_trigger()
        self.move_to(0.0, 0.0, wait=wait)

    def get_position(self) -> tuple[float, float]:
        self._require_connected()
        return (self._x_mm, self._y_mm)

    def set_motion_profile(
        self,
        velocity_mm_s: float,
        accel_mm_s2: float,
        axis: Literal["x", "y", "both"] = "both",
    ) -> None:
        if velocity_mm_s <= 0 or accel_mm_s2 <= 0:
            raise ValueError("Velocity and acceleration must be positive.")
        if axis in ("x", "both"):
            self._vel_x = velocity_mm_s
            self._accel_x = accel_mm_s2
        if axis in ("y", "both"):
            self._vel_y = velocity_mm_s
            self._accel_y = accel_mm_s2

    def configure_x_trigger(
        self,
        x_start_mm: float,
        x_end_mm: float,
        step_mm: float | None = None,
        pulse_width_s: float | None = None,
    ) -> tuple[float, int]:
        self._require_connected()
        span_mm = abs(x_end_mm - x_start_mm)
        self._trig_direction = 1 if x_end_mm > x_start_mm else -1
        if step_mm is None:
            actual_step = span_mm
            num_pulses = 2
        else:
            actual_step = step_mm
            num_pulses = int(math.floor(span_mm / step_mm)) + 1

        self._trig_positions = [
            x_start_mm + self._trig_direction * i * actual_step
            for i in range(num_pulses)
        ]
        self._trig_enabled = True
        return (actual_step, num_pulses)

    def disable_x_trigger(self) -> None:
        self._trig_enabled = False
        self._trig_positions = []

    def move_to(self, x_mm: float, y_mm: float, wait: bool = True) -> None:
        self._require_connected()
        self._validate_bounds(x_mm, y_mm)
        self._stop_event.clear()

        dx = x_mm - self._x_mm
        dy = y_mm - self._y_mm
        tx = self._trapezoid_duration(abs(dx), self._vel_x, self._accel_x)
        ty = self._trapezoid_duration(abs(dy), self._vel_y, self._accel_y)
        total_t = max(tx, ty)

        if total_t == 0.0:
            return

        start_x, start_y = self._x_mm, self._y_mm
        next_pulse_idx = 0
        dt = 0.005  # 200 Hz internal simulation step
        t = 0.0

        while t < total_t and not self._stop_event.is_set():
            if self._realtime_factor > 0:
                time.sleep(min(dt, total_t - t) / self._realtime_factor)
            t = min(t + dt, total_t)
            frac_x = min(t / tx, 1.0) if tx > 0 else 1.0
            frac_y = min(t / ty, 1.0) if ty > 0 else 1.0

            prev_x = self._x_mm
            self._x_mm = start_x + dx * frac_x
            self._y_mm = start_y + dy * frac_y

            # Fire virtual TRIG1 pulses when crossing programmed X encoder positions
            if self._trig_enabled and self._trigger_callback is not None:
                while next_pulse_idx < len(self._trig_positions):
                    target = self._trig_positions[next_pulse_idx]
                    crossed = (
                        (self._trig_direction == 1 and prev_x < target <= self._x_mm)
                        or (self._trig_direction == -1 and prev_x > target >= self._x_mm)
                    )
                    if crossed:
                        self._trigger_callback(target, self._y_mm, next_pulse_idx)
                        next_pulse_idx += 1
                    else:
                        break

    def stop(self, immediate: bool = False) -> None:
        self._stop_event.set()

    def _require_connected(self) -> None:
        if not self._connected:
            raise StageError("SimulatedStage is not connected.")

    @staticmethod
    def _trapezoid_duration(dist: float, v: float, a: float) -> float:
        if dist <= 1e-9:
            return 0.0
        d_ramp = (v ** 2) / a
        if dist >= d_ramp:
            return (dist / v) + (v / a)
        return 2.0 * math.sqrt(dist / a)