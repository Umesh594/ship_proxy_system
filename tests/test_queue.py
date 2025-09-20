import requests
import threading

results = []

def worker(i):
    try:
        resp = requests.get(
            "http://httpbin.org/get",
            proxies={"http": "http://localhost:8080"},
            timeout=10
        )
        results.append((i, resp.status_code))
    except Exception as e:
        results.append((i, None))

def test_queue_order():
    threads = []
    for i in range(3):
        t = threading.Thread(target=worker, args=(i,))
        t.start()
        threads.append(t)
    for t in threads:
        t.join()

    # Ensure all requests succeeded
    assert all(status == 200 for _, status in results)
    # Ensure order preserved
    assert [i for i, _ in results] == sorted(i for i, _ in results)
