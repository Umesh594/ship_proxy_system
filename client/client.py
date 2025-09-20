# client/client.py
import socket
import threading
import os
import time
import re
from shared.protocol import (
    send_message,
    recv_message,
    TYPE_REQUEST,
    TYPE_RESPONSE,
    TYPE_TUNNEL,
)
from queue_manager import RequestQueue
from shared.utils import log

OFFSHORE_HOST = os.getenv("OFFSHORE_HOST", "localhost")
OFFSHORE_PORT = int(os.getenv("OFFSHORE_PORT", "8081"))
LISTEN_PORT = int(os.getenv("LISTEN_PORT", "8080"))

queue = RequestQueue()

def read_full_http_request(conn):
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = conn.recv(4096)
        if not chunk:
            break
        data += chunk

    if not data:
        return b""

    headers_end = data.find(b"\r\n\r\n")
    if headers_end == -1:
        return data

    headers_part = data[:headers_end].decode(errors="ignore")
    m = re.search(r"Content-Length:\s*(\d+)", headers_part, re.I)
    if m:
        content_length = int(m.group(1))
        body = data[headers_end + 4:]
        while len(body) < content_length:
            more = conn.recv(4096)
            if not more:
                break
            body += more
        return data[:headers_end + 4] + body
    else:
        return data

def handle_client(conn, addr):
    log(f"Client connected: {addr}")
    try:
        req = read_full_http_request(conn)
        if not req:
            conn.close()
            return
        queue.add((req, conn, addr))
    except Exception as e:
        log(f"Error reading client request: {e}")
        try:
            conn.close()
        except:
            pass

def ensure_offshore_connected(sock_info):
    s = sock_info.get("sock")
    if s:
        try:
            s.send(b"")
            return s
        except Exception:
            try:
                s.close()
            except:
                pass
            sock_info["sock"] = None

    while sock_info.get("sock") is None:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            s.connect((OFFSHORE_HOST, OFFSHORE_PORT))
            sock_info["sock"] = s
            log(f"Connected to offshore {OFFSHORE_HOST}:{OFFSHORE_PORT}")
            return s
        except Exception as e:
            log(f"Cannot connect to offshore ({e}), retrying in 1s...")
            time.sleep(1)
    return sock_info["sock"]

def forward_worker():
    sock_info = {"sock": None}
    while True:
        req, client_conn, addr = queue.get()
        try:
            offshore = ensure_offshore_connected(sock_info)

            if req.startswith(b"CONNECT"):
                send_message(offshore, TYPE_REQUEST, req)
                msg_type, payload = recv_message(offshore)
                if msg_type != TYPE_RESPONSE:
                    client_conn.sendall(payload if payload else b"HTTP/1.1 502 Bad Gateway\r\n\r\n")
                    client_conn.close()
                    continue  # ✅ no task_done here

                client_conn.sendall(payload)

                stop_event = threading.Event()

                def client_to_offshore():
                    try:
                        while not stop_event.is_set():
                            data = client_conn.recv(4096)
                            if not data:
                                send_message(offshore, TYPE_TUNNEL, b"")
                                break
                            send_message(offshore, TYPE_TUNNEL, data)
                    except:
                        pass
                    finally:
                        stop_event.set()

                def offshore_to_client():
                    try:
                        while not stop_event.is_set():
                            mtype, payload = recv_message(offshore)
                            if mtype != TYPE_TUNNEL:
                                stop_event.set()
                                break
                            if len(payload) == 0:
                                break
                            client_conn.sendall(payload)
                    except:
                        pass
                    finally:
                        stop_event.set()

                t1 = threading.Thread(target=client_to_offshore, daemon=True)
                t2 = threading.Thread(target=offshore_to_client, daemon=True)
                t1.start()
                t2.start()

                while not (stop_event.is_set() and not t1.is_alive() and not t2.is_alive()):
                    time.sleep(0.05)

                client_conn.close()
                continue  # ✅ no task_done here

            # --- Non-CONNECT requests ---
            send_message(offshore, TYPE_REQUEST, req)
            msg_type, payload = recv_message(offshore)
            if msg_type == TYPE_RESPONSE:
                try:
                    client_conn.sendall(payload)
                except Exception as e:
                    log(f"Error sending response to client: {e}")
            else:
                client_conn.sendall(b"HTTP/1.1 502 Bad Gateway\r\n\r\n")

        except ConnectionError as e:
            log(f"Connection error with offshore: {e}")
            try:
                if sock_info.get("sock"):
                    sock_info["sock"].close()
            except:
                pass
            sock_info["sock"] = None
            queue.add((req, client_conn, addr))
        except Exception as e:
            log(f"Unexpected forward error: {e}")
            try:
                client_conn.sendall(b"HTTP/1.1 500 Internal Server Error\r\n\r\n")
            except:
                pass
            try:
                client_conn.close()
            except:
                pass
        finally:
            if not req.startswith(b"CONNECT"):
                try:
                    client_conn.close()
                except:
                    pass
            queue.task_done()  # ✅ exactly once per get()

def main():
    t = threading.Thread(target=forward_worker, daemon=True)
    t.start()
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("0.0.0.0", LISTEN_PORT))
        s.listen(200)
        log(f"Ship proxy listening on 0.0.0.0:{LISTEN_PORT}, forwarding to {OFFSHORE_HOST}:{OFFSHORE_PORT}")
        while True:
            client_conn, addr = s.accept()
            threading.Thread(target=handle_client, args=(client_conn, addr), daemon=True).start()

if __name__ == "__main__":
    main()
