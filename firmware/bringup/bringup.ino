#if defined(ARDUINO_ARCH_ESP32)
auto &console = Serial0;
#else
auto &console = Serial;
#endif

#if defined(CONFIG_IDF_TARGET_ESP32)
constexpr uint8_t ledPin = 2;
#elif defined(ARDUINO_ARCH_ESP32)
constexpr uint8_t ledPin = 4;
#else
constexpr uint8_t ledPin = LED_BUILTIN;
#endif

void setup() {
  pinMode(ledPin, OUTPUT);
  digitalWrite(ledPin, LOW);
  console.begin(115200);
  console.println("WTH READY");
}

void loop() {
  switch (console.read()) {
    case '?':
      console.println("WTH PONG");
      break;
    case '1':
      digitalWrite(ledPin, HIGH);
      console.println("WTH LED ON");
      break;
    case '0':
      digitalWrite(ledPin, LOW);
      console.println("WTH LED OFF");
      break;
  }
  delay(1);
}
