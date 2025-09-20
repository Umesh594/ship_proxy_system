# shared/utils.py
import datetime
import sys

def log(msg):
    print(f"[{datetime.datetime.now().isoformat()}] {msg}", file=sys.stdout, flush=True)
