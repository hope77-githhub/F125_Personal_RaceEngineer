import socket
import asyncio
import collections
import logging
import sys
import threading

logger = logging.getLogger(__name__)


class F1UDPListener:
    """Receives the game's UDP stream on its own thread. Each datagram goes to on_raw at once (the TV overlay
    forward: it must not wait for the app's packet processing, or the overlay gets the 60 Hz stream in bursts),
    then into a queue that listen() hands to the app's callback on the asyncio loop."""

    def __init__(self, host='0.0.0.0', port=20777, update_rate=60, on_raw=None):
        self.host = host
        self.port = port
        self.update_rate = update_rate
        self.on_raw = on_raw
        self.sock = None
        self.is_listening = False
        self._queue = collections.deque(maxlen=4096)
        self._thread = None

    def start(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # One program per port. With SO_REUSEADDR two telemetry tools could both open 20777 without an error, and
        # only one of them would get the game's packets. Without it the second one fails, and the app can say so.
        if sys.platform == "win32":
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            # 4 MB receive buffer to prevent packet drops during 60Hz multi-packet bursts
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 * 1024 * 1024)
        except Exception as e:
            logger.warning(f"Could not set SO_RCVBUF to 4MB: {e}")
        try:
            self.sock.bind((self.host, self.port))
        except OSError:
            self.sock.close()
            self.sock = None
            raise
        self.sock.settimeout(0.5)
        self.is_listening = True
        self._thread = threading.Thread(target=self._receive, name="f1-udp-rx", daemon=True)
        self._thread.start()
        logger.info(f"F1 UDP Listener started on {self.host}:{self.port} at {self.update_rate}Hz")

    def stop(self):
        self.is_listening = False
        if self.sock:
            try:
                self.sock.close()
            except Exception:
                pass
            self.sock = None
            logger.info("F1 UDP Listener stopped.")

    def _receive(self):
        sock = self.sock
        while self.is_listening and sock is not None:
            try:
                data, _ = sock.recvfrom(4096)
            except socket.timeout:
                continue
            except OSError:
                break                      # socket closed by stop()
            if not data:
                continue
            if self.on_raw:
                try:
                    self.on_raw(data)
                except Exception as e:
                    logger.debug(f"UDP forward failed: {e}")
            self._queue.append(data)

    async def listen(self, callback):
        while self.is_listening:
            drained = 0
            try:
                while self._queue and drained < 256:
                    callback(self._queue.popleft())
                    drained += 1
            except asyncio.CancelledError:
                break
            except Exception as e:
                if self.is_listening:
                    logger.error(f"Error handling UDP packet: {e}")
            await asyncio.sleep(0.004 if drained == 0 else 0)
