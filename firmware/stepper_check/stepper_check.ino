#include <Arduino.h>
#include <esp_timer.h>
#include <freertos/semphr.h>

// ULN2003 inputs IN1 through IN4, in connector order.
constexpr uint8_t motorPins[] = {1, 2, 5, 6};
constexpr int coilCount = sizeof(motorPins) / sizeof(motorPins[0]);
constexpr uint8_t phaseMasks[] = {
  0b0001, 0b0011, 0b0010, 0b0110, 0b0100, 0b1100, 0b1000, 0b1001,
};
constexpr int phaseCount = sizeof(phaseMasks) / sizeof(phaseMasks[0]);
constexpr unsigned moveSteps = 512;
constexpr unsigned startDelayUs = 6000;
constexpr unsigned rampPerStepUs = 64;
constexpr unsigned fastRampPerStepUs = 16;
constexpr unsigned fastRampThresholdUs = 1500;
constexpr unsigned testRampPerStepUs = 2;
constexpr unsigned testRampThresholdUs = 500;
constexpr unsigned speedIncrementUs = 100;
constexpr unsigned minDelayUs = 100;
constexpr unsigned maxDelayUs = 20000;
constexpr unsigned defaultDelayUs = 600;

enum class DriveMode { HalfStep, TwoCoil, OneCoil };

unsigned cruiseDelayUs = defaultDelayUs;
unsigned stepDelayUs = startDelayUs;
unsigned stepsRemaining = 0;
int64_t nextStepAtUs = 0;
int64_t firstCruiseStepAtUs = 0;
int64_t lastCruiseStepAtUs = 0;
unsigned cruiseSteps = 0;
int direction = 0;
int phase = 0;
uint8_t activeCoils = 0;
bool continuous = false;
DriveMode driveMode = DriveMode::HalfStep;
StaticSemaphore_t stepReadyStorage;
SemaphoreHandle_t stepReady;
esp_timer_handle_t stepWakeTimer;

const char* directionName() {
  return direction > 0 ? "forward" : "reverse";
}

void writeCoils(uint8_t nextCoils) {
  const uint8_t released = activeCoils & ~nextCoils;
  const uint8_t activated = nextCoils & ~activeCoils;
  for (int coil = 0; coil < coilCount; ++coil) {
    if (released & (1 << coil)) {
      digitalWrite(motorPins[coil], LOW);
    }
  }
  for (int coil = 0; coil < coilCount; ++coil) {
    if (activated & (1 << coil)) {
      digitalWrite(motorPins[coil], HIGH);
    }
  }
  activeCoils = nextCoils;
}

void stopMotor() {
  writeCoils(0);
  direction = 0;
}

void startMove(int newDirection, bool runContinuously) {
  stopMotor();
  direction = newDirection;
  continuous = runContinuously;
  stepsRemaining = driveMode == DriveMode::HalfStep ? 2 * moveSteps : moveSteps;
  stepDelayUs = max(startDelayUs, cruiseDelayUs);
  cruiseSteps = 0;
  Serial.printf("Moving %s%s\n", directionName(), continuous ? " continuously" : "");
  writeCoils(phaseMasks[phase]);
  nextStepAtUs = esp_timer_get_time() + stepDelayUs;
}

void wakeMotorLoop(void*) {
  xSemaphoreGive(stepReady);
}

void serviceMotor() {
  if (direction == 0) {
    delay(1);
    return;
  }

  const int64_t waitUs = nextStepAtUs - esp_timer_get_time();
  if (waitUs > 0) {
    ESP_ERROR_CHECK(esp_timer_start_once(stepWakeTimer, waitUs));
    xSemaphoreTake(stepReady, portMAX_DELAY);
    return;
  }

  if (!continuous && --stepsRemaining == 0) {
    const char* completedDirection = directionName();
    stopMotor();
    Serial.printf("OK %s %u\n", completedDirection, moveSteps);
    return;
  }

  const unsigned brakingDelayUs = continuous ? 0 :
      startDelayUs - min(startDelayUs, (stepsRemaining - 1) * rampPerStepUs);
  unsigned ramp = rampPerStepUs;
  if (stepDelayUs <= fastRampThresholdUs) {
    ramp = stepDelayUs <= testRampThresholdUs ? testRampPerStepUs : fastRampPerStepUs;
  }
  const unsigned rampedDelayUs = stepDelayUs < cruiseDelayUs ?
      min(cruiseDelayUs, stepDelayUs + ramp) : max(cruiseDelayUs, stepDelayUs - ramp);
  stepDelayUs = max(brakingDelayUs, rampedDelayUs);
  const int advance = driveMode == DriveMode::HalfStep ? 1 : 2;
  phase = (phase + direction * advance + phaseCount) % phaseCount;
  writeCoils(phaseMasks[phase]);
  const int64_t steppedAtUs = esp_timer_get_time();
  // Keep the intended cadence while leaving time between steps after a late wakeup.
  nextStepAtUs = max(nextStepAtUs + stepDelayUs, steppedAtUs + stepDelayUs / 2);
  if (stepDelayUs == cruiseDelayUs) {
    if (cruiseSteps++ == 0) {
      firstCruiseStepAtUs = steppedAtUs;
    }
    lastCruiseStepAtUs = steppedAtUs;
  }
}

void checkLeds() {
  stopMotor();
  for (int input = 0; input < coilCount; ++input) {
    Serial.printf("IN%d\n", input + 1);
    digitalWrite(motorPins[input], HIGH);
    delay(1800);
    digitalWrite(motorPins[input], LOW);
    delay(600);
  }
  Serial.println("OK LEDs");
}

void printSpeed() {
  Serial.printf("Cruise delay: %u.%02u ms per step\n", cruiseDelayUs / 1000,
                (cruiseDelayUs % 1000) / 10);
}

void setSpeed(unsigned delayUs) {
  cruiseDelayUs = delayUs;
  cruiseSteps = 0;
  printSpeed();
}

void printDriveTiming() {
  if (cruiseSteps < 2) {
    Serial.println("Drive timing needs two steps at cruise speed");
    return;
  }
  const double averageUs = static_cast<double>(lastCruiseStepAtUs - firstCruiseStepAtUs) /
      (cruiseSteps - 1);
  Serial.printf("Mean drive interval: %.1f us over %u intervals\n", averageUs, cruiseSteps - 1);
}

void printDriveMode() {
  switch (driveMode) {
    case DriveMode::HalfStep:
      Serial.println("Half-step drive");
      break;
    case DriveMode::TwoCoil:
      Serial.println("Two-coil drive");
      break;
    case DriveMode::OneCoil:
      Serial.println("One-coil drive");
      break;
  }
}

void setDriveMode(DriveMode mode) {
  stopMotor();
  driveMode = mode;
  if (mode != DriveMode::HalfStep) {
    // Even phases use one coil and odd phases use two adjacent coils.
    phase = phase / 2 * 2 + (mode == DriveMode::TwoCoil ? 1 : 0);
  }
  printDriveMode();
}

void printHelp() {
  Serial.printf("ULN2003 IN1-IN4: GPIO %u, %u, %u, %u\n",
                motorPins[0], motorPins[1], motorPins[2], motorPins[3]);
  Serial.println("f/r = 512 full-step equivalents, F/R = continuous forward/reverse, s = stop");
  Serial.println("+/- = faster/slower by 0.10 ms, 1/2/3/6 = delay presets in ms");
  Serial.println("0 = 0.10 ms timing test, d = restore default speed, p = measure drive timing");
  Serial.println("h/t/w = stop and select half-step/two-coil/one-coil drive");
  Serial.println("l = check LEDs, ? = help");
  printDriveMode();
  printSpeed();
}

void setup() {
  for (uint8_t pin : motorPins) {
    pinMode(pin, OUTPUT);
    digitalWrite(pin, LOW);
  }
  stepReady = xSemaphoreCreateBinaryStatic(&stepReadyStorage);
  const esp_timer_create_args_t timerConfig = {
    .callback = wakeMotorLoop,
    .dispatch_method = ESP_TIMER_TASK,
    .name = "stepper",
  };
  ESP_ERROR_CHECK(esp_timer_create(&timerConfig, &stepWakeTimer));
  Serial.begin(115200);
  printHelp();
}

void loop() {
  const int command = Serial.read();
  switch (command) {
    case 'f':
    case 'F':
      startMove(1, command == 'F');
      break;
    case 'r':
    case 'R':
      startMove(-1, command == 'R');
      break;
    case 's':
      stopMotor();
      Serial.println("Stopped");
      break;
    case 'h':
      setDriveMode(DriveMode::HalfStep);
      break;
    case 't':
      setDriveMode(DriveMode::TwoCoil);
      break;
    case 'w':
      setDriveMode(DriveMode::OneCoil);
      break;
    case 'l':
      checkLeds();
      break;
    case '0':
      setSpeed(minDelayUs);
      break;
    case 'd':
      setSpeed(defaultDelayUs);
      break;
    case '1':
    case '2':
    case '3':
    case '6':
      setSpeed((command - '0') * 1000);
      break;
    case '+':
      setSpeed(max(minDelayUs, cruiseDelayUs - speedIncrementUs));
      break;
    case '-':
      setSpeed(min(maxDelayUs, cruiseDelayUs + speedIncrementUs));
      break;
    case 'p':
      printDriveTiming();
      break;
    case '?':
      printHelp();
      break;
    default:
      break;
  }
  serviceMotor();
}
