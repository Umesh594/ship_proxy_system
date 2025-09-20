import socket

def test_http_get():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.connect(("localhost", 8080))
        request = b"GET / HTTP/1.1\r\nHost: example.com\r\n\r\n"
        s.sendall(request)
        response = s.recv(4096)
        assert b"HTTP" in response
