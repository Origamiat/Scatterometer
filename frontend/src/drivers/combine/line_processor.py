from dataclasses import dataclass
from enum import IntFlag
import numpy as np

from drivers.microprocessor.MicroprocessorOutput import MicroprocessorDataResponse
from drivers.stage.stage_interface import LineScanPlan


class PacketFlags(IntFlag):
    NONE = 0
    LINE_START = 1 << 0
    LINE_END = 1 << 1
    OVERFLOW = 1 << 2


@dataclass(frozen=True)
class ProcessedLine:
    plan: LineScanPlan
    x_mm: np.ndarray            
    y_mm: float
    intensities: np.ndarray     
    dropped_packet_count: int
    had_overflow: bool
    packet_count: int


class LineProcessor:
    """
    Turns raw Teensy packets + Stage LineScanPlan into aligned scan lines.
    """

    def process_line(
        self,
        plan: LineScanPlan,
        packets: list[MicroprocessorDataResponse],
    ) -> ProcessedLine:
        if not packets:
            return ProcessedLine(
                plan=plan,
                x_mm=np.empty(0, dtype=np.float64),
                y_mm=plan.y_mm,
                intensities=np.empty(0, dtype=np.uint16),
                dropped_packet_count=0,
                had_overflow=False,
                packet_count=0,
            )

        dropped = 0
        had_overflow = False
        prev_id: int | None = None

        for pkt in packets:
            if prev_id is not None and pkt.sample_packet_id != prev_id + 1:
                dropped += max(1, pkt.sample_packet_id - prev_id - 1)
            prev_id = pkt.sample_packet_id
            if PacketFlags(pkt.flags) & PacketFlags.OVERFLOW:
                had_overflow = True

        intensities = np.concatenate([pkt.intensities for pkt in packets])

        x_mm = np.linspace(plan.x_start_mm, plan.x_end_mm, num=len(intensities))

        return ProcessedLine(
            plan=plan,
            x_mm=x_mm,
            y_mm=plan.y_mm,
            intensities=intensities,
            dropped_packet_count=dropped,
            had_overflow=had_overflow,
            packet_count=len(packets),
        )