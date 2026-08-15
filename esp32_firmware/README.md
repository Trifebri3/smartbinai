# Panduan Koneksi Hardware & Firmware ESP32 (Kabel USB Serial)

Dokumen ini berisi daftar pinout, diagram pengkabelan (wiring), dan persiapan library sebelum mengunggah firmware `esp32_firmware.ino` ke modul ESP32 Anda.

---

## 🛠️ Komponen & Koneksi Utama

1.  **ESP32 Development Board** (NodeMCU-32S / ESP32 WROOM 32D)
2.  **Kabel USB (Micro-USB atau USB-C)**
    *   Berfungsi sebagai jalur transmisi data Serial (UART) sekaligus menyalurkan daya listrik dari Raspberry Pi ke ESP32. Hubungkan port USB ESP32 ke salah satu port USB pada Raspberry Pi 3B.
3.  **2x Motor Servo** (SG90 atau MG90S)
    *   **Servo H**: Rotasi horizontal (yaw/mengarahkan corong ke target kompartemen bin).
    *   **Servo V**: Rotasi vertikal (pitch/menjatuhkan sampah).
4.  **4x Sensor Ultrasonik HC-SR04** (Memantau kapasitas 4 kompartemen sampah).
5.  **Catu Daya Eksternal 5V (Minimal 2A)**
    *   > [!IMPORTANT]
    *   > **PENTING:** Jangan memberi daya pada Servo SG90/MG90S langsung dari pin 5V (VIN) ESP32. Arus kejut saat servo berputar dapat menyebabkan drop tegangan (*brownout*) yang membuat ESP32 sering reset/reboot sendiri. Gunakan adaptor 5V terpisah, dan hubungkan semua pin Ground (GND) bersama-sama.

---

## 🔌 Diagram Pengkabelan (Pin Mapping)

Hubungkan kabel sensor dan aktuator ke pin ESP32 sesuai tabel berikut:

### 1. Koneksi Motor Servo
| Nama Komponen | Pin Servo | Pin ESP32 | Sumber Daya |
| :--- | :--- | :--- | :--- |
| **Servo H (Horizontal)** | PWM (Kuning/Oranye) | **GPIO 13** | Adaptor 5V Eksternal |
| | VCC (Merah) | VCC (5V) | Adaptor 5V Eksternal |
| | GND (Hitam/Cokelat) | **GND** | GND Adaptor + GND ESP32 (Digabung) |
| **Servo V (Vertikal)** | PWM (Kuning/Oranye) | **GPIO 14** | Adaptor 5V Eksternal |
| | VCC (Merah) | VCC (5V) | Adaptor 5V Eksternal |
| | GND (Hitam/Cokelat) | **GND** | GND Adaptor + GND ESP32 (Digabung) |

### 2. Koneksi Sensor Ultrasonik HC-SR04
| Nama Sensor | Pin HC-SR04 | Pin ESP32 | Keterangan |
| :--- | :--- | :--- | :--- |
| **Bin 1: Organik** | Trig | **GPIO 4** | Trigger Pulsa |
| | Echo | **GPIO 16** | Echo Pulsa |
| **Bin 2: Plastik** | Trig | **GPIO 17** | Trigger Pulsa |
| | Echo | **GPIO 18** | Echo Pulsa |
| **Bin 3: Kertas** | Trig | **GPIO 19** | Trigger Pulsa |
| | Echo | **GPIO 21** | Echo Pulsa |
| **Bin 4: Logam & Kaca** | Trig | **GPIO 22** | Trigger Pulsa |
| | Echo | **GPIO 23** | Echo Pulsa |

---

## 💻 Persiapan Software & Library Arduino IDE

Sebelum melakukan compile, instal library berikut melalui **Sketch -> Include Library -> Manage Libraries...** di Arduino IDE:

1.  **ArduinoJson** (Oleh *Benoit Blanchon*) - Versi **6.x** atau **7.x** (untuk format kapasitas & parsing serial)
2.  **ESP32Servo** (Oleh *Kevin Harrington*) - Untuk mengontrol motor servo dengan timer PWM ESP32 yang stabil.

*(Catatan: Library WebSockets sudah tidak diperlukan lagi karena jalur komunikasi digantikan oleh USB Serial internal)*

### Cara Upload
1. Buka berkas `esp32_firmware.ino` di Arduino IDE.
2. Hubungkan ESP32 ke komputer/laptop menggunakan kabel USB.
3. Pilih board yang sesuai (**ESP32 Dev Module**) dan pilih Port COM yang aktif.
4. Klik tombol **Upload**.
5. Sesudah selesai, cabut kabel USB dari komputer/laptop, lalu pasang ke port USB Raspberry Pi 3B.
