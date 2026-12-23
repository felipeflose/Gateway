#!/usr/bin/env python3
import time
import sys
import datetime

print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] Task iniciado com sucesso!", flush=True)

counter = 1
try:
    while True:
        now = datetime.datetime.now().strftime('%H:%M:%S')
        print(f"[{now}] Processando ciclo #{counter}... status: OK", flush=True)
        counter += 1
        time.sleep(3)
except KeyboardInterrupt:
    print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] Task interrompido via signal.", flush=True)
