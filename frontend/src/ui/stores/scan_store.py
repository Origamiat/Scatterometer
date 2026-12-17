from dataclasses import dataclass, field
from datetime import datetime
from PySide6.QtCore import QObject, Signal

from drivers.combine.line_processor import ProcessedLine
from drivers.combine.scatterometer_controller import LineScanConfig, WaferScanConfig


@dataclass(frozen=True)
class ScanRecord:
    scan_id: str
    created_at: datetime
    config: WaferScanConfig | LineScanConfig
    lines: list[ProcessedLine] = field(default_factory=list)


class ScanStore(QObject):
    """Stores completed scans and the currently active scan. Emits signals when scans are added or updated."""
    active_scan_updated = Signal(object)  # emits active ScanRecord
    scan_added = Signal(object)           # emits finished ScanRecord
    selection_changed = Signal(object)    # emits ScanRecord | None

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._active_scan: ScanRecord | None = None
        self._scans: list[ScanRecord] = []
        self._selected_id: str | None = None

    @property
    def active_scan(self) -> ScanRecord | None:
        return self._active_scan

    @property
    def scans(self) -> list[ScanRecord]:
        return list(self._scans)

    @property
    def selected_scan(self) -> ScanRecord | None:
        for scan in self._scans:
            if scan.scan_id == self._selected_id:
                return scan
        return None

    def start_active_scan(self, cfg: WaferScanConfig | LineScanConfig) -> None:
        self._active_scan = ScanRecord(
            scan_id=datetime.now().strftime("scan_%Y%m%d_%H%M%S"),
            created_at=datetime.now(),
            config=cfg,
        )
        self.active_scan_updated.emit(self._active_scan)

    def append_line(self, line: ProcessedLine) -> None:
        if self._active_scan is None:
            return
        self._active_scan.lines.append(line)
        self.active_scan_updated.emit(self._active_scan)

    def finish_active_scan(self, record: ScanRecord) -> None:
        self._active_scan = None
        self.add_scan(record, select=True)

    def add_scan(self, record: ScanRecord, select: bool = True) -> None:
        self._scans.append(record)
        self.scan_added.emit(record)
        if select:
            self.select_scan(record.scan_id)

    def select_scan(self, scan_id: str | None) -> None:
        if scan_id == self._selected_id:
            return
        self._selected_id = scan_id
        self.selection_changed.emit(self.selected_scan)