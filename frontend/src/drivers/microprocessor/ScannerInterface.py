from abc import ABC, abstractmethod

class ScannerError(Exception):
    """Default scanner exception"""

class CommandNackError(Exception):
    """Microprocessor NACK'd given command"""

class CommandTimeoutError(Exception):
    """Microprocessor command timed out"""

class ScannerInterface(ABC):
    """Defines the methods the wafer scanner should have"""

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
    def set_laser(self, bool):
        """Set laser to on/off"""
    
    @abstractmethod
    def set_sensor(self, bool):
        """Set sensor to on/off"""

    @abstractmethod
    def run_scan(self, scan_rate: int, flags: int):
        """Run scan"""
    
