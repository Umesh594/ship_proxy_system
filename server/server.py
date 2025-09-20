# server/server.py
import socket
import threading
import os
from shared.protocol import (
    recv_message,
    send_message,
    TYPE_REQUEST,
    TYPE_RESPONSE,
    TYPE_TUNNEL,
)
from handler import handle_http_request_bytes
from tunnel import handle_https_connect
from shared.utils import log

LISTEN_PORT = int(os.getenv("SERVER_PORT", "8081"))

def client_handler(conn, addr):
    log(f"Ship proxy connected: {addr}")
    try:
        while True:
            msg_type, payload = recv_message(conn)
            if msg_type is None:
                break
            if msg_type != TYPE_REQUEST:
                log(f"Unexpected message type {msg_type} from ship")
                continue

            if payload.startswith(b"CONNECT"):
                handle_https_connect(conn, payload)
            else:
                response_bytes = handle_http_request_bytes(payload)
                send_message(conn, TYPE_RESPONSE, response_bytes)
    except ConnectionError:
        log("Ship connection closed")
    except Exception as e:
        log(f"Server handler error: {e}")
    finally:
        try:
            conn.close()
        except:
            pass
        log("Closed ship connection")

def main():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("0.0.0.0", LISTEN_PORT))
        s.listen(5)
        log(f"Offshore proxy listening on 0.0.0.0:{LISTEN_PORT}")
        while True:
            conn, addr = s.accept()
            threading.Thread(target=client_handler, args=(conn, addr), daemon=True).start()

if __name__ == "__main__":
    main()
