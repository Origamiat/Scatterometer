# TEMPORARY JUST TO TEST. 
import queue
import threading
import time
import tkinter as tk
from tkinter import scrolledtext, ttk
from typing import Callable

from frontend.src.drivers.stage.kcd101_stage import KDC101Stage
from frontend.src.drivers.stage.stage_interface import (
    LineScanPlan,
    StageConfig,
    StageError,
    StageInterface,
    StageLimitError,
)
from frontend.src.drivers.stage.simulated_stage import SimulatedStage


def _parse_scale(value: str) -> str | float:
    text = value.strip()
    try:
        return float(text)
    except ValueError:
        return text


class StageTestUI:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Thorlabs KDC101 Stage Test Bench")
        self.root.geometry("920x740")
        self.root.minsize(840, 680)

        self.stage: StageInterface | None = None
        self._busy = False
        self._stop_polling = threading.Event()
        self._ui_queue: queue.Queue[Callable[[], None]] = queue.Queue()

        # Connection variables (defaults match your current test script)
        self.var_sim = tk.BooleanVar(value=False)
        self.var_x_addr = tk.StringVar(value="27263909")
        self.var_y_addr = tk.StringVar(value="27263896")
        self.var_x_min = tk.StringVar(value="0.0")
        self.var_x_max = tk.StringVar(value="12.0")
        self.var_y_min = tk.StringVar(value="0.0")
        self.var_y_max = tk.StringVar(value="12.0")
        self.var_scale = tk.StringVar(value="stage")

        # Status & position
        self.var_status = tk.StringVar(value="DISCONNECTED")
        self.var_pos_x = tk.StringVar(value="---")
        self.var_pos_y = tk.StringVar(value="---")

        # Motion inputs
        self.var_jog_step = tk.StringVar(value="1.0")
        self.var_goto_x = tk.StringVar(value="5.0")
        self.var_goto_y = tk.StringVar(value="5.0")

        # Profile inputs
        self.var_vel = tk.StringVar(value="2.0")
        self.var_accel = tk.StringVar(value="2.0")
        self.var_axis = tk.StringVar(value="both")

        # Line scan inputs
        self.var_scan_y = tk.StringVar(value="5.0")
        self.var_scan_x0 = tk.StringVar(value="2.0")
        self.var_scan_x1 = tk.StringVar(value="10.0")
        self.var_scan_speed = tk.StringVar(value="1.0")
        self.var_scan_accel = tk.StringVar(value="1.0")
        self.var_scan_trig_step = tk.StringVar(value="")  # Blank = Start/End only

        self._motion_widgets: list[ttk.Widget] = []

        self._build_ui()
        self._update_widget_states()

        # Drain UI queue every 50 ms on the main thread
        self.root.after(50, self._process_ui_queue)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # Start background position poller
        self._poller_thread = threading.Thread(target=self._poll_position_loop, daemon=True)
        self._poller_thread.start()

    # =========================================================================
    # UI LAYOUT
    # =========================================================================
    def _build_ui(self) -> None:
        outer = ttk.Frame(self.root, padding=10)
        outer.pack(fill=tk.BOTH, expand=True)
        outer.columnconfigure(0, weight=1)
        outer.columnconfigure(1, weight=1)
        outer.rowconfigure(2, weight=1)

        self._build_connection_frame(outer)

        left_col = ttk.Frame(outer)
        left_col.grid(row=1, column=0, sticky="nsew", padx=(0, 6), pady=8)
        left_col.columnconfigure(0, weight=1)
        self._build_status_and_safety_frame(left_col)
        self._build_jog_frame(left_col)

        right_col = ttk.Frame(outer)
        right_col.grid(row=1, column=1, sticky="nsew", padx=(6, 0), pady=8)
        right_col.columnconfigure(0, weight=1)
        self._build_goto_frame(right_col)
        self._build_profile_frame(right_col)
        self._build_line_scan_frame(right_col)

        self._build_log_frame(outer)

    def _build_connection_frame(self, parent: ttk.Frame) -> None:
        frame = ttk.LabelFrame(parent, text="1. Connection & Config", padding=8)
        frame.grid(row=0, column=0, columnspan=2, sticky="ew")

        row0 = ttk.Frame(frame)
        row0.pack(fill=tk.X, pady=(0, 6))

        ttk.Checkbutton(row0, text="Use Simulator", variable=self.var_sim).pack(side=tk.LEFT, padx=(0, 12))
        ttk.Label(row0, text="X Addr:").pack(side=tk.LEFT)
        ttk.Entry(row0, textvariable=self.var_x_addr, width=12).pack(side=tk.LEFT, padx=(2, 10))
        ttk.Label(row0, text="Y Addr:").pack(side=tk.LEFT)
        ttk.Entry(row0, textvariable=self.var_y_addr, width=12).pack(side=tk.LEFT, padx=(2, 10))
        ttk.Label(row0, text="Scale:").pack(side=tk.LEFT)
        ttk.Entry(row0, textvariable=self.var_scale, width=10).pack(side=tk.LEFT, padx=(2, 10))

        self.btn_scan_usb = ttk.Button(row0, text="List USB Devices", command=self._list_devices)
        self.btn_scan_usb.pack(side=tk.RIGHT, padx=(6, 0))
        self.btn_disconnect = ttk.Button(row0, text="Disconnect", command=self._disconnect)
        self.btn_disconnect.pack(side=tk.RIGHT, padx=(6, 0))
        self.btn_connect = ttk.Button(row0, text="Connect", command=self._connect)
        self.btn_connect.pack(side=tk.RIGHT)

        row1 = ttk.Frame(frame)
        row1.pack(fill=tk.X)
        ttk.Label(row1, text="X Limits (mm):").pack(side=tk.LEFT)
        ttk.Entry(row1, textvariable=self.var_x_min, width=6).pack(side=tk.LEFT, padx=2)
        ttk.Label(row1, text="to").pack(side=tk.LEFT)
        ttk.Entry(row1, textvariable=self.var_x_max, width=6).pack(side=tk.LEFT, padx=(2, 14))

        ttk.Label(row1, text="Y Limits (mm):").pack(side=tk.LEFT)
        ttk.Entry(row1, textvariable=self.var_y_min, width=6).pack(side=tk.LEFT, padx=2)
        ttk.Label(row1, text="to").pack(side=tk.LEFT)
        ttk.Entry(row1, textvariable=self.var_y_max, width=6).pack(side=tk.LEFT, padx=(2, 14))

        ttk.Label(row1, text="Status:").pack(side=tk.LEFT)
        self.lbl_status = ttk.Label(row1, textvariable=self.var_status, font=("TkDefaultFont", 9, "bold"))
        self.lbl_status.pack(side=tk.LEFT, padx=4)

    def _build_status_and_safety_frame(self, parent: ttk.Frame) -> None:
        frame = ttk.LabelFrame(parent, text="2. Position & Safety", padding=8)
        frame.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        frame.columnconfigure(0, weight=1)
        frame.columnconfigure(1, weight=1)

        pos_row = ttk.Frame(frame)
        pos_row.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))

        ttk.Label(pos_row, text="X:", font=("Consolas", 14, "bold")).pack(side=tk.LEFT)
        ttk.Label(pos_row, textvariable=self.var_pos_x, font=("Consolas", 14), width=10).pack(side=tk.LEFT)
        ttk.Label(pos_row, text="Y:", font=("Consolas", 14, "bold")).pack(side=tk.LEFT, padx=(16, 0))
        ttk.Label(pos_row, textvariable=self.var_pos_y, font=("Consolas", 14), width=10).pack(side=tk.LEFT)

        btn_home = ttk.Button(frame, text="Home Both (0, 0)", command=self._home)
        btn_home.grid(row=1, column=0, sticky="ew", padx=(0, 4), pady=(0, 6))
        self._motion_widgets.append(btn_home)

        btn_soft_stop = ttk.Button(frame, text="Soft Stop", command=lambda: self._stop(immediate=False))
        btn_soft_stop.grid(row=1, column=1, sticky="ew", padx=(4, 0), pady=(0, 6))

        # Big red Emergency Stop — always enabled when connected
        self.btn_estop = tk.Button(
            frame,
            text="EMERGENCY STOP (IMMEDIATE)",
            bg="#c62828",
            fg="white",
            activebackground="#8e0000",
            activeforeground="white",
            font=("TkDefaultFont", 10, "bold"),
            height=2,
            command=lambda: self._stop(immediate=True),
        )
        self.btn_estop.grid(row=2, column=0, columnspan=2, sticky="ew")

    def _build_jog_frame(self, parent: ttk.Frame) -> None:
        frame = ttk.LabelFrame(parent, text="3. Jog Controls (Relative Move)", padding=8)
        frame.grid(row=1, column=0, sticky="nsew")

        step_row = ttk.Frame(frame)
        step_row.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(step_row, text="Jog Distance (mm):").pack(side=tk.LEFT)
        ttk.Entry(step_row, textvariable=self.var_jog_step, width=8).pack(side=tk.LEFT, padx=6)

        # Quick step presets
        preset_row = ttk.Frame(frame)
        preset_row.pack(fill=tk.X, pady=(0, 10))
        ttk.Label(preset_row, text="Presets:").pack(side=tk.LEFT, padx=(0, 6))
        for val in ("0.1", "0.5", "1.0", "2.0", "5.0"):
            ttk.Button(
                preset_row,
                text=val,
                width=5,
                command=lambda v=val: self.var_jog_step.set(v),
            ).pack(side=tk.LEFT, padx=2)

        # D-pad grid
        dpad = ttk.Frame(frame)
        dpad.pack(pady=4)

        btn_yp = ttk.Button(dpad, text="+Y", width=10, command=lambda: self._jog(0, 1))
        btn_xm = ttk.Button(dpad, text="-X", width=10, command=lambda: self._jog(-1, 0))
        btn_xp = ttk.Button(dpad, text="+X", width=10, command=lambda: self._jog(1, 0))
        btn_ym = ttk.Button(dpad, text="-Y", width=10, command=lambda: self._jog(0, -1))

        btn_yp.grid(row=0, column=1, padx=4, pady=4, ipady=6)
        btn_xm.grid(row=1, column=0, padx=4, pady=4, ipady=6)
        ttk.Label(dpad, text="XY", anchor="center").grid(row=1, column=1)
        btn_xp.grid(row=1, column=2, padx=4, pady=4, ipady=6)
        btn_ym.grid(row=2, column=1, padx=4, pady=4, ipady=6)

        self._motion_widgets.extend([btn_yp, btn_xm, btn_xp, btn_ym])

    def _build_goto_frame(self, parent: ttk.Frame) -> None:
        frame = ttk.LabelFrame(parent, text="4. Go To Absolute Coordinates", padding=8)
        frame.grid(row=0, column=0, sticky="ew", pady=(0, 8))

        row = ttk.Frame(frame)
        row.pack(fill=tk.X)
        ttk.Label(row, text="X (mm):").pack(side=tk.LEFT)
        ttk.Entry(row, textvariable=self.var_goto_x, width=8).pack(side=tk.LEFT, padx=(4, 10))
        ttk.Label(row, text="Y (mm):").pack(side=tk.LEFT)
        ttk.Entry(row, textvariable=self.var_goto_y, width=8).pack(side=tk.LEFT, padx=(4, 10))

        btn_goto = ttk.Button(row, text="Move To", command=self._move_to)
        btn_goto.pack(side=tk.LEFT, padx=(0, 6))
        btn_limit = ttk.Button(row, text="Test Limit Error", command=self._test_limit_error)
        btn_limit.pack(side=tk.LEFT)
        self._motion_widgets.extend([btn_goto, btn_limit])

    def _build_profile_frame(self, parent: ttk.Frame) -> None:
        frame = ttk.LabelFrame(parent, text="5. Motion Profile", padding=8)
        frame.grid(row=1, column=0, sticky="ew", pady=(0, 8))

        row = ttk.Frame(frame)
        row.pack(fill=tk.X)
        ttk.Label(row, text="Vel (mm/s):").pack(side=tk.LEFT)
        ttk.Entry(row, textvariable=self.var_vel, width=6).pack(side=tk.LEFT, padx=(4, 8))
        ttk.Label(row, text="Accel (mm/s²):").pack(side=tk.LEFT)
        ttk.Entry(row, textvariable=self.var_accel, width=6).pack(side=tk.LEFT, padx=(4, 8))
        ttk.Label(row, text="Axis:").pack(side=tk.LEFT)
        ttk.Combobox(
            row, textvariable=self.var_axis, values=("both", "x", "y"), width=5, state="readonly"
        ).pack(side=tk.LEFT, padx=(4, 8))

        btn_apply = ttk.Button(row, text="Apply", command=self._apply_profile)
        btn_apply.pack(side=tk.LEFT)
        self._motion_widgets.append(btn_apply)

    def _build_line_scan_frame(self, parent: ttk.Frame) -> None:
        frame = ttk.LabelFrame(parent, text="6. Triggered Line Scan (TRIG1)", padding=8)
        frame.grid(row=2, column=0, sticky="ew")

        grid = ttk.Frame(frame)
        grid.pack(fill=tk.X, pady=(0, 6))

        fields = [
            ("Y (mm):", self.var_scan_y, 0, 0),
            ("X Start:", self.var_scan_x0, 0, 2),
            ("X End:", self.var_scan_x1, 0, 4),
            ("Speed:", self.var_scan_speed, 1, 0),
            ("Accel:", self.var_scan_accel, 1, 2),
            ("Trig Step:", self.var_scan_trig_step, 1, 4),
        ]
        for label, var, r, c in fields:
            ttk.Label(grid, text=label).grid(row=r, column=c, sticky="e", padx=(4, 2), pady=2)
            ttk.Entry(grid, textvariable=var, width=7).grid(row=r, column=c + 1, sticky="w", padx=(0, 6), pady=2)

        btn_row = ttk.Frame(frame)
        btn_row.pack(fill=tk.X)
        btn_plan = ttk.Button(btn_row, text="Preview Plan", command=self._preview_line_scan)
        btn_run = ttk.Button(btn_row, text="Run Line Scan", command=self._run_line_scan)
        btn_disarm = ttk.Button(btn_row, text="Disable TRIG1", command=self._disable_trigger)

        btn_plan.pack(side=tk.LEFT, padx=(0, 6))
        btn_run.pack(side=tk.LEFT, padx=(0, 6))
        btn_disarm.pack(side=tk.LEFT)
        self._motion_widgets.extend([btn_plan, btn_run, btn_disarm])

    def _build_log_frame(self, parent: ttk.Frame) -> None:
        frame = ttk.LabelFrame(parent, text="Event & Trigger Log", padding=6)
        frame.grid(row=2, column=0, columnspan=2, sticky="nsew")
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)

        self.txt_log = scrolledtext.ScrolledText(frame, height=10, state=tk.DISABLED, font=("Consolas", 9))
        self.txt_log.grid(row=0, column=0, sticky="nsew")

        ttk.Button(frame, text="Clear Log", command=self._clear_log).grid(
            row=1, column=0, sticky="e", pady=(4, 0)
        )

    # =========================================================================
    # THREADING, LOGGING & STATE HELPERS
    # =========================================================================
    def _post(self, fn: Callable[[], None]) -> None:
        self._ui_queue.put(fn)

    def _process_ui_queue(self) -> None:
        while True:
            try:
                fn = self._ui_queue.get_nowait()
            except queue.Empty:
                break
            fn()
        self.root.after(50, self._process_ui_queue)

    def _log(self, msg: str) -> None:
        stamp = time.strftime("%H:%M:%S")
        line = f"[{stamp}] {msg}\n"

        def append() -> None:
            self.txt_log.configure(state=tk.NORMAL)
            self.txt_log.insert(tk.END, line)
            self.txt_log.see(tk.END)
            self.txt_log.configure(state=tk.DISABLED)

        self._post(append)

    def _clear_log(self) -> None:
        self.txt_log.configure(state=tk.NORMAL)
        self.txt_log.delete("1.0", tk.END)
        self.txt_log.configure(state=tk.DISABLED)

    def _update_widget_states(self) -> None:
        connected = self.stage is not None and self.stage.is_connected
        self.btn_connect.configure(state=tk.DISABLED if (connected or self._busy) else tk.NORMAL)
        self.btn_disconnect.configure(state=tk.NORMAL if (connected and not self._busy) else tk.DISABLED)
        self.btn_estop.configure(state=tk.NORMAL if connected else tk.DISABLED)

        motion_state = tk.NORMAL if (connected and not self._busy) else tk.DISABLED
        for widget in self._motion_widgets:
            widget.configure(state=motion_state)

        if not connected:
            self.var_status.set("DISCONNECTED")
            self.var_pos_x.set("---")
            self.var_pos_y.set("---")
        elif self._busy:
            self.var_status.set("BUSY / MOVING...")
        else:
            mode = "SIMULATOR" if self.var_sim.get() else "REAL KDC101"
            self.var_status.set(f"READY ({mode})")

    def _run_task(self, label: str, task: Callable[[], None]) -> None:
        if self._busy:
            self._log(f"Ignored '{label}': another motion is still running.")
            return
        self._busy = True
        self._update_widget_states()

        def worker() -> None:
            try:
                self._log(f"Starting: {label}")
                task()
                self._log(f"Done: {label}")
            except StageLimitError as exc:
                self._log(f"LIMIT BLOCKED: {exc}")
            except (StageError, ValueError) as exc:
                self._log(f"ERROR ({label}): {exc}")
            except Exception as exc:
                self._log(f"UNEXPECTED ERROR ({label}): {type(exc).__name__}: {exc}")
            finally:
                def finish() -> None:
                    self._busy = False
                    self._update_widget_states()

                self._post(finish)

        threading.Thread(target=worker, daemon=True).start()

    def _poll_position_loop(self) -> None:
        while not self._stop_polling.is_set():
            stage = self.stage
            if stage is not None and stage.is_connected:
                try:
                    x_mm, y_mm = stage.get_position()
                    self._post(lambda x=x_mm, y=y_mm: (
                        self.var_pos_x.set(f"{x:7.3f} mm"),
                        self.var_pos_y.set(f"{y:7.3f} mm"),
                    ))
                except Exception:
                    pass
            time.sleep(0.2)

    # =========================================================================
    # STAGE ACTIONS
    # =========================================================================
    def _list_devices(self) -> None:
        def task() -> None:
            from pylablib.devices import Thorlabs
            devices = Thorlabs.list_kinesis_devices()
            self._log(f"Detected Thorlabs devices: {devices}")

        threading.Thread(target=task, daemon=True).start()

    def _build_config(self) -> StageConfig:
        scale = _parse_scale(self.var_scale.get())
        return StageConfig(
            x_addr=self.var_x_addr.get().strip(),
            y_addr=self.var_y_addr.get().strip(),
            x_limits_mm=(float(self.var_x_min.get()), float(self.var_x_max.get())),
            y_limits_mm=(float(self.var_y_min.get()), float(self.var_y_max.get())),
            x_scale=scale,
            y_scale=scale,
            default_velocity_mm_s=float(self.var_vel.get()),
            default_accel_mm_s2=float(self.var_accel.get()),
        )

    def _on_sim_trigger(self, x_mm: float, y_mm: float, pulse_idx: int) -> None:
        self._log(f"  >>> SIM TRIG1 pulse #{pulse_idx} at X={x_mm:.3f} mm, Y={y_mm:.3f} mm")

    def _connect(self) -> None:
        try:
            cfg = self._build_config()
        except ValueError as exc:
            self._log(f"Invalid config value: {exc}")
            return

        use_sim = self.var_sim.get()

        def task() -> None:
            stage: StageInterface = (
                SimulatedStage(cfg, trigger_callback=self._on_sim_trigger, realtime_factor=1.0)
                if use_sim
                else KDC101Stage(cfg)
            )
            stage.connect()
            self.stage = stage
            x, y = stage.get_position()
            self._log(f"Connected ({'SIM' if use_sim else 'KDC101'}) at X={x:.3f} mm, Y={y:.3f} mm")

        self._run_task("Connect", task)

    def _disconnect(self) -> None:
        def task() -> None:
            if self.stage is not None:
                self.stage.disconnect()
                self.stage = None

        self._run_task("Disconnect", task)

    def _home(self) -> None:
        assert self.stage is not None
        self._run_task("Home both axes", lambda: self.stage.home(wait=True))

    def _stop(self, immediate: bool) -> None:
        stage = self.stage
        if stage is None or not stage.is_connected:
            return
        mode = "EMERGENCY STOP" if immediate else "Soft Stop"
        self._log(f"!!! {mode} requested !!!")
        threading.Thread(
            target=lambda: stage.stop(immediate=immediate), daemon=True
        ).start()

    def _jog(self, dx_sign: int, dy_sign: int) -> None:
        assert self.stage is not None
        try:
            step = float(self.var_jog_step.get())
            if step <= 0:
                raise ValueError("Jog distance must be positive.")
        except ValueError as exc:
            self._log(f"Invalid jog step: {exc}")
            return

        dx = dx_sign * step
        dy = dy_sign * step
        self._run_task(
            f"Jog (dx={dx:+.3f}, dy={dy:+.3f} mm)",
            lambda: self.stage.move_by(dx_mm=dx, dy_mm=dy, wait=True),
        )

    def _move_to(self) -> None:
        assert self.stage is not None
        try:
            x = float(self.var_goto_x.get())
            y = float(self.var_goto_y.get())
        except ValueError as exc:
            self._log(f"Invalid target coordinate: {exc}")
            return

        self._run_task(
            f"Move To ({x:.3f}, {y:.3f} mm)",
            lambda: self.stage.move_to(x, y, wait=True),
        )

    def _test_limit_error(self) -> None:
        assert self.stage is not None
        self._run_task("Limit check (999.0, 0.0)", lambda: self.stage.move_to(999.0, 0.0, wait=True))

    def _apply_profile(self) -> None:
        assert self.stage is not None
        try:
            vel = float(self.var_vel.get())
            accel = float(self.var_accel.get())
            axis = self.var_axis.get()
        except ValueError as exc:
            self._log(f"Invalid profile parameter: {exc}")
            return

        self._run_task(
            f"Set profile ({axis}: v={vel} mm/s, a={accel} mm/s²)",
            lambda: self.stage.set_motion_profile(vel, accel, axis=axis),  # type: ignore[arg-type]
        )

    def _parse_scan_inputs(self) -> tuple[float, float, float, float, float, float | None]:
        y_mm = float(self.var_scan_y.get())
        x0 = float(self.var_scan_x0.get())
        x1 = float(self.var_scan_x1.get())
        speed = float(self.var_scan_speed.get())
        accel = float(self.var_scan_accel.get())
        step_txt = self.var_scan_trig_step.get().strip()
        trig_step = float(step_txt) if step_txt else None
        return y_mm, x0, x1, speed, accel, trig_step

    def _preview_line_scan(self) -> None:
        assert self.stage is not None
        try:
            y_mm, x0, x1, speed, accel, trig_step = self._parse_scan_inputs()
            plan = self.stage.plan_line_scan(y_mm, x0, x1, speed, accel, trig_step)
            self._log(
                f"Plan OK: Y={plan.y_mm:.3f} | Lead-in={plan.x_lead_in_mm:.3f} -> "
                f"[{plan.x_start_mm:.3f}..{plan.x_end_mm:.3f}] -> Lead-out={plan.x_lead_out_mm:.3f} mm | "
                f"dir={plan.direction:+d}, triggers={plan.num_triggers} (step={plan.trigger_step_mm:.3f} mm)"
            )
        except (StageLimitError, ValueError) as exc:
            self._log(f"Plan rejected: {exc}")

    def _run_line_scan(self) -> None:
        assert self.stage is not None
        try:
            y_mm, x0, x1, speed, accel, trig_step = self._parse_scan_inputs()
        except ValueError as exc:
            self._log(f"Invalid line scan input: {exc}")
            return

        def on_armed(plan: LineScanPlan) -> None:
            self._log(
                f"  ARMED TRIG1: {plan.x_start_mm:.3f} -> {plan.x_end_mm:.3f} mm "
                f"({plan.num_triggers} pulses, step={plan.trigger_step_mm:.3f} mm)"
            )

        self._run_task(
            f"Line scan Y={y_mm:.2f}, X={x0:.2f}->{x1:.2f} @ {speed:.2f} mm/s",
            lambda: self.stage.run_line_scan(
                y_mm=y_mm,
                x_start_mm=x0,
                x_end_mm=x1,
                speed_mm_s=speed,
                accel_mm_s2=accel,
                trigger_step_mm=trig_step,
                on_armed=on_armed,
            ),
        )

    def _disable_trigger(self) -> None:
        assert self.stage is not None
        self._run_task("Disable TRIG1", lambda: self.stage.disable_x_trigger())

    def _on_close(self) -> None:
        self._stop_polling.set()
        if self.stage is not None and self.stage.is_connected:
            try:
                self.stage.stop(immediate=True)
                self.stage.disconnect()
            except Exception:
                pass
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    StageTestUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()