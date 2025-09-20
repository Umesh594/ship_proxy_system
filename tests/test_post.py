import requests

def test_http_post():
    # For local self-signed HTTPS, disable verification
    url = "http://httpbin.org/post"  # or HTTPS if needed: "https://httpbin.org/post"
    data = {"key": "value"}
    resp = requests.post(
        url,
        data=data,
        proxies={"http": "http://localhost:8080", "https": "http://localhost:8080"},
        timeout=10,
        verify=False  # needed if HTTPS with self-signed certs
    )
    assert resp.status_code == 200
    assert resp.json()["form"] == data
