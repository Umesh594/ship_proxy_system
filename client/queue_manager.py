# client/queue_manager.py
import queue
from shared.utils import log

class RequestQueue:
    def __init__(self):
        self.q = queue.Queue()

    def add(self, req):
        log("Request queued")
        self.q.put(req)

    def get(self):
        return self.q.get()

    def task_done(self):
        self.q.task_done()
