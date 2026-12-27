/* EMG Pong: Unified 4-Channel Stream (works for 1P & 2P)
   ------------------------------------------------------
   - Baud: 115200
   - Rate: ~250 Hz
   - Output (every line): "v0 v1 v2 v3\n"
     * v0 = A0 (Player 1 UP)
     * v1 = A1 (Player 1 DOWN)
     * v2 = A2 (Player 2 UP)   <-- ignored in 1P mode
     * v3 = A3 (Player 2 DOWN) <-- ignored in 1P mode

   Wiring (typical amplified EMG modules):
   - Sensor V+  -> 5V (or 3.3V if your module requires)
   - Sensor GND -> GND (all grounds common)
   - Sensor OUT -> A0/A1/A2/A3 respectively
*/

const int CH0 = A0; // P1 UP
const int CH1 = A1; // P1 DOWN
const int CH2 = A2; // P2 UP
const int CH3 = A3; // P2 DOWN

// Target ~250 Hz → 4000 microseconds
const unsigned long DT_US = 4000;

unsigned long next_ts = 0;

void setup() {
  Serial.begin(115200);
  // (Optional) Small settle time
  delay(50);
}

void loop() {
  const unsigned long now = micros();
  if ((long)(now - next_ts) >= 0) {
    next_ts = now + DT_US;

    // Read the 4 analog channels
    // (If you want a tiny bit of smoothing, you can average a couple reads here.)
    int v0 = analogRead(CH0);
    int v1 = analogRead(CH1);
    int v2 = analogRead(CH2);
    int v3 = analogRead(CH3);

    // Print as: "v0 v1 v2 v3\n"
    Serial.print(v0); Serial.print(' ');
    Serial.print(v1); Serial.print(' ');
    Serial.print(v2); Serial.print(' ');
    Serial.println(v3);
  }
}
