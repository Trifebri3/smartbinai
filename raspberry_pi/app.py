import os
import cv2
import json
import time
import asyncio
import threading
from typing import Dict, Set
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.responses import StreamingResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from PIL import Image
import numpy as np
import serial

from inference import SmartBinClassifier

app = FastAPI(title="SmartBin IoT Dashboard")

# Setup templates & static files directories
templates = Jinja2Templates(directory="raspberry_pi/templates")
app.mount("/static", StaticFiles(directory="raspberry_pi/static"), name="static")

# Global state
config_path = "raspberry_pi/config.json"
with open(config_path, "r") as f:
    config = json.load(f)

# Initialize Classifier
classifier = SmartBinClassifier(config_path)

# Active WebSocket connections for Dashboard Web UI
dashboard_sockets: Set[WebSocket] = set()

# Real-time state
bin_capacities = {
    "organik": 0.0,
    "plastik": 0.0,
    "kertas": 0.0,
    "logam_kaca": 0.0
}
system_status = "Standby (Mencari Sampah)"
latest_detection = {"class": "-", "confidence": 0.0, "time": "-"}
detection_history = []

# Camera Manager
class CameraManager:
    def __init__(self, device_idx=0, width=640, height=480, fps=10, flip=False):
        self.device_idx = device_idx
        self.width = width
        self.height = height
        self.fps = fps
        self.flip = flip
        self.latest_frame = None
        self.running = False
        self.lock = threading.Lock()
        self.cap = None
        self.simulated = False
        
        self.start()

    def start(self):
        self.running = True
        self.cap = cv2.VideoCapture(self.device_idx)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        
        if not self.cap.isOpened():
            print(f"[Camera] WARNING: Kamera dengan index {self.device_idx} tidak dapat dibuka. Mengaktifkan mode simulasi.")
            self.simulated = True
        
        self.thread = threading.Thread(target=self._capture_loop, daemon=True)
        self.thread.start()

    def _capture_loop(self):
        delay = 1.0 / self.fps
        angle = 0
        while self.running:
            start_time = time.time()
            if self.simulated:
                # Generate dummy frame (dynamic simulation pattern)
                frame = np.zeros((self.height, self.width, 3), dtype=np.uint8)
                # Draw dynamic gradient
                cv2.putText(frame, "SIMULASI WEB CAM", (50, 80), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 0), 2)
                cv2.putText(frame, f"System Time: {time.strftime('%H:%M:%S')}", (50, 130), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (200, 200, 200), 2)
                cv2.putText(frame, f"AI Mode: {classifier.mode}", (50, 180), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 165, 0), 2)
                # Draw a rotating circle to simulate live feed
                cx = int(self.width / 2 + 100 * np.cos(angle))
                cy = int(self.height / 2 + 100 * np.sin(angle))
                cv2.circle(frame, (cx, cy), 20, (0, 122, 255), -1)
                angle += 0.1
                
                with self.lock:
                    self.latest_frame = frame
            else:
                ret, frame = self.cap.read()
                if ret:
                    if self.flip:
                        frame = cv2.flip(frame, -1)
                    with self.lock:
                        self.latest_frame = frame
                else:
                    print("[Camera] Gagal membaca frame. Fallback ke simulasi.")
                    self.simulated = True
            
            elapsed = time.time() - start_time
            sleep_time = max(0, delay - elapsed)
            time.sleep(sleep_time)

    def get_frame(self):
        with self.lock:
            if self.latest_frame is not None:
                return self.latest_frame.copy()
            return None

    def stop(self):
        self.running = False
        if self.cap and self.cap.isOpened():
            self.cap.release()

camera_manager = CameraManager(
    device_idx=config["camera"]["device_index"],
    width=config["camera"]["width"],
    height=config["camera"]["height"],
    fps=config["camera"]["fps"],
    flip=config["camera"]["flip"]
)

# USB Serial Manager for ESP32 Communication
class SerialManager:
    def __init__(self, port="/dev/ttyUSB0", baudrate=115200, enabled=True):
        self.port = port
        self.baudrate = baudrate
        self.enabled = enabled
        self.ser = None
        self.running = False
        if self.enabled:
            self.start()

    def start(self):
        self.running = True
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        print(f"[Serial] Memulai thread pembacaan serial pada port {self.port}...")
        while self.running:
            if self.ser is None or not self.ser.is_open:
                try:
                    self.ser = serial.Serial(self.port, self.baudrate, timeout=1.0)
                    print(f"[Serial] Terhubung ke ESP32 di port {self.port}!")
                except Exception:
                    # Failed to open serial port (silently sleep and retry)
                    time.sleep(2.0)
                    continue
            
            try:
                if self.ser.in_waiting > 0:
                    line = self.ser.readline().decode('utf-8', errors='ignore').strip()
                    if line:
                        self.process_line(line)
            except Exception as e:
                print(f"[Serial Error] Koneksi terputus: {e}")
                if self.ser:
                    self.ser.close()
                self.ser = None
                time.sleep(2.0)

    def process_line(self, line):
        global bin_capacities
        try:
            # Print raw serial message for troubleshooting
            print(f"[Serial Rx] {line}")
            
            if line.startswith("{") and line.endswith("}"):
                payload = json.loads(line)
                if payload.get("type") == "capacity":
                    capacities = payload.get("data", {})
                    for k, v in capacities.items():
                        if k in bin_capacities:
                            bin_capacities[k] = float(v)
                    
                    # Forward data kapasitas ke dashboard
                    asyncio.run_coroutine_threadsafe(
                        broadcast_to_dashboards({
                            "type": "capacity_update",
                            "capacities": bin_capacities
                        }),
                        loop
                    )
        except Exception as e:
            print(f"[Serial JSON Error] Gagal memproses baris serial: {e}")

    def stop(self):
        self.running = False
        if self.ser and self.ser.is_open:
            self.ser.close()

serial_manager = SerialManager(
    port=config["serial"]["port"],
    baudrate=config["serial"]["baudrate"],
    enabled=config["serial"]["enabled"]
)

# Function to write command to USB Serial
def send_servo_command(waste_class: str, servo_h: int, servo_v: int):
    payload = {
        "type": "servo_command",
        "class": waste_class,
        "servo_h": servo_h,
        "servo_v": servo_v,
        "delay_ms": config["servos"]["delay_ms"]
    }
    msg = json.dumps(payload) + "\n"
    print(f"[Serial Tx] Mengirim perintah servo ke ESP32: {msg.strip()}")
    
    if serial_manager and serial_manager.ser and serial_manager.ser.is_open:
        try:
            serial_manager.ser.write(msg.encode('utf-8'))
        except Exception as e:
            print(f"[Serial Error] Gagal menulis ke serial: {e}")
    else:
        print("[Serial WARNING] Perangkat ESP32 tidak terhubung lewat serial. Perintah diabaikan.")

# Background Task for AI Inference
class AILoop:
    def __init__(self):
        self.running = True
        self.cooldown_seconds = config["servos"]["delay_ms"] / 1000.0
        self.last_detection_time = 0
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        global system_status, latest_detection
        print("[AI Loop] Background thread dimulai...")
        
        while self.running:
            time.sleep(0.3)  # Periksa frame setiap 300ms (sekitar 3 fps, efisien untuk Pi 3B)
            
            now = time.perf_counter()
            # Cek jika dalam masa cooldown servo berputar
            if now - self.last_detection_time < self.cooldown_seconds:
                continue
                
            frame = camera_manager.get_frame()
            if frame is None:
                continue
                
            # Convert frame dari OpenCV (BGR) ke RGB untuk PIL
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            pil_image = Image.fromarray(rgb_frame)
            
            class_name, confidence = classifier.predict(pil_image)
            
            if class_name not in ["unknown", "error"]:
                # Sampah terdeteksi!
                self.last_detection_time = time.perf_counter()
                
                # Update status
                system_status = f"Memproses Sampah [{class_name.upper()}]"
                latest_detection = {
                    "class": class_name,
                    "confidence": round(confidence * 100, 2),
                    "time": time.strftime("%H:%M:%S")
                }
                
                # Masukkan ke riwayat log (maks 10 baris)
                detection_history.insert(0, {
                    "time": latest_detection["time"],
                    "class": class_name,
                    "confidence": f"{latest_detection['confidence']}%",
                    "action": f"Servo H: {config['servos']['mappings'][class_name]['servo_h']}°, V: {config['servos']['mappings'][class_name]['servo_v']}°"
                })
                if len(detection_history) > 10:
                    detection_history.pop()
                
                # Cari sudut servo untuk kelas ini
                servo_angles = config["servos"]["mappings"][class_name]
                
                # Kirim perintah servo ke ESP32 lewat serial
                send_servo_command(class_name, servo_angles["servo_h"], servo_angles["servo_v"])
                
                # Broadcast ke dashboard
                asyncio.run_coroutine_threadsafe(
                    broadcast_to_dashboards({
                        "type": "detection",
                        "data": latest_detection,
                        "status": system_status,
                        "history": detection_history
                    }),
                    loop
                )
                
                # Tunggu hingga servo kembali ke posisi netral
                time.sleep(self.cooldown_seconds)
                system_status = "Standby (Mencari Sampah)"
                
                asyncio.run_coroutine_threadsafe(
                    broadcast_to_dashboards({
                        "type": "status_update",
                        "status": system_status
                    }),
                    loop
                )

# Coroutine to broadcast updates to connected Dashboard browsers
async def broadcast_to_dashboards(data: dict):
    msg = json.dumps(data)
    disconnected = set()
    for ws in dashboard_sockets:
        try:
            await ws.send_text(msg)
        except Exception:
            disconnected.add(ws)
            
    for ws in disconnected:
        dashboard_sockets.remove(ws)

# Route to serve Dashboard Page
@app.get("/")
async def get_dashboard(request: Request):
    return templates.TemplateResponse("index.html", {
        "request": request,
        "active_mode": classifier.mode,
        "classes": classifier.classes,
        "confidence_threshold": classifier.confidence_threshold,
        "bin_capacities": bin_capacities,
        "system_status": system_status,
        "latest_detection": latest_detection,
        "detection_history": detection_history
    })

# Streaming video feed
def gen_frames():
    while True:
        frame = camera_manager.get_frame()
        if frame is not None:
            if latest_detection["class"] != "-" and system_status.startswith("Memproses"):
                cv2.rectangle(frame, (10, 10), (320, 50), (0, 0, 0), -1)
                cv2.putText(
                    frame,
                    f"{latest_detection['class'].upper()} ({latest_detection['confidence']}%)",
                    (15, 38),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 255, 0),
                    2
                )
            
            # Encode ke JPG
            ret, buffer = cv2.imencode('.jpg', frame)
            if ret:
                frame_bytes = buffer.tobytes()
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
        time.sleep(0.1)

@app.get("/video_feed")
async def video_feed():
    return StreamingResponse(gen_frames(), media_type="multipart/x-mixed-replace; boundary=frame")

# Endpoint to update configurations dynamically from Web UI
@app.post("/api/config")
async def update_api_config(data: Dict):
    global classifier
    mode_changed = False
    
    if "active_mode" in data:
        config["model"]["active_mode"] = data["active_mode"]
        mode_changed = True
        
    if "confidence_threshold" in data:
        config["model"]["confidence_threshold"] = float(data["confidence_threshold"])
        
    # Save back to config.json
    with open(config_path, "w") as f:
        json.dump(config, f, indent=2)
        
    if mode_changed:
        classifier = SmartBinClassifier(config_path)
        
    await broadcast_to_dashboards({
        "type": "config_update",
        "data": {
            "active_mode": classifier.mode,
            "confidence_threshold": classifier.confidence_threshold
        }
    })
    return {"status": "success", "config": config["model"]}

# Endpoint to manually test servos
@app.post("/api/test_servo")
async def test_servo(data: Dict):
    waste_class = data.get("class", "organik")
    if waste_class in config["servos"]["mappings"]:
        angles = config["servos"]["mappings"][waste_class]
        send_servo_command(waste_class, angles["servo_h"], angles["servo_v"])
        return {"status": "success", "message": f"Manual test sent for {waste_class}"}
    return {"status": "error", "message": "Invalid class name"}

# WebSocket Endpoint for Dashboard
@app.websocket("/ws/dashboard")
async def websocket_dashboard(websocket: WebSocket):
    await websocket.accept()
    dashboard_sockets.add(websocket)
    print(f"[WebSocket] Dashboard terhubung: {websocket.client}")
    try:
        # Check connection status of ESP32
        esp_online = serial_manager.ser is not None and serial_manager.ser.is_open
        
        await websocket.send_json({
            "type": "init",
            "status": system_status,
            "capacities": bin_capacities,
            "latest": latest_detection,
            "history": detection_history,
            "config": {
                "active_mode": classifier.mode,
                "confidence_threshold": classifier.confidence_threshold
            }
        })
        
        # Trigger an initial device status display update
        await websocket.send_json({
            "type": "capacity_update",
            "capacities": bin_capacities
        })
        
        while True:
            data = await websocket.receive_text()
            payload = json.loads(data)
            if payload.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        print(f"[WebSocket] Dashboard terputus: {websocket.client}")
    finally:
        dashboard_sockets.remove(websocket)

# Setup asyncio event loop sharing
loop = asyncio.get_event_loop()
ai_loop = AILoop()

@app.on_event("shutdown")
def shutdown_event():
    camera_manager.stop()
    serial_manager.stop()
    ai_loop.running = False
    print("[Server] App dimatikan. Semua thread dihentikan.")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host=config["server"]["host"], port=config["server"]["port"], reload=False)
