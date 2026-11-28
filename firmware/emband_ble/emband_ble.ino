#include <Arduino.h>
#include <BLE.h>
#include <atomic>

constexpr uint8_t pulsePin = 1;
constexpr uint8_t buttonPin = 6;
constexpr uint8_t pairingButtonPin = 0;  // Built-in BOOT button, used only after boot.
constexpr uint8_t indicatorPin = 4;
constexpr uint32_t sampleIntervalMs = 10;
constexpr uint32_t debounceMs = 25;
constexpr uint32_t announceIntervalMs = 2000;
constexpr uint32_t pairingHoldMs = 700;
constexpr size_t batchSize = 5;
constexpr uint16_t noPeer = UINT16_MAX;
constexpr char usbIdentity[] = "EMPATH EMBAND 1\n";
constexpr char usbButton[] = "BUTTON PRESS\n";
constexpr uint8_t wirelessIdentity[] = {3, 1};
constexpr uint8_t wirelessButton[] = {2};

const BLEUUID serviceUuid("4b8787d2-192b-4ee0-8644-df38a36a6800");
const BLEUUID notifyUuid("4b8787d2-192b-4ee0-8644-df38a36a6801");
const BLEUUID controlUuid("4b8787d2-192b-4ee0-8644-df38a36a6802");

BLECharacteristic notifications;
BLEServer server;
std::atomic<bool> restartAdvertising{false};
std::atomic<uint16_t> wirelessProbe{noPeer};
uint16_t streamingPeer = noPeer;
uint32_t pairingPasskey;
bool bluetoothReady = false;
bool advertisingEnabled = false;
uint8_t batch[1 + 2 * batchSize] = {1};
size_t samplesInBatch = 0;

bool usbIdentityPending = true;
bool usbPinPending = false;
uint8_t usbPresses = 0;
uint32_t lastSampleAt;
uint32_t lastAnnouncedAt;
uint32_t buttonChangedAt;
uint32_t pairingButtonChangedAt;
bool rawPressed;
bool stablePressed;
bool pairingButtonPressed = false;
bool pairingButtonHandled = false;

bool writeUsbLine(const char *line, size_t length) {
  return Serial.availableForWrite() >= static_cast<int>(length) &&
         Serial.write(reinterpret_cast<const uint8_t *>(line), length) == length;
}

void startBluetooth() {
  if (!BLE.begin("EMband")) {
    return;
  }
  BLESecurity security = BLE.getSecurity();
  pairingPasskey = BLESecurity::generateRandomPassKey();
  security.setStaticPassKey(pairingPasskey);
  security.setIOCapability(BLEIOCapability::DisplayOnly);
  security.setAuthenticationMode(true, true, true);  // Bonding, MITM, Secure Connections.

  server = BLE.createServer();
  if (!server) {
    return;
  }
  BLEService service = server.createService(serviceUuid);
  if (!service) {
    return;
  }
  notifications = service.createCharacteristic(notifyUuid, BLEProperty::Notify, BLEPermission::None);
  BLECharacteristic control = service.createCharacteristic(
      controlUuid, BLEProperty::Read | BLEProperty::Write, BLEPermission::ReadWriteAuthenticated);
  if (!notifications || !control) {
    return;
  }
  control.onRead([](BLECharacteristic &characteristic, const BLEConnInfo &) {
    // An authenticated read lets macOS pair before the streaming probe.
    characteristic.setValue(uint8_t{1});
  });

  control.onWrite([](BLECharacteristic &characteristic, const BLEConnInfo &peer) {
    size_t length;
    const uint8_t *value = characteristic.getValue(&length);
    if (value && length == 1 && value[0] == '?' && peer.isEncrypted() && peer.isAuthenticated()) {
      wirelessProbe.store(peer.getHandle());
    }
  });
  server.onDisconnect([](BLEServer, const BLEConnInfo &, uint8_t) {
    restartAdvertising.store(true);
  });
  if (server.start()) {
    BLEAdvertising advertising = BLE.getAdvertising();
    advertising.addServiceUUID(serviceUuid);
    advertising.setScanResponse(true);
    bluetoothReady = true;
    if (!security.getBondedDevices().empty()) {
      advertisingEnabled = static_cast<bool>(advertising.start());
    }
  }
}

bool canNotifyPeer(uint16_t handle) {
  const BLEConnInfo peer = server.getConnInfo(handle);
  return peer.isEncrypted() && peer.isAuthenticated() && notifications.isSubscribed(handle);
}

void serviceConnections(uint32_t now) {
  if (restartAdvertising.exchange(false)) {
    wirelessProbe.store(noPeer);
    streamingPeer = noPeer;
    samplesInBatch = 0;
    BLE.startAdvertising();
  }
  const uint16_t probePeer = wirelessProbe.exchange(noPeer);
  if (probePeer != noPeer && canNotifyPeer(probePeer) &&
      notifications.notify(probePeer, wirelessIdentity, sizeof(wirelessIdentity))) {
    streamingPeer = probePeer;
  }

  const int command = Serial.read();
  usbIdentityPending |= command == '?' || now - lastAnnouncedAt >= announceIntervalMs;
  usbPinPending |= bluetoothReady && command == 'P';
  if (usbIdentityPending && writeUsbLine(usbIdentity, sizeof(usbIdentity) - 1)) {
    usbIdentityPending = false;
    lastAnnouncedAt = now;
  }
  if (usbPinPending) {
    char line[19];
    const size_t length = snprintf(line, sizeof(line), "BLE PIN %06lu\n", static_cast<unsigned long>(pairingPasskey));
    if (writeUsbLine(line, length)) {
      usbPinPending = false;
      if (!advertisingEnabled) {
        advertisingEnabled = static_cast<bool>(BLE.startAdvertising());
      }
    }
  }
  if (usbPresses && writeUsbLine(usbButton, sizeof(usbButton) - 1)) {
    --usbPresses;
  }
}

void updatePairingButton(uint32_t now) {
  const bool pressed = digitalRead(pairingButtonPin) == LOW;
  if (pressed != pairingButtonPressed) {
    pairingButtonPressed = pressed;
    pairingButtonChangedAt = now;
  }
  const uint32_t heldMs = now - pairingButtonChangedAt;
  if (!pressed && heldMs >= debounceMs) {
    pairingButtonHandled = false;
  }
  if (bluetoothReady && pressed && !pairingButtonHandled && heldMs >= pairingHoldMs) {
    pairingButtonHandled = true;
    usbPinPending = true;
  }
}

void updateButton(uint32_t now) {
  const bool pressed = digitalRead(buttonPin) == LOW;
  if (pressed != rawPressed) {
    rawPressed = pressed;
    buttonChangedAt = now;
  }
  if (pressed == stablePressed || now - buttonChangedAt < debounceMs) {
    return;
  }
  stablePressed = pressed;
  digitalWrite(indicatorPin, pressed ? HIGH : LOW);
  if (pressed) {
    if (usbPresses < UINT8_MAX) {
      ++usbPresses;
    }
    if (streamingPeer != noPeer && canNotifyPeer(streamingPeer)) {
      notifications.notify(streamingPeer, wirelessButton, sizeof(wirelessButton));
    }
  }
}

void sendSample(unsigned int reading) {
  char line[6];
  const size_t length = snprintf(line, sizeof(line), "%u\n", reading);
  writeUsbLine(line, length);
  if (streamingPeer == noPeer) {
    return;
  }
  const size_t offset = 1 + samplesInBatch * 2;
  batch[offset] = static_cast<uint8_t>(reading);
  batch[offset + 1] = static_cast<uint8_t>(reading >> 8);
  if (++samplesInBatch == batchSize) {
    if (canNotifyPeer(streamingPeer)) {
      notifications.notify(streamingPeer, batch, sizeof(batch));
    } else {
      streamingPeer = noPeer;
    }
    samplesInBatch = 0;
  }
}

void setup() {
  Serial.begin(115200);
#if ARDUINO_USB_CDC_ON_BOOT
  Serial.setTxTimeoutMs(0);
#endif
  analogReadResolution(12);
  analogSetPinAttenuation(pulsePin, ADC_11db);
  pinMode(buttonPin, INPUT_PULLUP);
  pinMode(pairingButtonPin, INPUT_PULLUP);
  pinMode(indicatorPin, OUTPUT);
  stablePressed = rawPressed = digitalRead(buttonPin) == LOW;
  digitalWrite(indicatorPin, stablePressed ? HIGH : LOW);
  startBluetooth();
  lastSampleAt = buttonChangedAt = pairingButtonChangedAt = millis();
}

void loop() {
  const uint32_t now = millis();
  updatePairingButton(now);
  serviceConnections(now);
  updateButton(now);
  if (now - lastSampleAt >= sampleIntervalMs) {
    lastSampleAt = now;
    sendSample(analogRead(pulsePin));
  }
  delay(1);
}
