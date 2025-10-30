import docker
import time
import os
from collections import deque
import requests

client = docker.from_env()
nginx_container = client.containers.get('nginx')

request_window = deque(maxlen=int(os.getenv('WINDOW_SIZE', 200)))
last_pool = None
last_alert_time = 0

print("Watcher started - reading nginx logs from container stdout...")

for line in nginx_container.logs(stream=True, follow=True):
    log_line = line.decode().strip()
    # PARSE LOG LINE AND DETECT ERRORS HERE


print(f"LOG: {log_line}")
