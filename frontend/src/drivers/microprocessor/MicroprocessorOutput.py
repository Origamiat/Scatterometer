
from typing import ClassVar
from drivers.microprocessor.MicroprocessorCommand import MicroprocessorCommandType
from dataclasses import dataclass
import struct
from enum import IntEnum
from abc import ABC

class MicroprocessorResponseType(IntEnum):
    DATA = 1
    ERROR = 2
    ACK = 3

@dataclass(frozen=True)
class MicroprocessorResponse(ABC):
    response_type: ClassVar[MicroprocessorResponseType] 

    @classmethod
    def from_bytes(self, msgBytes: bytes):
        self.responseType = struct.unpack("<B", msgBytes)

@dataclass(frozen=True)
class MicroprocessorDataResponse(MicroprocessorResponse):
    response_type: ClassVar[MicroprocessorResponseType] = MicroprocessorResponseType.DATA
    flags: int # 1 byte
    sample_packet_id: int 
    start_time: int
    sample_rate: int
    intensities: tuple[int, ...]

    @classmethod
    def from_bytes(cls, output_bytes) -> MicroprocessorDataResponse:
        """Assumes response type bytes has already been extracted. It also assumes exactly 2048 measurements. 
        If needed in the future we can trim or pad if we want to process arbitrary amounts of measurements 
        (like a scan stopping without a full buffer)"""

        flags, sample_packet_id, start_time, sample_rate, intensities = struct.unpack("<BIII2048H", output_bytes)

        return cls(
            flags = flags,
            sample_packet_id = sample_packet_id,
            start_time = start_time,            
            sample_rate = sample_rate,
            intensities = intensities
        )

@dataclass(frozen=True)
class MicroprocessorAckResponse(MicroprocessorResponse):
    response_type: ClassVar[MicroprocessorResponseType] = MicroprocessorResponseType.ACK
    positive_ack: bool
    ack_command: MicroprocessorCommandType
    seq_id: int

    @classmethod
    def from_bytes(cls, output_bytes):
        positive_ack, ack_command, seq_id = struct.unpack("?<BB", output_bytes)

        return cls(
            positive_ack = positive_ack,
            ack_command = ack_command,
            seq_id=seq_id
        )

@dataclass(frozen=True)
class MicroprocessorErrorResponse(MicroprocessorResponse):
    response_type: ClassVar[MicroprocessorResponseType] = MicroprocessorResponseType.ERROR
    error_code: int

    @classmethod
    def from_bytes(cls, output_bytes):
        error_code = struct.unpack("<B", output_bytes)

        return cls(
            error_code = error_code
        )
