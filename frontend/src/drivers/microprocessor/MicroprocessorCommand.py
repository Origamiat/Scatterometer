
import itertools
from typing import ClassVar
import struct
from dataclasses import dataclass, field
from enum import Enum
class MicroprocessorCommandType(Enum):
    # other basic commands get their own value < 10
    LASER = 1
    SENSOR = 2
    SCAN = 3
    CALIBRATE = 4
    # all connection commands from code 10 <20
    CONNECT = 10
    DISCONNECT = 11
    ABORT = 12
    KEEPALIVE = 13

_seq_counter = itertools.count()

def _next_seq_id() -> int:
    return next(_seq_counter) & 0xFF

@dataclass(frozen=True)
class MicroprocessorCommand:
    command_type: ClassVar[MicroprocessorCommandType] 
    seq_id: int = field(init=False, default_factory=_next_seq_id)

    def header_bytes(self) -> bytes:
        return struct.pack("<BB", self.command_type, self.seq_id)
    def to_bytes(self) -> bytes:
        return self.header_bytes()

@dataclass(frozen=True)
class LaserCommand(MicroprocessorCommand):
    """Turn laser on/off"""
    command_type: ClassVar[MicroprocessorCommandType] = MicroprocessorCommandType.LASER
    laser_value: bool = False

    def to_bytes(self) -> bytes:
        return self.header_bytes() + struct.pack("?", self.laser_value)

@dataclass(frozen=True)
class SensorCommand(MicroprocessorCommand):
    """Turn sensor on/off"""
    command_type: ClassVar[MicroprocessorCommandType] = MicroprocessorCommandType.SENSOR
    sensor_value: bool = False

    def to_bytes(self) -> bytes:
        return self.header_bytes() + struct.pack("?", self.sensor_value)

@dataclass(frozen=True)
class ScanCommand(MicroprocessorCommand):
    """Start scanning (shine and sample at a given rate)"""
    command_type: ClassVar[MicroprocessorCommandType] = MicroprocessorCommandType.SCAN
    sample_rate: int = 200000
    flags: int = 0

    def to_bytes(self) -> bytes:
        return self.header_bytes() + struct.pack("<IB", self.command_type, self.sample_rate, self.flags)

@dataclass(frozen=True)
class CalibrateCommand(MicroprocessorCommand):
    """Start calibration (again shine and sample 
    but it is a different procedure)"""
    command_type: ClassVar[MicroprocessorCommandType] = MicroprocessorCommandType.CALIBRATE
    sample_rate: int = 200000
    flags: int = 0

    def to_bytes(self) -> bytes:
        return self.header_bytes() + struct.pack("<IB", self.command_type, self.sample_rate, self.flags)

@dataclass(frozen=True)
class ConnectCommand(MicroprocessorCommand):
    command_type: ClassVar[MicroprocessorCommandType] = MicroprocessorCommandType.CONNECT

@dataclass(frozen=True)
class DisconnectCommand(MicroprocessorCommand):
    command_type: ClassVar[MicroprocessorCommandType] = MicroprocessorCommandType.DISCONNECT

@dataclass(frozen=True)
class AbortCommand(MicroprocessorCommand):
    command_type: ClassVar[MicroprocessorCommandType] = MicroprocessorCommandType.ABORT

@dataclass(frozen=True)
class KeepaliveCommand(MicroprocessorCommand):
    command_type: ClassVar[MicroprocessorCommandType] = MicroprocessorCommandType.KEEPALIVE

