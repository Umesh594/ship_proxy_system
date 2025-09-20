# shared/protocol.py
import struct

HEADER_FMT = "!I B"
HEADER_SIZE = struct.calcsize(HEADER_FMT)

TYPE_REQUEST = 0
TYPE_RESPONSE = 1
TYPE_TUNNEL = 2

class ProtocolError(Exception):
    pass

def recv_all(sock, n):
    data = b""
    while len(data) < n:
        chunk = sock.recv(n - len(data))
        if not chunk:
            raise ConnectionError("Socket closed while reading")
        data += chunk
    return data

def recv_message(sock):
    header = recv_all(sock, HEADER_SIZE)
    length, msg_type = struct.unpack(HEADER_FMT, header)
    payload = recv_all(sock, length) if length > 0 else b""
    return msg_type, payload

def send_message(sock, msg_type, payload: bytes):
    if payload is None:
        payload = b""
    header = struct.pack(HEADER_FMT, len(payload), msg_type)
    sock.sendall(header + payload)
