# server/tunnel.py
import socket
import threading
from shared.protocol import send_message, recv_message, TYPE_TUNNEL, TYPE_RESPONSE
from shared.utils import log

def handle_https_connect(conn, payload: bytes):
    try:
        text = payload.decode(errors="ignore")
        first_line = text.split("\r\n")[0]
        parts = first_line.split()
        if len(parts) < 2:
            send_message(conn, TYPE_RESPONSE, b"HTTP/1.1 400 Bad Request\r\n\r\n")
            return

        target = parts[1]
        if ":" in target:
            host, port_str = target.split(":", 1)
            port = int(port_str)
        else:
            host = target
            port = 443

        log(f"Opening CONNECT tunnel to {host}:{port}")
        remote = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            remote.connect((host, port))
        except Exception as e:
            log(f"Failed to connect to target {host}:{port}: {e}")
            send_message(conn, TYPE_RESPONSE, b"HTTP/1.1 502 Bad Gateway\r\n\r\n")
            remote.close()
            return

        send_message(conn, TYPE_RESPONSE, b"HTTP/1.1 200 Connection Established\r\n\r\n")
        stop_event = threading.Event()

        def remote_to_offshore():
            try:
                while not stop_event.is_set():
                    data = remote.recv(4096)
                    if not data:
                        send_message(conn, TYPE_TUNNEL, b"")
                        break
                    send_message(conn, TYPE_TUNNEL, data)
            except Exception as e:
                log(f"remote_to_offshore error: {e}")
            finally:
                stop_event.set()
                try:
                    remote.close()
                except:
                    pass

        t = threading.Thread(target=remote_to_offshore, daemon=True)
        t.start()

        try:
            while not stop_event.is_set():
                mtype, payload = recv_message(conn)
                if mtype != TYPE_TUNNEL:
                    log(f"During tunnel: unexpected message type {mtype}")
                    break
                if len(payload) == 0:
                    break
                remote.sendall(payload)
        except Exception as e:
            log(f"error while reading tunnel frames from ship: {e}")
        finally:
            stop_event.set()
            try:
                remote.close()
            except:
                pass

    except Exception as e:
        log(f"handle_https_connect general error: {e}")
        try:
            send_message(conn, TYPE_RESPONSE, b"HTTP/1.1 500 Internal Server Error\r\n\r\n")
        except:
            pass
