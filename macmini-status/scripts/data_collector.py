#!/usr/bin/env python3
import time
import datetime
import random

print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] Coletor de Dados iniciado.", flush=True)

while True:
    val = round(random.uniform(20.0, 85.0), 2)
    now = datetime.datetime.now().strftime('%H:%M:%S')
    print(f"[{now}] Leitura de sensor: {val}°C", flush=True)
    time.sleep(5)
