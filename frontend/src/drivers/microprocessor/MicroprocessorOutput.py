
from typing import ClassVar
from drivers.microprocessor.MicroprocessorCommand import MicroprocessorCommandType
from dataclasses import dataclass
import struct
from enum import IntEnum
from abc import ABC
# from __future__ import annotations
from abc import ABC, abstractmethod
import numpy as np

class MicroprocessorResponseType(IntEnum):
    DATA = 1
    ERROR = 2
    ACK = 3

@dataclass(frozen=True)
class MicroprocessorResponse(ABC):
    response_type: ClassVar[MicroprocessorResponseType] 

    @classmethod
    @abstractmethod
    def from_bytes(cls, output_bytes: bytes) -> MicroprocessorResponse:
        ...

@dataclass(frozen=True)
class MicroprocessorDataResponse(MicroprocessorResponse):
    response_type: ClassVar[MicroprocessorResponseType] = MicroprocessorResponseType.DATA
    flags: int # 1 byte
    sample_packet_id: int 
    start_time: int
    sample_rate: int
    intensities: np.ndarray

    @classmethod
    def from_bytes(cls, output_bytes) -> MicroprocessorDataResponse:
        """Assumes response type bytes has already been extracted. It also assumes exactly 1024 measurements (2048 bytes). 
        If needed in the future we can trim or pad if we want to process arbitrary amounts of measurements 
        (like a scan stopping without a full buffer)"""

        # First unpack the flags. Unpucking all at once will be slow, so flags first
        flags, sample_packet_id, start_time, sample_rate = struct.unpack_from(
                    "<BIII", output_bytes, 0
                )
        #Since unpacking will be slow using default python, numpy is used instead 
        intensities = np.frombuffer(
            output_bytes, dtype="<u2", count=1024, offset=13
        ).copy()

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
        positive_ack, ack_command, seq_id = struct.unpack("<?BB", output_bytes)

        return cls(
            positive_ack = positive_ack,
            ack_command = MicroprocessorCommandType(ack_command),
            seq_id=seq_id
        )

@dataclass(frozen=True)
class MicroprocessorErrorResponse(MicroprocessorResponse):
    response_type: ClassVar[MicroprocessorResponseType] = MicroprocessorResponseType.ERROR
    error_code: int

    @classmethod
    def from_bytes(cls, output_bytes):
        (error_code,) = struct.unpack("<B", output_bytes)
        return cls(error_code=error_code)
