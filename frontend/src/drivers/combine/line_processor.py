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
class DetectedParticle:
    x_mm: float
    y_mm: float
    # add intensity and such later


@dataclass(frozen=True)
class ProcessedLine:
    plan: LineScanPlan
    x_mm: np.ndarray            
    y_mm: float
    intensities: np.ndarray     
    dropped_packet_count: int
    had_overflow: bool
    packet_count: int
    particles: list[DetectedParticle]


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
        particles = self.detect_particles(intensities, x_mm, plan.y_mm, threshold=300, min_width=5)

        return ProcessedLine(
            plan=plan,
            x_mm=x_mm,
            y_mm=plan.y_mm,
            intensities=intensities,
            dropped_packet_count=dropped,
            had_overflow=had_overflow,
            packet_count=len(packets),
            particles=particles,
        )
        

    def detect_particles(
        self,
        intensities: np.ndarray,
        x_mm1: np.ndarray,
        y_mm: float,
        threshold: float,
        min_width: int = 1,
    ) -> list[DetectedParticle]:
        intensities = np.asarray(intensities, dtype=np.float64)
        x_mm = np.asarray(x_mm1, dtype=np.float64)
        if intensities.shape != x_mm.shape or intensities.ndim != 1 or intensities.size == 0:
            return []
        if min_width < 1:
            raise ValueError("min_width must be >= 1")

        mask = np.isfinite(intensities) & (intensities > threshold)
        if not np.any(mask):
            return []

        padded = np.concatenate(([False], mask, [False])).astype(np.int8)
        edges = np.diff(padded)
        starts = np.flatnonzero(edges == 1)
        ends = np.flatnonzero(edges == -1)

        particles: list[DetectedParticle] = []
        y_pos = float(y_mm)

        for start, end in zip(starts, ends):
            if (end - start) < min_width:
                continue

            seg_x = x_mm[start:end]
            seg_i = intensities[start:end]
            weights = np.maximum(seg_i - threshold, 0.0)
            total_w = float(weights.sum())

            if total_w > 0.0 and np.isfinite(total_w):
                x_pos = float(np.dot(seg_x, weights) / total_w)
            else:
                x_pos = float(seg_x[int(np.argmax(seg_i))])

            particles.append(DetectedParticle(x_pos, y_pos))
        return particles