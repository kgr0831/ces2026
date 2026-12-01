// ALL_OFF_ONLY: preparation example for Arduino Uno Rev3 / ATmega328P.
// This is NOT printer firmware. No actuator is intentionally activated.
// Disconnect the 12 V supply and all actuator modules during upload.
// Confirm the actual board, wiring and reset behavior before power tests.
#include <Arduino.h>
const uint8_t OUTPUT_PINS[] = {2,3,4,5,6,7,8,9,10,11,A2,A3};
void setup() {
  for (uint8_t pin : OUTPUT_PINS) {
    digitalWrite(pin, LOW);
    pinMode(pin, OUTPUT);
  }
  Serial.begin(115200);
  Serial.println(F("ALL_OFF_ONLY"));
}
void loop() {
  // Keep all configured outputs LOW. No commands or motion are supported.
}
