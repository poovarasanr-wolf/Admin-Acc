"""RFB handshake tests, including no-authentication servers."""

from __future__ import annotations

import socket
import struct
import threading
import unittest

from admin_acc.transport.vnc import VNCClient

_PIXEL_FORMAT = struct.pack("!BBBBHHHBBB3x", 32, 24, 1, 1, 255, 255, 255, 16, 8, 0)


def _serve_no_auth(listener: socket.socket) -> None:
    connection, _ = listener.accept()
    with connection:
        connection.settimeout(5)
        connection.sendall(b"RFB 003.008\n")
        connection.recv(12)
        connection.sendall(b"\x01\x01")  # one security type: None
        connection.recv(1)  # selected type
        connection.sendall(b"\x00\x00\x00\x00")  # security result: OK
        connection.recv(1)  # client init
        connection.sendall(struct.pack("!HH", 4, 4) + _PIXEL_FORMAT + struct.pack("!I", 0))
        # Client may send SetPixelFormat (20) and/or SetEncodings then FBU request.
        data = b""
        while len(data) < 64:
            chunk = connection.recv(1024)
            if not chunk:
                break
            data += chunk
            # once we see an FBU request (type 3) we have enough
            if b"\x03" in data:
                break
        pixels = b"".join(struct.pack("!I", 0x00FF0000 | index) for index in range(16))
        connection.sendall(b"\x00\x00" + struct.pack("!H", 1))
        connection.sendall(struct.pack("!HHHHI", 0, 0, 4, 4, 0) + pixels)


class VNCTests(unittest.TestCase):
    def test_blank_password_uses_security_type_none(self) -> None:
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        port = listener.getsockname()[1]
        thread = threading.Thread(target=_serve_no_auth, args=(listener,), daemon=True)
        thread.start()
        try:
            client = VNCClient("127.0.0.1", port=port, password="", timeout=5)
            client.connect()
            frame = client.read_update()
            self.assertEqual((frame.width, frame.height), (4, 4))
            self.assertEqual(len(frame.data), 4 * 4 * 3)
            client.close()
        finally:
            listener.close()
            thread.join(timeout=5)


    def test_legacy_rfb_33_no_auth(self) -> None:
        def serve(listener: socket.socket) -> None:
            connection, _ = listener.accept()
            with connection:
                connection.settimeout(5)
                connection.sendall(b"RFB 003.003\n")
                connection.recv(12)
                connection.sendall(struct.pack("!I", 1))  # type 1, no security result
                connection.recv(1)  # client init (3.3: no type selection byte from client)
                connection.sendall(struct.pack("!HH", 2, 2) + _PIXEL_FORMAT + struct.pack("!I", 0))
                data = b""
                while len(data) < 64:
                    chunk = connection.recv(1024)
                    if not chunk:
                        break
                    data += chunk
                    if b"\x03" in data:
                        break
                pixels = b"".join(struct.pack("!I", 0x00FF0000 | i) for i in range(4))
                connection.sendall(b"\x00\x00" + struct.pack("!H", 1))
                connection.sendall(struct.pack("!HHHHI", 0, 0, 2, 2, 0) + pixels)

        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        thread = threading.Thread(target=serve, args=(listener,), daemon=True)
        thread.start()
        try:
            client = VNCClient("127.0.0.1", port=listener.getsockname()[1], password="", timeout=5)
            client.connect()
            frame = client.read_update()
            self.assertEqual((frame.width, frame.height), (2, 2))
            client.close()
        finally:
            listener.close()
            thread.join(timeout=5)

    def test_read_update_returns_none_when_no_frame(self) -> None:
        """With no FramebufferUpdate within the poll window, read_update
        returns None instead of blocking until the socket timeout."""

        def serve(listener: socket.socket) -> None:
            connection, _ = listener.accept()
            with connection:
                connection.settimeout(5)
                connection.sendall(b"RFB 003.008\n")
                connection.recv(12)
                connection.sendall(b"\x01\x01")
                connection.recv(1)
                connection.sendall(b"\x00\x00\x00\x00")
                connection.recv(1)  # client flags
                connection.sendall(struct.pack("!HH", 4, 4) + _PIXEL_FORMAT + struct.pack("!I", 0))
                # Drain the client's SetPixelFormat/SetEncodings/FBU request.
                data = b""
                while len(data) < 64:
                    chunk = connection.recv(1024)
                    if not chunk:
                        break
                    data += chunk
                    if b"\x03" in data:
                        break
                # Never send a FramebufferUpdate.
                # Keep the connection open so the client sees a poll
                # timeout rather than a closed socket.
                import time as _time

                _time.sleep(1.0)

        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        thread = threading.Thread(target=serve, args=(listener,), daemon=True)
        thread.start()
        try:
            client = VNCClient("127.0.0.1", port=listener.getsockname()[1], password="", timeout=5)
            client.connect()
            frame = client.read_update(poll=0.2)
            self.assertIsNone(frame)
            client.close()
        finally:
            listener.close()
            thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
