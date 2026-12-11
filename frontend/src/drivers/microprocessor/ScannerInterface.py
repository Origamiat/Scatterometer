from abc import ABC, abstractmethod
import queue
from drivers.microprocessor.MicroprocessorOutput import MicroprocessorDataResponse

class ScannerError(Exception):
    """Default scanner exception"""

class CommandNackError(ScannerError):
    """Microprocessor NACK'd given command"""

class CommandTimeoutError(ScannerError):
    """Microprocessor command timed out"""

class ScannerInterface(ABC):
    """Defines the methods the wafer scanner should have"""

    data_queue: queue.Queue[MicroprocessorDataResponse]
    error_queue: queue.Queue[int]

    @property
    @abstractmethod
    def is_connected(self) -> bool:
        """Whether the scanner connection is active"""

    @abstractmethod
    def clear_queues(self) -> None:
        """Clear any buffered data or error messages"""

    @abstractmethod
    def connect(self):
        """Connect to microprocessor"""

    @abstractmethod
    def disconnect(self):
        """Disconnect from microprocessor. Even if unsuccessful, 
        the microprocessor should automatically shut down"""

    @abstractmethod
    def keep_connection(self):
        """Send keep-alive signal to microprocessor"""

    @abstractmethod
    def abort(self):
        """Immediately exit (assuming from a scan)"""

    @abstractmethod
    def set_laser(self, enabled: bool) -> None:
        """Set laser to on/off"""

    @abstractmethod
    def set_sensor(self, enabled: bool) -> None:
        """Set sensor to on/off"""

    @abstractmethod
    def run_scan(self, scan_rate: int, flags: int):
        """Run scan"""
    
