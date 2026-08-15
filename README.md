# SmartBin AI - Sistem Tempat Sampah Pintar Otomatis & Pemantau Real-Time

SmartBin AI adalah proyek IoT berbasis Edge AI untuk klasifikasi otomatis 4 jenis sampah (**Organik**, **Plastik**, **Kertas**, **Logam/Kaca**) menggunakan **Raspberry Pi 3 Model B** sebagai pemroses citra (AI Model), serta **ESP32** sebagai pengendali motor servo untuk mekanik pemilah (*sorting*) dan sensor ultrasonik untuk memantau kapasitas sampah secara real-time.

Kedua perangkat terhubung langsung menggunakan **kabel USB Serial**, menyederhanakan arsitektur IoT dan meningkatkan keandalan secara offline (bebas dari gangguan sinyal Wi-Fi). Pemantauan tetap dapat dilakukan secara nirkabel melalui **Dashboard Web** yang di-host langsung oleh FastAPI di Raspberry Pi.

---

## 🏗️ Arsitektur Proyek

Proyek ini terbagi menjadi dua bagian utama:
1.  **`raspberry_pi/`**: Berisi server utama (FastAPI), modul inferensi TFLite + XGBoost, dan UI Dashboard Web.
2.  **`esp32_firmware/`**: Berisi firmware Arduino IDE untuk mikrokontroler ESP32 guna membaca sensor kapasitas dan mengendalikan servo.

```text
smartbin-iot/
├── raspberry_pi/
│   ├── app.py                      # Server FastAPI & Serial Manager (pyserial)
│   ├── inference.py                # Wrapper Inferensi AI (TFLite & XGBoost)
│   ├── config.json                 # Setelan Jaringan, Serial Port, Sudut Servo, & Threshold
│   ├── requirements.txt            # Dependency Python (termasuk pyserial)
│   ├── models/                     # Folder Penyimpanan Model TFLite/XGBoost
│   │   ├── cnn_baseline_int8.tflite
│   │   ├── feature_extractor_int8.tflite
│   │   └── xgb_classifier.json
│   ├── templates/
│   │   └── index.html              # UI Web Dashboard
│   └── static/
│       ├── css/style.css           # Styling Dashboard
│       └── js/dashboard.js         # Logika WebSockets Dashboard
│
├── esp32_firmware/
│   ├── esp32_firmware.ino          # Firmware ESP32 (Serial UART)
│   └── README.md                   # Wiring hardware & panduan pinout USB Serial
│
└── README.md                       # Panduan Utama Setup Proyek (File Ini)
```

---

## ⚡ Fitur Utama

-   **USB Serial Communication**: Komunikasi berlatensi sangat rendah antara Raspberry Pi 3B dan ESP32 menggunakan kabel USB tanpa membutuhkan konektivitas Wi-Fi lokal, menghilangkan masalah disconnect/loss-connection.
-   **Edge AI Computing**: Model AI dijalankan secara lokal di Raspberry Pi 3B menggunakan format **TFLite INT8 Quantized** dan **XGBoost Classifier** sehingga hemat daya, RAM, dan tidak memerlukan koneksi internet untuk memproses gambar.
-   **Simulated Camera Fallback**: Server tetap berjalan dan menampilkan video feed virtual untuk debugging jika kamera fisik belum tersambung ke Raspberry Pi.
-   **Modern UI Dashboard**: UI modern berbasis Tailwind CSS dengan dynamic theme dan visual progress bar untuk memantau kapasitas bin serta log aktivitas penyortiran secara real-time.

---

## 🛠️ Langkah Deployment & Instalasi di Raspberry Pi

Ikuti langkah-langkah berikut langsung pada terminal Raspberry Pi OS Anda:

### 1. Persiapan Sistem & Kloning Repositori
Pastikan Raspberry Pi Anda terhubung ke internet untuk instalasi paket:
```bash
# Update paket sistem
sudo apt update && sudo apt upgrade -y

# Install dependensi sistem untuk OpenCV & Python
sudo apt install -y python3-pip python3-venv python3-opencv libatlas-base-dev libjasper-dev

# Clone repositori dari GitHub Anda (Sesuaikan URL)
git clone https://github.com/USERNAME/smartbin-iot.git
cd smartbin-iot/raspberry_pi
```

### 2. Membuat Virtual Environment (Rekomendasi)
Gunakan Virtual Environment agar library python proyek tidak bentrok dengan library sistem operasi:
```bash
# Membuat virtual environment bernama 'venv'
python3 -m venv venv

# Mengaktifkan virtual environment
source venv/bin/activate
```

### 3. Menginstal Dependensi Python
Instal seluruh package python yang dibutuhkan (termasuk `pyserial`):
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

> [!NOTE]
> **Catatan Instalasi `tflite-runtime`:**
> Pada beberapa versi sistem operasi Raspberry Pi, tflite-runtime lebih baik diinstal secara manual agar kompatibel dengan arsitektur ARM CPU:
> ```bash
> pip install tflite-runtime
> ```

### 4. Menjalankan Aplikasi
Setelah instalasi selesai, colokkan webcam USB dan board ESP32 ke port USB Raspberry Pi 3B, lalu jalankan server:
```bash
python app.py
```
Aplikasi akan berjalan pada port `8000`. Buka browser dari HP atau laptop yang terhubung ke satu jaringan WiFi yang sama dengan mengetik:
`http://<IP_RASPBERRY_PI>:8000` (Contoh: `http://192.168.1.100:8000`)

---

## 🔌 Langkah Setup ESP32
1.  Buka Arduino IDE di komputer/laptop Anda.
2.  Instal library **ArduinoJson** dan **ESP32Servo** melalui Library Manager.
3.  Buka berkas `esp32_firmware/esp32_firmware.ino`.
4.  Hubungkan kabel sensor HC-SR04 dan motor servo sesuai panduan di [esp32_firmware/README.md](file:///c:/Users/user/Downloads/Model%20tflite/esp32_firmware/README.md).
5.  Unggah (*Upload*) firmware ke board ESP32 Anda.
6.  Setelah selesai, cabut ESP32 dari laptop dan sambungkan menggunakan kabel USB ke salah satu port USB Raspberry Pi 3B.

---

## ⚙️ Kustomisasi Port Serial & Sudut Servo
Anda dapat menyesuaikan port serial yang terdeteksi di Raspberry Pi (default `/dev/ttyUSB0` atau `/dev/ttyACM0`) dengan mengedit berkas `raspberry_pi/config.json`:
```json
"serial": {
  "port": "/dev/ttyUSB0",
  "baudrate": 115200,
  "enabled": true
}
```
Anda juga dapat menyesuaikan sudut putaran servo horizontal dan vertikal untuk masing-masing sampah pada berkas `config.json` tersebut:
-   `servo_h`: Sudut horizontal untuk mengarahkan corong ke bin sampah yang sesuai.
-   `servo_v`: Sudut vertikal untuk memiringkan/membuka corong pembuangan (mengisi sampah).
