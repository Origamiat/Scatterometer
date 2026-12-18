from pylablib.devices import Thorlabs
from pylablib.devices.Thorlabs import KinesisMotor
from .stage_interface import StageInterface, StageConfig, StageError
from typing import Literal
import math
import time


class KDC101Stage(StageInterface):
    """Controls two Thorlabs KDC101 DC servo controllers (X and Y axes).
    """

    def __init__(self, config: StageConfig) -> None:
        super().__init__(config)
        self._x: KinesisMotor | None = None
        self._y: KinesisMotor | None = None
        self._x_mm_per_unit: float = 1.0
        self._y_mm_per_unit: float = 1.0

    @property
    def is_connected(self) -> bool:
        return self._x is not None and self._y is not None

    def connect(self) -> None:
        with self._lock:
            if self.is_connected:
                return
            try:
                self._x = Thorlabs.KinesisMotor(self.config.x_addr, scale=self.config.x_scale)
                self._y = Thorlabs.KinesisMotor(self.config.y_addr, scale=self.config.y_scale)

                # Detect whether the scale is meters ("m") or custom mm units
                self._x_mm_per_unit = self._detect_mm_factor(self._x, self.config.x_scale)
                self._y_mm_per_unit = self._detect_mm_factor(self._y, self.config.y_scale)

                self.disable_x_trigger()
                self.set_motion_profile(
                    self.config.default_velocity_mm_s,
                    self.config.default_accel_mm_s2,
                    axis="both",
                )

            except Exception as exc:
                self.disconnect()
                raise StageError(f"Failed to connect to KDC101 controllers: {exc}") from exc

    def disconnect(self) -> None:
        with self._lock:
            for axis_name, dev in (("X", self._x), ("Y", self._y)):
                if dev is not None:
                    try:
                        if axis_name == "X":
                            self.disable_x_trigger()
                        dev.stop(immediate=False, sync=False)
                        dev.close()
                    except Exception as exc:
                        # logger.warning("Error closing KDC101 %s: %s", axis_name, exc)
                        pass
            self._x = None
            self._y = None

    def home(self, wait: bool = True, force: bool = True) -> None:
        self._require_connected()
        assert self._x is not None and self._y is not None
        with self._lock:
            self.disable_x_trigger()

            # force=True makes re-homing run even if already homed
            self._x.home(sync=False, force=force)
            self._y.home(sync=False, force=force)
        if wait:
            time.sleep(0.1)  # Allow controller status bits to enter homing state
            self._wait_until(
                lambda: not self._x.is_homing() and not self._y.is_homing(),
                timeout_s=90.0,
                label="homing",
            )

    def get_position(self) -> tuple[float, float]:
        self._require_connected()
        with self._lock:
            x_mm = self._x.get_position(scale=True) * self._x_mm_per_unit
            y_mm = self._y.get_position(scale=True) * self._y_mm_per_unit
            return (float(x_mm), float(y_mm))

    def set_motion_profile(
        self,
        velocity_mm_s: float,
        accel_mm_s2: float,
        axis: Literal["x", "y", "both"] = "both",
    ) -> None:
        self._require_connected()
        if velocity_mm_s <= 0 or accel_mm_s2 <= 0:
            raise ValueError("Velocity and acceleration must be positive.")

        with self._lock:
            if axis in ("x", "both"):
                self._x.setup_velocity(
                    max_velocity=velocity_mm_s / self._x_mm_per_unit,
                    acceleration=accel_mm_s2 / self._x_mm_per_unit,
                    scale=True,
                )
            if axis in ("y", "both"):
                self._y.setup_velocity(
                    max_velocity=velocity_mm_s / self._y_mm_per_unit,
                    acceleration=accel_mm_s2 / self._y_mm_per_unit,
                    scale=True,
                )

    def move_to(self, x_mm: float, y_mm: float, wait: bool = True) -> None:
        self._require_connected()
        self._validate_bounds(x_mm, y_mm)
        with self._lock:
            self._x.move_to(x_mm / self._x_mm_per_unit, scale=True)
            self._y.move_to(y_mm / self._y_mm_per_unit, scale=True)
        if wait:
            time.sleep(0.05)
            self._wait_until(
                lambda: not self._x.is_moving() and not self._y.is_moving(),
                timeout_s=60.0,
                label="move_to",
            )

    def configure_x_trigger(
        self,
        x_start_mm: float,
        x_end_mm: float,
        step_mm: float | None = None,
        pulse_width_s: float | None = None,
    ) -> tuple[float, int]:
        """Configure KDC101 X-axis TRIG1 to output 5V TTL pulses at exact positions."""
        self._require_connected()
        span_mm = abs(x_end_mm - x_start_mm)
        if span_mm <= 1e-6:
            raise ValueError("x_start_mm and x_end_mm must differ.")

        width = pulse_width_s if pulse_width_s is not None else self.config.trigger_pulse_width_s
        if step_mm is None:
            actual_step_mm = span_mm
            num_pulses = 2  # Pulse 1 at x_start_mm, Pulse 2 at x_end_mm
        else:
            actual_step_mm = step_mm
            num_pulses = int(math.floor(span_mm / step_mm)) + 1

        is_forward = x_end_mm > x_start_mm
        start_u = x_start_mm / self._x_mm_per_unit
        step_u = actual_step_mm / self._x_mm_per_unit

        with self._lock:
            if is_forward:
                self._x.setup_kcube_trigpos(
                    start_fw=start_u,
                    step_fw=step_u,
                    num_fw=num_pulses,
                    width=width,
                    ncycles=1,
                    scale=True,
                )
                trig_mode = "out_pulse_fw"
            else:
                self._x.setup_kcube_trigpos(
                    start_bk=start_u,
                    step_bk=step_u,
                    num_bk=num_pulses,
                    width=width,
                    ncycles=1,
                    scale=True,
                )
                trig_mode = "out_pulse_bk"

            self._x.setup_kcube_trigio(trig1_mode=trig_mode, trig1_pol=True)

        return (actual_step_mm, num_pulses)

    def disable_x_trigger(self) -> None:
        self._require_connected()
        with self._lock:
            for name, dev in (("X", self._x), ("Y", self._y)):
                res = dev.setup_kcube_trigio(
                    trig1_mode="off",
                    trig1_pol=True,
                    trig2_mode="off",
                    trig2_pol=True,
                )
                print(f"[DEBUG] {name} trigio after disable:", res) #TODO: remove debug print

    def stop(self, immediate: bool = False) -> None:
        """Stop both axes safely without colliding with an in-flight serial read."""
        if not self.is_connected:
            return
        with self._lock:
            for dev in (self._x, self._y):
                try:
                    dev.stop(immediate=immediate, sync=False)
                except Exception:
                    pass

    def _require_connected(self) -> None:
        if not self.is_connected:
            raise StageError("KDC101 stages are not connected. Call connect() first.")


    @staticmethod
    def _detect_mm_factor(motor, scale_cfg: str | float) -> float:
        """Convert pylablib physical units to millimeters.

        - When scale='stage' or a Thorlabs stage name (e.g. 'MTS50-Z8'), pylablib uses meters -> * 1000.
        - When scale is a float (steps per mm), pylablib already uses millimeters -> * 1.
        """
        units = motor.get_scale_units()
        if units == "m":
            return 1000.0
        if isinstance(scale_cfg, (int, float)):
            return 1.0
        raise StageError(
            f"Unsupported stage scale units '{units}'. Pass an explicit steps-per-mm float "
            f"in StageConfig.x_scale / y_scale (e.g. 34304.0 for Z8 actuators)."
        )

    def _wait_until(self, condition, timeout_s: float, label: str) -> None:
        deadline = time.monotonic() + timeout_s
        while True:
            with self._lock:
                if not self.is_connected or condition():
                    return
            if time.monotonic() > deadline:
                raise StageError(f"Timed out waiting for {label} after {timeout_s:.1f} s.")
            time.sleep(0.05)