from dataclasses import dataclass
from abc import ABC, abstractmethod
import logging
import math
import threading
from typing import Callable, Literal


logger = logging.getLogger(__name__)

class StageError(RuntimeError):
    """Base exception for stage communication or motion failures."""


class StageLimitError(StageError):
    """Raised when a requested move or scan exceeds configured travel limits."""


@dataclass(frozen=True)
class StageConfig:
    """Configuration for a 2-axis Thorlabs KDC101 wafer stage."""
    x_addr: str                             # Address of the usb controllers
    y_addr: str
    x_limits_mm: tuple[float, float] = (0.0, 12.0) #How far the stage can move in mm. Default is 12mm for the KDC101 stage.
    y_limits_mm: tuple[float, float] = (0.0, 12.0)
    # Use "stage" for auto-detection, a model string like "MTS50-Z8",
    x_scale: str | float = "stage" # scale factor, required by thorlabs library. Leave as "stage" to auto-detect from the controller, or specify a float for custom mm units.
    y_scale: str | float = "stage"
    default_velocity_mm_s: float = 1.0 # Velocity after acceleration 
    default_accel_mm_s2: float = 2.0 # Acceleration to get to default velocity 
    trigger_pulse_width_s: float = 0.001    # 1 ms TTL pulse on TRIG1
    ramp_margin_mm: float = 0.5             # Extra margin beyond v^2 / (2a) (which is below.)
    _distance_to_speed = default_velocity_mm_s ** 2 / (2.0 * default_accel_mm_s2) + ramp_margin_mm 


@dataclass(frozen=True)
class LineScanPlan:
    """Exact geometry of a constant-velocity scan line"""
    y_mm: float
    x_start_mm: float
    x_end_mm: float
    x_lead_in_mm: float
    x_lead_out_mm: float
    speed_mm_s: float
    accel_mm_s2: float
    direction: Literal[1, -1]               # +1 for forward (+X), -1 for reverse (-X)
    trigger_step_mm: float                  # Distance between TRIG1 pulses
    num_triggers: int                       # 2 for Start/End, >2 for periodic ticks

class StageInterface(ABC):
    """Abstract interface"""

    def __init__(self, config: StageConfig) -> None:
        self.config = config
        self._lock = threading.RLock()

    @property
    @abstractmethod
    def is_connected(self) -> bool:
        ...

    @abstractmethod
    def connect(self) -> None:
        ...

    @abstractmethod
    def disconnect(self) -> None:
        ...

    @abstractmethod
    def home(self, wait: bool = True) -> None:
        """Home both X and Y axes to (0.0, 0.0)."""
        ...

    @abstractmethod
    def get_position(self) -> tuple[float, float]:
        """Return current (x_mm, y_mm) position."""
        ...

    @abstractmethod
    def set_motion_profile(
        self,
        velocity_mm_s: float,
        accel_mm_s2: float,
        axis: Literal["x", "y", "both"] = "both",
    ) -> None:
        """Set smooth trapezoidal velocity and acceleration limits."""
        ...

    @abstractmethod
    def move_to(self, x_mm: float, y_mm: float, wait: bool = True) -> None:
        """Move smoothly to absolute (x_mm, y_mm) within travel limits."""
        ...

    def move_by(self, dx_mm: float = 0.0, dy_mm: float = 0.0, wait: bool = True) -> None:
        """Jog by a relative distance in +X, -X, +Y, or -Y."""
        cur_x, cur_y = self.get_position()
        self.move_to(cur_x + dx_mm, cur_y + dy_mm, wait=wait)

    @abstractmethod
    def configure_x_trigger(
        self,
        x_start_mm: float,
        x_end_mm: float,
        step_mm: float | None = None,
        pulse_width_s: float | None = None,
    ) -> tuple[float, int]:
        """Program X-axis TRIG1 to fire TTL pulses at exact encoder positions.

        If step_mm is None, fires exactly 2 pulses: one at x_start_mm and one at x_end_mm.
        Returns (actual_step_mm, num_pulses).
        """
        ...

    @abstractmethod
    def disable_x_trigger(self) -> None:
        """Disable TRIG1 output so jogging/homing never sends spurious pulses."""
        ...

    @abstractmethod
    def stop(self, immediate: bool = False) -> None:
        """Stop both axes. Use immediate=True for Emergency Stop."""
        ...

    def plan_line_scan(
        self,
        y_mm: float,
        x_start_mm: float,
        x_end_mm: float,
        speed_mm_s: float,
        accel_mm_s2: float | None = None,
        trigger_step_mm: float | None = None,
    ) -> LineScanPlan:
        """Compute ramp positions and validate all limits."""
        if speed_mm_s <= 0:
            raise ValueError("speed_mm_s must be positive.")
        accel = accel_mm_s2 if accel_mm_s2 is not None else self.config.default_accel_mm_s2
        if accel <= 0:
            raise ValueError("accel_mm_s2 must be positive.")
        if math.isclose(x_start_mm, x_end_mm, abs_tol=1e-6):
            raise ValueError("x_start_mm and x_end_mm must be different.")

        direction: Literal[1, -1] = 1 if x_end_mm > x_start_mm else -1
        span_mm = abs(x_end_mm - x_start_mm)

        # Ramp distance needed to reach constant speed before x_start and stop after x_end
        ramp_mm = (speed_mm_s ** 2) / (2.0 * accel) + self.config.ramp_margin_mm
        x_lead_in = x_start_mm - direction * ramp_mm
        x_lead_out = x_end_mm + direction * ramp_mm

        # Validate that the entire sweep (including acceleration zones) stays inside limits
        self._validate_bounds(x_lead_in, y_mm)
        self._validate_bounds(x_lead_out, y_mm)

        if trigger_step_mm is None:
            actual_step = span_mm
            num_triggers = 2  # Pulse 1 at x_start_mm, Pulse 2 at x_end_mm
        else:
            if trigger_step_mm <= 0:
                raise ValueError("trigger_step_mm must be positive.")
            num_triggers = int(math.floor(span_mm / trigger_step_mm)) + 1
            actual_step = trigger_step_mm

        return LineScanPlan(
            y_mm=y_mm,
            x_start_mm=x_start_mm,
            x_end_mm=x_end_mm,
            x_lead_in_mm=x_lead_in,
            x_lead_out_mm=x_lead_out,
            speed_mm_s=speed_mm_s,
            accel_mm_s2=accel,
            direction=direction,
            trigger_step_mm=actual_step,
            num_triggers=num_triggers,
        )

    def run_line_scan(
        self,
        y_mm: float,
        x_start_mm: float,
        x_end_mm: float,
        speed_mm_s: float,
        accel_mm_s2: float | None = None,
        trigger_step_mm: float | None = None,
        on_armed: Callable[[LineScanPlan], None] | None = None,
    ) -> LineScanPlan:
        """Execute a planned line scan.
          1. Disable TRIG1
          2. Move to (x_lead_in, y_mm) at default travel speed
          3. Apply scan speed/acceleration & arm KDC101 TRIG1
          4. Call on_armed(plan) -> Controller sends 'Run scan' to Teensy
          5. Sweep across to x_lead_out at constant velocity
          6. Disable TRIG1 and restore default travel velocity
        """
        plan = self.plan_line_scan(
            y_mm=y_mm,
            x_start_mm=x_start_mm,
            x_end_mm=x_end_mm,
            speed_mm_s=speed_mm_s,
            accel_mm_s2=accel_mm_s2,
            trigger_step_mm=trigger_step_mm,
        )

        # Disable triggers before positioning so crossing x_start won't misfire
        self.disable_x_trigger()

        # Set the motors to move to the starting place using their default velocity (fast)
        self.set_motion_profile(
            self.config.default_velocity_mm_s,
            self.config.default_accel_mm_s2,
            axis="both",
        )
        self.move_to(plan.x_lead_in_mm, plan.y_mm, wait=True)

        try:
            # Set the speed to the scan profile (slower than default) and arm the trigger output
            self.set_motion_profile(plan.speed_mm_s, plan.accel_mm_s2, axis="x")
            
            self.configure_x_trigger(
                x_start_mm=plan.x_start_mm,
                x_end_mm=plan.x_end_mm,
                step_mm=trigger_step_mm,
            )

            # A function to call after the stage is armed and ready to run, e.g. to tell the Teensy to start scanning
            if on_armed is not None:
                on_armed(plan)

            # Scan acroos the line 
            self.move_to(plan.x_lead_out_mm, plan.y_mm, wait=True)
        finally:
            # disable TRIG1 and restore set velocity
            try:
                self.disable_x_trigger()
                self.set_motion_profile(
                    self.config.default_velocity_mm_s,
                    self.config.default_accel_mm_s2,
                    axis="x",
                )
            except Exception as exc:
                logger.warning("Cleanup after line scan failed: %s", exc)

        return plan

    def _validate_bounds(self, x_mm: float, y_mm: float) -> None:
        x_min, x_max = self.config.x_limits_mm
        y_min, y_max = self.config.y_limits_mm
        eps = 1e-6
        if not (x_min - eps <= x_mm <= x_max + eps):
            raise StageLimitError(
                f"Requested X={x_mm:.3f} mm is outside travel limits [{x_min}, {x_max}] mm."
            )
        if not (y_min - eps <= y_mm <= y_max + eps):
            raise StageLimitError(
                f"Requested Y={y_mm:.3f} mm is outside travel limits [{y_min}, {y_max}] mm."
            )

    def __enter__(self) -> StageInterface:
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.disconnect()