import pyaudio
import threading
import queue
import requests
import time

CHUNK = 1024
RATE = 16000

send_queue = queue.Queue()

def sender():
    print("[sender] 시작")
    while True:
        data = send_queue.get()
        if data is None:
            print("[sender] 종료")
            break
        try:
            r = requests.post("http://host.docker.internal:8000/audio-chunk", data = data)
            print(f"[sender] status : {r.status_code}")
        except Exception as e:
            print(f"[sender] {e}")

print("[main] PyAudio 초기화")

p = pyaudio.PyAudio()

print("[main] stream.open 시작")

stream = p.open(format = pyaudio.paInt16, channels = 1, rate = RATE, input = True, frames_per_buffer = CHUNK)

print("[main] stream.open 종료")

threading.Thread(target = sender, daemon = True).start()

try:
    while True:
        data = stream.read(CHUNK)
        print(f"[main] {len(data)} bytes")
        send_queue.put(data)

except KeyboardInterrupt:
    print("[main] 종료")

send_queue.put(None)

stream.stop_stream()
stream.close()

p.terminate()