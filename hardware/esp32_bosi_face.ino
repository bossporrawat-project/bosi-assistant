/*
 * Bosi DIY Desk Robot Firmware (ESP32 / ESP32-S3)
 * - จอ OLED 128x64 (SSD1306 I2C) แสดงหน้าตาอารมณ์ของ Bosi (ปกติ / คิด / ดีใจ / หัวใจ / เฝ้าบ้าน)
 * - วงแหวนไฟ NeoPixel (WS2812B) เปลี่ยนสีตามสถานะ
 * - เซอร์โวมอเตอร์ 1 แกน (SG90) หันหน้ามองประตูหรือหันทักทาย
 * - ซิงก์สถานะเรียลไทม์จาก Bosi Backend (GET /api/hardware/state)
 *
 * ไลบรารีที่ต้องติดตั้งใน Arduino IDE:
 * 1. Adafruit GFX Library + Adafruit SSD1306
 * 2. Adafruit NeoPixel
 * 3. ESP32Servo
 * 4. ArduinoJson
 */

#include <WiFi.h>
#include <HTTPClient.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <Adafruit_NeoPixel.h>
#include <ESP32Servo.h>
#include <ArduinoJson.h>

// --- ตั้งค่า Wi-Fi และ IP ของเครื่องที่รัน Bosi Backend ---
const char* WIFI_SSID = "YOUR_WIFI_NAME";
const char* WIFI_PASS = "YOUR_WIFI_PASSWORD";
const char* BOSI_SERVER = "http://192.168.1.100:8000/api/hardware/state";

// --- ขาเชื่อมต่ออุปกรณ์ ---
#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64
#define OLED_RESET -1
#define NEOPIXEL_PIN 18
#define NEOPIXEL_COUNT 12
#define SERVO_PIN 19

Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, OLED_RESET);
Adafruit_NeoPixel ring(NEOPIXEL_COUNT, NEOPIXEL_PIN, NEO_GRB + NEO_KHZ800);
Servo neckServo;

String currentEmotion = "idle";
unsigned long lastPoll = 0;
unsigned long lastBlink = 0;

void setRingColor(uint8_t r, uint8_t g, uint8_t b) {
  for (int i = 0; i < NEOPIXEL_COUNT; i++) {
    ring.setPixelColor(i, ring.Color(r, g, b));
  }
  ring.show();
}

void drawHeart(int cx, int cy) {
  display.fillCircle(cx - 7, cy - 4, 7, SSD1306_WHITE);
  display.fillCircle(cx + 7, cy - 4, 7, SSD1306_WHITE);
  display.fillTriangle(cx - 14, cy - 1, cx + 14, cy - 1, cx, cy + 14, SSD1306_WHITE);
}

void drawFace(const String& emotion, bool blink = false) {
  display.clearDisplay();
  if (blink && emotion == "idle") {
    display.fillRoundRect(24, 30, 30, 5, 2, SSD1306_WHITE);
    display.fillRoundRect(74, 30, 30, 5, 2, SSD1306_WHITE);
  } else if (emotion == "love") {
    drawHeart(39, 32);
    drawHeart(89, 32);
    setRingColor(255, 60, 110);
    neckServo.write(90);
  } else if (emotion == "happy") {
    display.drawCircle(39, 36, 14, SSD1306_WHITE);
    display.drawCircle(89, 36, 14, SSD1306_WHITE);
    display.fillRect(20, 36, 90, 20, SSD1306_BLACK);
    setRingColor(34, 197, 94);
    neckServo.write(95);
  } else if (emotion == "away") {
    display.fillRoundRect(24, 32, 30, 6, 3, SSD1306_WHITE);
    display.fillRoundRect(74, 32, 30, 6, 3, SSD1306_WHITE);
    setRingColor(234, 179, 8);
    neckServo.write(120); // หันมองประตู
  } else if (emotion == "thinking") {
    display.fillRoundRect(20, 18, 28, 28, 4, SSD1306_WHITE);
    display.fillRoundRect(70, 18, 28, 28, 4, SSD1306_WHITE);
    setRingColor(245, 158, 11);
    neckServo.write(75);
  } else if (emotion == "listening") {
    display.fillRoundRect(24, 14, 30, 36, 5, SSD1306_WHITE);
    display.fillRoundRect(74, 14, 30, 36, 5, SSD1306_WHITE);
    setRingColor(56, 189, 248);
    neckServo.write(85);
  } else {
    display.fillRoundRect(24, 16, 30, 32, 5, SSD1306_WHITE);
    display.fillRoundRect(74, 16, 30, 32, 5, SSD1306_WHITE);
    setRingColor(90, 110, 130);
    neckServo.write(90);
  }
  display.display();
}

void setup() {
  Serial.begin(115200);
  ring.begin();
  ring.setBrightness(60);
  neckServo.attach(SERVO_PIN);
  neckServo.write(90);

  if (!display.begin(SSD1306_SWITCHCAPVCC, 0x3C)) {
    Serial.println("ไม่พบจอ OLED ที่ 0x3C");
    for (;;) delay(1000);
  }
  drawFace("idle");

  WiFi.begin(WIFI_SSID, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) {
    delay(400);
    Serial.print(".");
  }
  Serial.println("\nBosi ESP32 เชื่อมต่อ Wi-Fi แล้ว!");
  drawFace("happy");
}

void loop() {
  unsigned long now = millis();

  // อัปเดตสถานะจาก Bosi Backend ทุก 1.5 วินาที
  if (now - lastPoll > 1500 && WiFi.status() == WL_CONNECTED) {
    lastPoll = now;
    HTTPClient http;
    http.begin(BOSI_SERVER);
    int code = http.GET();
    if (code == 200) {
      StaticJsonDocument<256> doc;
      if (deserializeJson(doc, http.getString()) == DeserializationError::Ok) {
        String emo = doc["emotion"] | "idle";
        if (emo != currentEmotion) {
          currentEmotion = emo;
          drawFace(currentEmotion);
        }
      }
    }
    http.end();
  }

  // กะพริบตาอัตโนมัติในโหมดปกติ
  if (currentEmotion == "idle" && now - lastBlink > 4200) {
    lastBlink = now;
    drawFace("idle", true);
    delay(120);
    drawFace("idle", false);
  }
}
