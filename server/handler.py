# server/handler.py
import socket
from urllib.parse import urlsplit
from shared.utils import log

# Ensure logs flush immediately
def log_flush(msg):
    print(msg, flush=True)

def parse_request_target(first_line: str, headers: dict):
    parts = first_line.split()
    if len(parts) < 2:
        return None, None, None
    method = parts[0]
    target = parts[1]
    if target.startswith("http://") or target.startswith("https://"):
        parsed = urlsplit(target)
        host = parsed.hostname
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        path = parsed.path or "/"
        if parsed.query:
            path += "?" + parsed.query
        scheme = parsed.scheme
    else:
        hostport = headers.get("host", "")
        if ":" in hostport:
            host, port = hostport.split(":", 1)
            port = int(port)
        else:
            host = hostport
            port = 80
        path = target
        scheme = "http"

    # Patch: make localhost reachable from container
    if host in ["localhost", "127.0.0.1"]:
        host = "host.docker.internal"
        port=8082

    return host, int(port), path

def parse_headers(header_lines):
    headers = {}
    for line in header_lines:
        if ":" in line:
            k, v = line.split(":", 1)
            headers[k.strip().lower()] = v.strip()
    return headers

def handle_http_request_bytes(request_bytes: bytes) -> bytes:
    log_flush("handle_http_request_bytes called")
    try:
        text = request_bytes.decode(errors="ignore")
        lines = text.split("\r\n")
        first_line = lines[0]
        log_flush(f"First line: {first_line}")

        header_lines = []
        i = 1
        while i < len(lines) and lines[i] != "":
            header_lines.append(lines[i])
            i += 1
        headers = parse_headers(header_lines)
        log_flush(f"Parsed headers: {headers}")

        host, port, path = parse_request_target(first_line, headers)
        log_flush(f"Request target -> host: {host}, port: {port}, path: {path}")

        if host is None:
            log_flush("Bad request: host is None")
            return b"HTTP/1.1 400 Bad Request\r\nContent-Length: 0\r\n\r\n"

        parts = first_line.split()
        method = parts[0]
        new_first_line = f"{method} {path} HTTP/1.1\r\n"
        header_block = ""
        headers['host'] = f"{host}:{port}"
        for k, v in headers.items():
            header_block += f"{k}: {v}\r\n"
        header_block_bytes = header_block.encode()

        headers_end = text.find("\r\n\r\n")
        body = b""
        if headers_end != -1:
            body = request_bytes[headers_end+4:]

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as remote:
            remote.settimeout(10)
            log_flush(f"Offshore proxy connecting to {host}:{port}")
            remote.connect((host, port))
            to_send = new_first_line.encode() + header_block_bytes + b"\r\n" + body
            remote.sendall(to_send)

            chunks = []
            while True:
                try:
                    chunk = remote.recv(65536)
                except socket.timeout:
                    break
                if not chunk:
                    break
                chunks.append(chunk)

        log_flush(f"Response received: {len(b''.join(chunks))} bytes")
        return b"".join(chunks)

    except Exception as e:
        log_flush(f"Error in handle_http_request_bytes: {e}")
        return b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\n\r\n"
