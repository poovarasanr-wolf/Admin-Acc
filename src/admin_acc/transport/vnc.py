"""Self-contained RFB 3.8 client used for live monitoring and remote control.

Connects to standard VNC servers (RFB 3.3/3.7/3.8) using either Security
Type 1 (None) or Security Type 2 (VNC DES authentication). A blank password
is fully supported: when the server offers type 1 it is selected without any
validation error, and type 2 is still attempted with an empty key if it is
the only option. Framebuffer updates are decoded into RGB bytes so thumbnails
can be rendered immediately.
"""

from __future__ import annotations

import socket
import struct
import threading
from dataclasses import dataclass
from typing import Optional

from PIL import Image

from ..core.models import Frame
from .rfb_des import vnc_response

_ENCODING_HEXTILE = 5
_ENCODING_RAW = 0


class VNCError(Exception):
    pass


def _scale(value: int, maximum: int) -> int:
    if maximum <= 0:
        return 0
    return min(255, (value * 255) // maximum)


@dataclass
class _Rect:
    x: int
    y: int
    width: int
    height: int
    encoding: int


class VNCClient:
    """A single RFB connection. One instance per monitored computer."""

    def __init__(
        self,
        host: str,
        port: int = 5900,
        password: str = "",
        timeout: float = 3.0,
        shared: bool = True,
        logger=None,
        read_timeout: float = 15.0,
    ) -> None:
        self.host = host
        self.port = port
        self.password = password
        self.timeout = timeout
        self.read_timeout = max(timeout, read_timeout)
        self.shared = shared
        self.logger = logger
        self.socket: Optional[socket.socket] = None
        self.width = 0
        self.height = 0
        self.framebuffer = b""
        self.name = ""
        self._lock = threading.Lock()
        self._closed = False
        self._bg = b"\x00\x00\x00"
        self._fg = b"\xff\xff\xff"
        self._bpp = 32
        self._depth = 24
        self._big_endian = False
        self._true_colour = True
        self._red_max = 255
        self._green_max = 255
        self._blue_max = 255
        self._red_shift = 16
        self._green_shift = 8
        self._blue_shift = 0

    def connect(self) -> None:
        self._debug("connecting")
        self.socket = socket.create_connection((self.host, self.port), self.timeout)
        self.socket.settimeout(self.timeout)
        version = self._recv(12)
        if not version.startswith(b"RFB "):
            raise VNCError(f"{self.host}: invalid RFB handshake header")
        text = version.decode("ascii", "replace").strip()
        self._debug(f"server version {text}")
        try:
            numbers = text.split()[1].split(".")
            major, minor = int(numbers[0]), int(numbers[1])
        except (IndexError, ValueError):
            major, minor = 3, 3
        if major != 3:
            raise VNCError(f"{self.host}: unsupported RFB version {text}")
        client_version = b"RFB 003.008\n" if minor >= 8 else b"RFB 003.007\n" if minor >= 7 else b"RFB 003.003\n"
        self._send(client_version)
        legacy = minor < 7

        if legacy:
            security = struct.unpack("!I", self._recv(4))[0]
            types = [security]
            self._debug(f"legacy security type {security}")
        else:
            count = self._recv(1)[0]
            if count == 0:
                length = struct.unpack("!I", self._recv(4))[0]
                reason = self._recv(length).decode("utf-8", "replace")
                raise VNCError(f"{self.host}: server refused connection: {reason}")
            types = list(self._recv(count))
            self._debug(f"security types {types}")

        # Support the standard None and VNC-auth types. A blank password is
        # valid for type 2 as well - it is sent as an all-zero DES key.
        supported = [item for item in types if item in (1, 2)]
        if not supported:
            raise VNCError(f"{self.host}: unsupported security type(s) {types}")
        selected = 1 if (1 in supported and not self.password) else 2 if 2 in supported else 1
        if not legacy:
            # RFB 3.7/3.8: client selects a type from the server's list.
            self._send(bytes([selected]))
        else:
            # RFB 3.3: server already dictated the single security type.
            self._debug(f"legacy server selected security type {selected}")
        self._debug(f"selected security type {selected}")
        if selected == 2:
            challenge = self._recv(16)
            self._send(vnc_response(challenge, self.password or ""))
        # SecurityResult is sent by 3.3+ after VNC auth, and by 3.8 after None.
        if (not legacy) or selected == 2:
            status = struct.unpack("!I", self._recv(4))[0]
            if status != 0:
                reason = ""
                try:
                    length = struct.unpack("!I", self._recv(4))[0]
                    reason = self._recv(length).decode("utf-8", "replace")
                except Exception:
                    reason = ""
                detail = f": {reason}" if reason else ""
                raise VNCError(f"{self.host}: authentication rejected{detail}")

        self._send(bytes([1 if self.shared else 0]))
        header = self._recv(24)
        self.width, self.height = struct.unpack("!HH", header[:4])
        self._parse_pixel_format(header[4:20])
        name_length = struct.unpack("!I", header[20:24])[0]
        self.name = self._recv(name_length).decode("utf-8", "replace")
        self.framebuffer = bytearray(self.width * self.height * 3)
        self._debug(
            f"desktop {self.width}x{self.height} name={self.name!r} "
            f"bpp={self._bpp} depth={self._depth} be={self._big_endian}"
        )

        # SetPixelFormat and SetEncodings are optional; many servers
        # reject them, so we rely on the pixel format announced in the
        # Desktop and let the server choose its default encodings.
        self.request_framebuffer(incremental=False)
        if self.socket:
            self.socket.settimeout(self.read_timeout)
        self._debug("framebuffer update requested")

    def request_framebuffer(self, incremental: bool = True) -> None:
        if not self.socket:
            return
        # FramebufferUpdateRequest (RFC 6143 7.5.3):
        # type=3, incremental flag, x, y, width, height (U16 each).
        payload = struct.pack("!BBHHHH", 3, 1 if incremental else 0, 0, 0, self.width, self.height)
        self._send(payload)

    def read_update(self, poll: float = 0.5) -> Optional[Frame]:
        """Read server messages until a framebuffer update is applied.

        Returns None if no message arrives within `poll` seconds so
        callers can poll instead of blocking until the socket times out.
        """
        with self._lock:
            while True:
                if self.socket:
                    # Poll for the next server message; once one arrives,
                    # payload reads use the full read timeout.
                    self.socket.settimeout(poll)
                message = self._recv_message_byte(poll)
                if message is None:
                    return None
                # A message arrived; subsequent payload reads use the
                # full read timeout.
                if self.socket:
                    self.socket.settimeout(self.read_timeout)
                if message == 0:  # FramebufferUpdate
                    self._recv(1)  # padding
                    count = struct.unpack("!H", self._recv(2))[0]
                    for _ in range(count):
                        x, y, w, h, encoding = struct.unpack("!HHHHI", self._recv(12))
                        if w <= 0 or h <= 0:
                            raise VNCError(f"{self.host}: invalid framebuffer rect {x},{y},{w},{h}")
                        self._apply_rect(_Rect(x, y, w, h, encoding))
                    return Frame(self.width, self.height, bytes(self.framebuffer))
                if message == 1:  # SetColourMapEntries
                    self._recv(5)
                    count = struct.unpack("!H", self._recv(2))[0]
                    self._recv(count * 6)
                    continue
                if message == 2:  # Bell
                    continue
                if message == 3:  # ServerCutText
                    self._recv(3)
                    length = struct.unpack("!I", self._recv(4))[0]
                    if length:
                        self._recv(length)
                    continue
                raise VNCError(f"{self.host}: unexpected RFB message {message}")

    def _apply_rect(self, rect: _Rect) -> None:
        if rect.encoding == _ENCODING_RAW:
            bpp = self._bytes_per_pixel
            data = self._recv(rect.width * rect.height * bpp)
            self._paste(rect, self._decode_raw(data, rect.width, rect.height))
        elif rect.encoding == _ENCODING_HEXTILE:
            self._apply_hextile(rect)
        else:
            # Unknown encoding: skip only if the server declared a size; safest
            # is to close the connection rather than desynchronize the stream.
            raise VNCError(f"{self.host}: unsupported RFB encoding {rect.encoding}")

    def _parse_pixel_format(self, data: bytes) -> None:
        (
            self._bpp,
            self._depth,
            big_endian,
            true_colour,
            self._red_max,
            self._green_max,
            self._blue_max,
            self._red_shift,
            self._green_shift,
            self._blue_shift,
        ) = struct.unpack("!BBBBHHHBBB3x", data)
        self._big_endian = bool(big_endian)
        self._true_colour = bool(true_colour)

    @property
    def _bytes_per_pixel(self) -> int:
        return max(1, self._bpp // 8)

    def _pixel_to_rgb(self, pixel: bytes) -> bytes:
        if len(pixel) < self._bytes_per_pixel:
            return b"\x00\x00\x00"
        order = "big" if self._big_endian else "little"
        value = int.from_bytes(pixel[: self._bytes_per_pixel], order)
        if not self._true_colour:
            # colour-map mode not supported; return grayscale-ish fallback
            return bytes([value & 0xFF, value & 0xFF, value & 0xFF])
        red = (value >> self._red_shift) & self._red_max
        green = (value >> self._green_shift) & self._green_max
        blue = (value >> self._blue_shift) & self._blue_max
        return bytes((_scale(red, self._red_max), _scale(green, self._green_max), _scale(blue, self._blue_max)))

    def _decode_raw(self, data: bytes, width: int, height: int) -> bytes:
        """Convert a Raw-encoding rectangle into 3-byte RGB pixels.

        Uses Pillow's C decoder for the standard 32bpp true-colour formats
        (a pure-Python per-pixel loop is far too slow for 1920x1080 x 70).
        """
        bpp = self._bytes_per_pixel
        if bpp == 4 and self._true_colour and (
            self._red_max, self._green_max, self._blue_max
        ) == (255, 255, 255):
            mode: Optional[str] = None
            if not self._big_endian:
                if (self._red_shift, self._green_shift, self._blue_shift) == (16, 8, 0):
                    mode = "BGRX"   # little endian, B G R X bytes
                elif (self._red_shift, self._green_shift, self._blue_shift) == (0, 8, 16):
                    mode = "RGBX"   # little endian, R G B X bytes
            else:
                if (self._red_shift, self._green_shift, self._blue_shift) == (16, 8, 0):
                    mode = "XRGB"   # big endian, X R G B bytes
                elif (self._red_shift, self._green_shift, self._blue_shift) == (0, 8, 16):
                    mode = "XBGR"   # big endian, X B G R bytes
            if mode is not None:
                return Image.frombytes("RGB", (width, height), data, "raw", mode, 0, 1).tobytes()
        # Fallback for 8/16bpp or unusual channel layouts.
        return b"".join(
            self._pixel_to_rgb(data[i:i + bpp]) for i in range(0, len(data), bpp)
        )

    def _paste(self, rect: _Rect, pixels: bytes) -> None:
        row_bytes = rect.width * 3
        for row in range(rect.height):
            y = rect.y + row
            if y >= self.height:
                break
            start = (y * self.width + rect.x) * 3
            self.framebuffer[start:start + row_bytes] = pixels[row * row_bytes:(row + 1) * row_bytes]

    def _apply_hextile(self, rect: _Rect) -> None:
        self._bg = b"\x00\x00\x00"
        self._fg = b"\xff\xff\xff"
        for ty in range(0, rect.height, 16):
            for tx in range(0, rect.width, 16):
                tile_w = min(16, rect.width - tx)
                tile_h = min(16, rect.height - ty)
                flags = self._recv(1)[0]
                if flags & 1:  # raw tile
                    bpp = self._bytes_per_pixel
                    data = self._recv(tile_w * tile_h * bpp)
                    tile = b"".join(self._pixel_to_rgb(data[i:i + bpp]) for i in range(0, len(data), bpp))
                else:
                    bpp = self._bytes_per_pixel
                    if flags & 2:
                        self._bg = self._pixel_to_rgb(self._recv(bpp))
                    if flags & 4:
                        self._fg = self._pixel_to_rgb(self._recv(bpp))
                    tile = bytearray(self._bg * (tile_w * tile_h))
                    if flags & 8:  # any subrects
                        count = self._recv(1)[0]
                        for _ in range(count):
                            if flags & 16:  # subrects coloured
                                color = self._pixel_to_rgb(self._recv(bpp))
                            else:
                                color = self._fg
                            position = self._recv(2)
                            sx = (position[0] >> 4) & 0x0F
                            sy = position[0] & 0x0F
                            sw = ((position[1] >> 4) & 0x0F) + 1
                            sh = (position[1] & 0x0F) + 1
                            for dy in range(min(sh, tile_h - sy)):
                                for dx in range(min(sw, tile_w - sx)):
                                    offset = ((sy + dy) * tile_w + sx + dx) * 3
                                    tile[offset:offset + 3] = color
                self._paste(
                    _Rect(rect.x + tx, rect.y + ty, tile_w, tile_h),
                    tile if len(tile) == tile_w * tile_h * 3 else b"\x00" * (tile_w * tile_h * 3),
                )

    def pointer_event(self, x: int, y: int, button_mask: int = 0) -> None:
        self._send(struct.pack("!BBHH", 5, button_mask & 0xFF, x, y))

    def key_event(self, keysym: int, pressed: bool) -> None:
        self._send(struct.pack("!BBI", 4, 1 if pressed else 0, keysym))

    def close(self) -> None:
        self._closed = True
        if self.socket:
            try:
                self.socket.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self.socket.close()
            self.socket = None

    @property
    def closed(self) -> bool:
        return self._closed

    def _debug(self, message: str) -> None:
        if self.logger:
            try:
                self.logger(f"{self.host}: {message}")
            except Exception:
                pass

    def _send(self, data: bytes) -> None:
        if not self.socket:
            raise VNCError(f"{self.host}: not connected")
        self.socket.sendall(data)

    def _recv_message_byte(self, poll: float) -> Optional[int]:
        """Read one message-type byte, giving up after `poll` seconds."""
        if not self.socket:
            raise VNCError(f"{self.host}: not connected")
        try:
            return self._recv(1)[0]
        except socket.timeout:
            return None

    def _recv(self, count: int) -> bytes:
        if not self.socket:
            raise VNCError(f"{self.host}: not connected")
        chunks: list[bytes] = []
        remaining = count
        while remaining:
            chunk = self.socket.recv(remaining)
            if not chunk:
                raise VNCError(f"{self.host}: connection closed")
            chunks.append(chunk)
            remaining -= len(chunk)
        return b"".join(chunks)

    def __enter__(self) -> "VNCClient":
        self.connect()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
