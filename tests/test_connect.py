import requests

def test_https_connect():
    resp = requests.get(
        "https://example.com",
        proxies={"http": "http://localhost:8080", "https": "http://localhost:8080"},
        timeout=10
    )
    assert resp.status_code == 200
    assert "Example Domain" in resp.text
