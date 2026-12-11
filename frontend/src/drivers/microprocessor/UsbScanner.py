
import time
from serial import Serial
import struct
from concurrent.futures import Future
from drivers.microprocessor.MicroprocessorOutput import MicroprocessorDataResponse, MicroprocessorResponseType
import threading
import queue
from drivers.microprocessor.MicroprocessorCommand import KeepaliveCommand, AbortCommand, MicroprocessorCommand, LaserCommand, SensorCommand, ScanCommand
import serial
import drivers.microprocessor.serial_config as serial_config
from drivers.microprocessor.ScannerInterface import ScannerInterface, ScannerError, CommandTimeoutError, CommandNackError
import serial.tools.list_ports

def find_microprocessor(serial_number):
    """Searches for the exact serial number of the microprocessor,
    so it should be provided an exact match.
    """
    for pinfo in serial.tools.list_ports.comports():
        if pinfo.serial_number == serial_number:
            return serial.Serial(
                pinfo.device, 
                baudrate=serial_config.baud_rate,
                stopbits=serial_config.stop_bits,
                timeout=serial_config.timeout)
    return None

class UsbScanner(ScannerInterface):
    def __init__(self) -> None:
        self.microproc: Serial | None = None    # connection to microprocessor
        self._io_lock = threading.Lock()  # used whenever doing IO with microproc
        self._stop_event = threading.Event()    # used to know when to stop listening, abandon pending commands
        self._reader_thread: threading.Thread | None = None # self explanatory
        self.dropped_packets = 0

        self._last_transmission: float = 0.0 

        self.pending_commands: dict[int, Future[bool]] = {}
        self.data_queue: queue.Queue[MicroprocessorDataResponse] = queue.Queue(maxsize=4096)
        self.error_queue: queue.Queue[int] = queue.Queue()

    @property
    def is_connected(self) -> bool:
        return self.microproc is not None and self.microproc.is_open

    def connect(self) -> bool:
        if self.is_connected:
            return True
        
        self.microproc = find_microprocessor(serial_config.serial_number_microprocessor)
        if self.microproc is None:
            return False

        self.microproc.reset_input_buffer()
        self._stop_event.clear()
        self._reader_thread = threading.Thread(
            target=self._listen_microproc,
            name="TeensyUsbListener",
            daemon=True # allow program to exit even if this thread is still running in case of a crash or unexpected exit
        )
        self._reader_thread.start()
        return True


    def disconnect(self):
        self._stop_event.set()
        if self.microproc is not None:
            try:
                self.microproc.close()
            finally:
                self.microproc = None

        if self._reader_thread is not None and self._reader_thread.is_alive():
            self._reader_thread.join(timeout=1.0)
            self._reader_thread = None

        self._fail_all_pending(ScannerError("Microprocessor disconnected"))

    def _write_to_microproc(self, data: bytes):
        if self.microproc is None or not self.microproc.is_open:
            raise ScannerError("Microprocessor not connected")
        self.microproc.write(data)
        self._last_transmission = time.monotonic()

    def send_command(
        self,
        cmd: MicroprocessorCommand,
        needs_ack: bool = True,
        timeout: float = 0.5,
    ) -> None:
        """Write a command over USB and optionally block until its seq_id is ACKed."""
        if not self.is_connected or self.microproc is None:
            raise ScannerError("Microprocessor not connected")

        if not needs_ack:
            with self._io_lock:
                self._write_to_microproc(cmd.to_bytes())
            return

        fut: Future[bool] = Future()
        with self._io_lock:
            self.pending_commands[cmd.seq_id] = fut
            try:
                self._write_to_microproc(cmd.to_bytes())
            except serial.SerialException as exc:
                self.pending_commands.pop(cmd.seq_id, None)
                raise ScannerError(f"USB write failed: {exc}") from exc

        try:
            acked = fut.result(timeout=timeout)
        except TimeoutError as exc:
            raise CommandTimeoutError(
                f"{cmd.command_type.name} (seq={cmd.seq_id}) timed out after {timeout}s"
            ) from exc
        finally:
            with self._io_lock:
                self.pending_commands.pop(cmd.seq_id, None)

        if not acked:
            raise CommandNackError(
                f"{cmd.command_type.name} (seq={cmd.seq_id}) was NACKed"
            )    

    def keep_connection(self):
        self.send_command(KeepaliveCommand(), needs_ack=False)
    
    def abort(self):
        self.send_command(AbortCommand(), timeout=1.0)

    def set_laser(self, enabled: bool) -> None:
        self.send_command(LaserCommand(enabled))

    def set_sensor(self, enabled: bool) -> None:
        self.send_command(SensorCommand(enabled))

    def run_scan(self, scan_rate: int, flags: int):
        self.send_command(ScanCommand(scan_rate, flags))

    def clear_queues(self) -> None:
        for q in (self.data_queue, self.error_queue):
            while True:
                try:
                    q.get_nowait()
                except queue.Empty:
                    break


    def _read_exact(self, num_bytes: int, allow_skip_read: bool = False) -> bytes | None: 
        """Read an exact number of bytes, handling serial read timeouts cleanly."""
        buf = bytearray()
        last_read = time.monotonic()
        while len(buf) < num_bytes and not self._stop_event.is_set():
            if self.microproc is None or not self.microproc.is_open:
                return None

            chunk = self.microproc.read(num_bytes - len(buf))
            if not chunk:
                # Timeout with 0 bytes read between packets -> let outer loop re-check stop_event
                # extra long timeout when reading response bodies, we don't want to get stuck
                if ((len(buf) == 0 and allow_skip_read) or (time.monotonic() - last_read >= 5.0)):
                    return None
                # Partial packet already started or have to read the full number of bytes -> keep reading remaining bytes
                continue
            last_read = time.monotonic()
            buf.extend(chunk)

        return bytes(buf) if len(buf) == num_bytes else None

    def _maybe_send_keep_alive(self):
        #check before the lock and return to prevent unnecessary locking
        if(time.monotonic() - self._last_transmission < serial_config.keep_alive_time):
            return
        with self._io_lock:
            if(not self.pending_commands and time.monotonic() - self._last_transmission >= serial_config.keep_alive_time):
                self._write_to_microproc(KeepaliveCommand().to_bytes())

    def _listen_microproc(self) -> None:
        try:
            while not self._stop_event.is_set() and self.is_connected:
                self._maybe_send_keep_alive()
                # if theres nothing read, there're no commands and we repeat
                header = self._read_exact(1, allow_skip_read=True) 
                if header is None:
                    continue

                msg_type = header[0]
                match msg_type:
                    case MicroprocessorResponseType.ACK:
                        # Payload: ack/nack (1B), cmd_type (1B), seq_id (1B)
                        payload = self._read_exact(3)
                        if payload is None:
                            break
                        ack_byte, _cmd_type, seq_id = struct.unpack("<BBB", payload)
                        with self._io_lock:
                            fut = self.pending_commands.pop(seq_id, None)
                        if fut is not None and not fut.done():
                            fut.set_result(bool(ack_byte))

                    case MicroprocessorResponseType.ERROR:
                        # Payload: error_code (1B)
                        payload = self._read_exact(1)
                        if payload is None:
                            break
                        (error_code,) = struct.unpack("<B", payload)
                        self.error_queue.put(error_code)

                    case MicroprocessorResponseType.DATA:
                        # Payload: flags (1B), id (4B), start_time (4B), sample_rate (4B), 1024x uint16 (2048B)
                        payload = self._read_exact(2061)
                        if payload is None:
                            break
                        pkt = MicroprocessorDataResponse.from_bytes(payload)
                        try:
                            self.data_queue.put_nowait(pkt)
                        except queue.Full:
                            self.dropped_packets += 1
                    case _:
                        # Unknown byte (or unassigned 1-byte placeholder frame)
                        continue

        except serial.SerialException as exc:
            if not self._stop_event.is_set():
                self._fail_all_pending(ScannerError(f"USB listener error: {exc}"))
        finally:
            if not self._stop_event.is_set():
                self._fail_all_pending(ScannerError("USB listener exited unexpectedly"))

    def _fail_all_pending(self, error: Exception) -> None:
        with self._io_lock:
            futures = list(self.pending_commands.values())
            self.pending_commands.clear()
        for fut in futures:
            if not fut.done():
                fut.set_exception(error)