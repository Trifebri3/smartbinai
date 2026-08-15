/**
 * SmartBin Otomatis - ESP32 Firmware (Koneksi USB Serial)
 * 
 * Deskripsi:
 * Firmware ini menghubungkan ESP32 ke Raspberry Pi via kabel USB Serial (UART).
 * - Membaca 4 Sensor Ultrasonik untuk memantau kapasitas bin secara real-time.
 * - Mengirim data kapasitas secara periodik ke Serial output sebagai JSON.
 * - Menerima perintah JSON dari Serial input untuk menggerakkan Servo H & V.
 * 
 * Library yang dibutuhkan (Install via Arduino Library Manager):
 * 1. ArduinoJson (by Benoit Blanchon)
 * 2. ESP32Servo (by Kevin Harrington) - Khusus untuk board ESP32
 */

#include <ArduinoJson.h>
#include <ESP32Servo.h>

// ================= KONFIGURASI PIN HARDWARE =================
// 1. PIN MOTOR SERVO
const int PIN_SERVO_H = 13; // Servo Horizontal (Yaw)
const int PIN_SERVO_V = 14; // Servo Vertikal (Pitch/Tilt)

// 2. PIN SENSOR ULTRASONIK (TRIG & ECHO)
// Bin 1: Organik
const int TRIG_ORGANIK = 4;
const int ECHO_ORGANIK = 16;
// Bin 2: Plastik
const int TRIG_PLASTIK = 17;
const int ECHO_PLASTIK = 18;
// Bin 3: Kertas
const int TRIG_KERTAS = 19;
const int ECHO_KERTAS = 21;
// Bin 4: Logam & Kaca
const int TRIG_LOGAM = 22;
const int ECHO_LOGAM = 23;

// ================= KONFIGURASI FISIK BIN =================
const float BIN_HEIGHT_CM = 40.0;    // Jarak sensor ke dasar saat bin kosong
const float MIN_DISTANCE_CM = 5.0;   // Jarak minimum sampah ke sensor (100% penuh)

// ================= DEKLARASI OBJEK & VARIABEL =================
Servo servoH;
Servo servoV;

unsigned long lastSensorReadTime = 0;
const unsigned long sensorInterval = 2000; // Kirim kapasitas setiap 2 detik

// Posisi Netral Servo
const int NEUTRAL_H = 90;
const int NEUTRAL_V = 0;

// Buffer penampung karakter serial masuk
String serialInputBuffer = "";

// ================= PENGENDALIAN SERVO =================
void moveServos(int targetH, int targetV, int delayMs) {
  // 1. Arahkan Servo Horizontal ke kompartemen target
  servoH.write(targetH);
  delay(600); // Tunggu servo H selesai bergerak
  
  // 2. Turunkan/Tilt Servo Vertikal untuk menjatuhkan sampah
  servoV.write(targetV);
  delay(delayMs); // Biarkan sampah jatuh
  
  // 3. Kembalikan Servo Vertikal ke posisi netral (tutup corong)
  servoV.write(NEUTRAL_V);
  delay(500);
  
  // 4. Kembalikan Servo Horizontal ke posisi tengah (siap menerima sampah baru)
  servoH.write(NEUTRAL_H);
  delay(500);
}

// ================= PENGUKURAN KAPASITAS ULTRASONIK =================
float getDistance(int trigPin, int echoPin) {
  digitalWrite(trigPin, LOW);
  delayMicroseconds(2);
  digitalWrite(trigPin, HIGH);
  delayMicroseconds(10);
  digitalWrite(trigPin, LOW);
  
  long duration = pulseIn(echoPin, HIGH, 30000); // Timeout 30ms (~5 meter)
  if (duration == 0) return BIN_HEIGHT_CM;       // Jika timeout, anggap bin kosong
  
  float distance = duration * 0.034 / 2.0;
  return distance;
}

float calculateCapacity(float distance) {
  if (distance >= BIN_HEIGHT_CM) return 0.0;
  if (distance <= MIN_DISTANCE_CM) return 100.0;
  
  float capacity = ((BIN_HEIGHT_CM - distance) / (BIN_HEIGHT_CM - MIN_DISTANCE_CM)) * 100.0;
  return constrain(capacity, 0.0, 100.0);
}

void readAndSendCapacities() {
  float distOrganik = getDistance(TRIG_ORGANIK, ECHO_ORGANIK);
  float distPlastik = getDistance(TRIG_PLASTIK, ECHO_PLASTIK);
  float distKertas  = getDistance(TRIG_KERTAS,  ECHO_KERTAS);
  float distLogam   = getDistance(TRIG_LOGAM,   ECHO_LOGAM);
  
  float capOrganik = calculateCapacity(distOrganik);
  float capPlastik = calculateCapacity(distPlastik);
  float capKertas  = calculateCapacity(distKertas);
  float capLogam   = calculateCapacity(distLogam);
  
  // Buat JSON Payload
  StaticJsonDocument<256> doc;
  doc["type"] = "capacity";
  
  JsonObject data = doc.createNestedObject("data");
  data["organik"] = capOrganik;
  data["plastik"] = capPlastik;
  data["kertas"] = capKertas;
  data["logam_kaca"] = capLogam;
  
  // Kirim data ke RPi lewat Serial (USB)
  serializeJson(doc, Serial);
  Serial.println(); // Tambahkan newline \n sebagai pembatas line-reading di Python
}

// ================= PARSING & PROSES INCOMING SERIAL JSON =================
void processIncomingCommand(String input) {
  StaticJsonDocument<256> doc;
  DeserializationError error = deserializeJson(doc, input);
  
  if (error) {
    // Abaikan jika bukan format JSON valid (menghindari crash oleh noise)
    return;
  }
  
  const char* msgType = doc["type"];
  if (msgType && strcmp(msgType, "servo_command") == 0) {
    int servoHAngle = doc["servo_h"];
    int servoVAngle = doc["servo_v"];
    int delayMs = doc["delay_ms"];
    
    // Jalankan pergerakan servo
    moveServos(servoHAngle, servoVAngle, delayMs);
  }
}

// ================= ARDUINO SETUP =================
void setup() {
  // Inisialisasi Serial untuk komunikasi USB pada baudrate 115200
  Serial.begin(115200);
  
  // Inisialisasi Pin Sensor Ultrasonik
  pinMode(TRIG_ORGANIK, OUTPUT); pinMode(ECHO_ORGANIK, INPUT);
  pinMode(TRIG_PLASTIK, OUTPUT); pinMode(ECHO_PLASTIK, INPUT);
  pinMode(TRIG_KERTAS,  OUTPUT); pinMode(ECHO_KERTAS,  INPUT);
  pinMode(TRIG_LOGAM,   OUTPUT); pinMode(ECHO_LOGAM,   INPUT);
  
  // Attach Servos (ESP32Servo)
  ESP32PWM::allocateTimer(0);
  ESP32PWM::allocateTimer(1);
  servoH.setPeriodHertz(50);
  servoV.setPeriodHertz(50);
  
  servoH.attach(PIN_SERVO_H, 500, 2400);
  servoV.attach(PIN_SERVO_V, 500, 2400);
  
  // Set Awal Servo ke Posisi Netral
  servoH.write(NEUTRAL_H);
  servoV.write(NEUTRAL_V);
}

// ================= ARDUINO LOOP =================
void loop() {
  // Membaca karakter dari Serial secara non-blocking
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == '\n') {
      serialInputBuffer.trim();
      if (serialInputBuffer.length() > 0) {
        processIncomingCommand(serialInputBuffer);
      }
      serialInputBuffer = ""; // Reset buffer setelah diproses
    } else {
      serialInputBuffer += c; // Tambahkan karakter ke buffer
    }
  }
  
  // Kirim data kapasitas berkala setiap 2 detik
  unsigned long currentMillis = millis();
  if (currentMillis - lastSensorReadTime >= sensorInterval) {
    lastSensorReadTime = currentMillis;
    readAndSendCapacities();
  }
}
