"""Zero-dependency pure-Python RFC-6455 WebSocket handshake and frame codec.

Supports text/binary/continuation fragmentation, ping/pong/close control frames,
server-enforced client masking (1002 protocol error if unmasked), and configurable
payload limits (1009 message too big).
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import os
import struct

WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
MAX_WS_PAYLOAD_BYTES = 256 * 1024  # 256 KB DoS ceiling

OP_CONT = 0x0
OP_TEXT = 0x1
OP_BIN = 0x2
OP_CLOSE = 0x8
OP_PING = 0x9
OP_PONG = 0xA


class WebSocketError(Exception):
    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code


def compute_accept_key(sec_websocket_key: str) -> str:
    """Compute RFC-6455 §1.3 Sec-WebSocket-Accept digest."""
    digest = hashlib.sha1((sec_websocket_key.strip() + WS_GUID).encode("ascii")).digest()
    return base64.b64encode(digest).decode("ascii")


def encode_frame(opcode: int, payload: bytes, *, mask: bool = False, fin: bool = True) -> bytes:
    """Encode a single RFC-6455 WebSocket frame."""
    first = (0x80 if fin else 0x00) | (opcode & 0x0F)
    length = len(payload)
    mask_bit = 0x80 if mask else 0x00

    header = bytearray([first])
    if length < 126:
        header.append(mask_bit | length)
    elif length < 65536:
        header.append(mask_bit | 126)
        header.extend(struct.pack("!H", length))
    else:
        header.append(mask_bit | 127)
        header.extend(struct.pack("!Q", length))

    if mask:
        key = os.urandom(4)
        header.extend(key)
        masked = bytes(b ^ key[i & 3] for i, b in enumerate(payload))
        return bytes(header) + masked
    return bytes(header) + payload


def encode_close(code: int = 1000, reason: str = "", *, mask: bool = False) -> bytes:
    body = struct.pack("!H", code) + reason.encode("utf-8")[:120]
    return encode_frame(OP_CLOSE, body, mask=mask)


async def read_message(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    *,
    expect_masked: bool = True,
    max_payload: int = MAX_WS_PAYLOAD_BYTES,
) -> tuple[int, bytes] | None:
    """Read one complete (possibly fragmented) WebSocket message.

    Automatically responds to PING with PONG and returns `None` on clean CLOSE/EOF.
    Raises `WebSocketError` with the appropriate RFC-6455 close code on violations.
    """
    fragments: bytearray | None = None
    msg_opcode: int | None = None

    while True:
        try:
            head = await reader.readexactly(2)
        except asyncio.IncompleteReadError:
            return None

        b0, b1 = head[0], head[1]
        fin = bool(b0 & 0x80)
        opcode = b0 & 0x0F
        masked = bool(b1 & 0x80)
        length = b1 & 0x7F

        if expect_masked and not masked:
            raise WebSocketError(1002, "Client frames must be masked per RFC-6455")

        if length == 126:
            length = struct.unpack("!H", await reader.readexactly(2))[0]
        elif length == 127:
            length = struct.unpack("!Q", await reader.readexactly(8))[0]

        if length > max_payload:
            raise WebSocketError(1009, f"Frame payload {length} exceeds max {max_payload} bytes")

        mask_key = await reader.readexactly(4) if masked else b""
        raw_payload = await reader.readexactly(length) if length > 0 else b""
        payload = (
            bytes(b ^ mask_key[i & 3] for i, b in enumerate(raw_payload))
            if masked
            else raw_payload
        )

        # Control frames
        if opcode == OP_CLOSE:
            try:
                writer.write(encode_close(1000, mask=not expect_masked))
                await writer.drain()
            except OSError:
                pass
            return None
        if opcode == OP_PING:
            writer.write(encode_frame(OP_PONG, payload, mask=not expect_masked))
            await writer.drain()
            continue
        if opcode == OP_PONG:
            continue

        # Data frames
        if opcode in (OP_TEXT, OP_BIN):
            if fin and fragments is None:
                return opcode, payload
            msg_opcode = opcode
            fragments = bytearray(payload)
        elif opcode == OP_CONT:
            if fragments is None or msg_opcode is None:
                raise WebSocketError(1002, "Unexpected continuation frame")
            if len(fragments) + len(payload) > max_payload:
                raise WebSocketError(1009, "Fragmented message exceeds max payload size")
            fragments.extend(payload)
            if fin:
                return msg_opcode, bytes(fragments)
        else:
            raise WebSocketError(1002, f"Unsupported opcode: {opcode}")
