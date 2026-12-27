/*
  EMG Pong – Arduino Code with Noise Filtering and Instructions
  -------------------------------------------------------------

  What it does:
  - Reads two EMG signals on pins A0 and A1
  - Smooths them using a moving average filter (10 samples)
  - Sends filtered data via Serial in format: "val1,val2\n"

  🛠 How to Use:
  1. Connect EMG Sensor 1 output to A0
  2. Connect EMG Sensor 2 output to A1
  3. Connect both sensors to GND and 3.3V or 5V (based on your board/sensor)
  4. Upload this code to Arduino
  5. In your Python game, set the correct serial port (e.g., 'COM3')
  6. Run the game — it will automatically read your EMG signals

  Output Example:
  512,508
  509,503
  (Updates ~50 times/second)

  Sampling rate: 50 Hz (20 ms delay)
*/

const int EMG_PIN_1 = A0;
const int EMG_PIN_2 = A1;
const int SAMPLE_DELAY_MS = 20;
const int WINDOW_SIZE = 10;  // Number of samples for smoothing

int buffer1[WINDOW_SIZE];
int buffer2[WINDOW_SIZE];
int index = 0;

void setup() {
  Serial.begin(9600);  // Must match Python game's baud rate
  // Initialize buffers
  for (int i = 0; i < WINDOW_SIZE; i++) {
    buffer1[i] = 0;
    buffer2[i] = 0;
  }
}

void loop() {
  int raw1 = analogRead(EMG_PIN_1);  // Read EMG 1
  int raw2 = analogRead(EMG_PIN_2);  // Read EMG 2

  // Store readings in circular buffer
  buffer1[index] = raw1;
  buffer2[index] = raw2;
  index = (index + 1) % WINDOW_SIZE;

  // Calculate moving averages
  long sum1 = 0, sum2 = 0;
  for (int i = 0; i < WINDOW_SIZE; i++) {
    sum1 += buffer1[i];
    sum2 += buffer2[i];
  }

  int smooth1 = sum1 / WINDOW_SIZE;
  int smooth2 = sum2 / WINDOW_SIZE;

  // Send to Serial as: "value1,value2\n"
  Serial.print(smooth1);
  Serial.print(",");
  Serial.println(smooth2);

  delay(SAMPLE_DELAY_MS);
}
