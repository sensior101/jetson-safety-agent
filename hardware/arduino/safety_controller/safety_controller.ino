// Safety controller: sensors, fan, LED, buzzer, and 15 cm emergency stop.
// Wiring: hardware/README.md   Serial protocol: docs/interface.md

const int PIN_TRIG = 7, PIN_ECHO = 8;
const int PIN_FAN_A = 5, PIN_FAN_B = 6;
const int PIN_BUZZER = 4;
const int PIN_RED = 9, PIN_YELLOW = 10, PIN_GREEN = 12;
const int PIN_LIGHT = A0, PIN_PIR = A1;

const float STOP_CM = 15.0;
const float CLEAR_CM = 20.0;  // above STOP_CM so the light does not flicker at 15 cm
// Passive buzzer: needs a tone, a steady HIGH only clicks.
const int BUZZER_HZ = 2000;
const bool BUZZER_ON = true;

// Starts stopped, so a reboot never restarts the fan without approval.
bool stopped = true;
int nearCount = 0;
float distanceCm = -1;  // -1: no echo
char line[24];
byte lineLen = 0;
bool lineTooLong = false;
unsigned long lastPing = 0, lastReport = 0;

// Speed-ups ramp in loop(): a jump to 50% browns out the shared 5V and reboots the Uno.
// Slowing down (and the emergency stop) is immediate.
int fanTarget = 0, fanNow = 0;
unsigned long lastRamp = 0;

void setFan(int percent) {
  fanTarget = map(constrain(percent, 0, 100), 0, 100, 0, 255);
  if (fanTarget < fanNow) {
    fanNow = fanTarget;
    analogWrite(PIN_FAN_A, fanNow);
  }
}

void rampFan() {  // about 2.5 s from 0 to full: the fan-only test ramped this slowly to 100% without a reboot
  if (fanNow < fanTarget && millis() - lastRamp >= 50) {
    lastRamp = millis();
    fanNow = min(fanNow + 5, fanTarget);
    analogWrite(PIN_FAN_A, fanNow);
  }
}

void setAlert(char level) {  // 'g', 'y', 'r'
  digitalWrite(PIN_GREEN, level == 'g');
  digitalWrite(PIN_YELLOW, level == 'y');
  digitalWrite(PIN_RED, level == 'r');
  // tone() uses Timer2 (PWM on D3/D11 only), so the fan PWM on D5 is unaffected.
  if (level == 'r' && BUZZER_ON) tone(PIN_BUZZER, BUZZER_HZ);
  else noTone(PIN_BUZZER);
}

float readDistance() {
  analogWrite(PIN_FAN_A, 0);  // fan PWM noise made the echo read ~9 cm; pause it for the few ms of a ping
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);
  unsigned long us = pulseIn(PIN_ECHO, HIGH, 25000);
  analogWrite(PIN_FAN_A, fanNow);
  return us == 0 ? -1 : us / 58.0;
}

void handleLine() {
  if (strcmp(line, "RESET") == 0) {
    // No echo also blocks the reset: an unplugged sensor must not pass as safe.
    if (stopped && distanceCm > CLEAR_CM) {
      stopped = false;
      setAlert('g');  // the fan stays off until the next FAN command
    }
  } else if (stopped) {
    return;
  } else if (strncmp(line, "FAN:", 4) == 0) {
    setFan(atoi(line + 4));
  } else if (strcmp(line, "ALERT:green") == 0) {
    setAlert('g');
  } else if (strcmp(line, "ALERT:yellow") == 0) {
    setAlert('y');
  } else if (strcmp(line, "ALERT:red") == 0) {
    setAlert('r');
  }
}

void readSerial() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n') {
      line[lineLen] = '\0';
      if (!lineTooLong) handleLine();
      lineLen = 0;
      lineTooLong = false;
    } else if (c != '\r') {
      if (lineLen < sizeof(line) - 1) line[lineLen++] = c;
      else lineTooLong = true;
    }
  }
}

void report() {
  Serial.print("D:");
  Serial.print(distanceCm, 1);
  Serial.print(",L:");
  Serial.print(analogRead(PIN_LIGHT));
  Serial.print(",P:");
  Serial.print(digitalRead(PIN_PIR));
  Serial.print(",S:");
  Serial.println(stopped ? 1 : 0);
}

void setup() {
  const int outputs[] = {PIN_TRIG, PIN_FAN_A, PIN_FAN_B, PIN_BUZZER, PIN_RED,
                         PIN_YELLOW, PIN_GREEN};
  for (int pin : outputs) pinMode(pin, OUTPUT);
  pinMode(PIN_ECHO, INPUT);
  pinMode(PIN_PIR, INPUT);
  digitalWrite(PIN_FAN_B, LOW);
  setFan(0);
  setAlert('y');  // waiting for the first RESET
  Serial.begin(115200);
}

void loop() {
  if (millis() - lastPing >= 60) {
    lastPing = millis();
    distanceCm = readDistance();
    // two near pings in a row (+60 ms): fan motor noise made single false 9 cm readings
    nearCount = (distanceCm > 0 && distanceCm <= STOP_CM) ? nearCount + 1 : 0;
    if (nearCount >= 2) {
      stopped = true;
      setFan(0);
      setAlert('r');
    } else if (stopped && distanceCm > CLEAR_CM) {
      setAlert('y');  // clear, but still stopped until RESET
    }
  }
  readSerial();
  rampFan();
  if (millis() - lastReport >= 100) {
    lastReport = millis();
    report();
  }
}
