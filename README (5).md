# EMG Ping-Pong: Real-Time Game Control Using Muscle Signals

**A ping-pong computer game that you control with your muscles.**

When a muscle contracts, it produces a small electrical signal called **EMG** (electromyography). In this project, we read this signal with sensors and use it to move the paddle in a ping-pong game. You tighten a muscle, and the paddle moves.

This was our final project for the **Vital Signals Laboratory** course at the University of Tehran. We tested the game with real EMG sensors during the course.

![Gameplay](docs/game.png)

## How it works

```
Muscle -> EMG sensor -> Arduino -> USB serial -> Python -> Paddle moves
```

1. **EMG sensors** pick up the signal from the player's muscles.
2. An **Arduino** turns the signal into numbers and sends them to the computer.
3. A **Python** program smooths the signal and finds how strongly each muscle is contracting.
4. The game moves the paddle. A stronger contraction moves it faster.

Each player uses two muscles: one moves the paddle up and the other moves it down.

### From signal to movement

A raw EMG signal is noisy and changes quickly, so it cannot control the game directly. The program processes it step by step:

| Step | What it does |
|---|---|
| Smoothing (EMA, exponential moving average) | Reduces fast changes, so the paddle moves more smoothly |
| Normalization | Uses the calibration values to turn the signal into a number between 0 and 1 |
| Dead zone | Ignores very small values, so the paddle does not move when the muscle is relaxed |
| UP minus DOWN | The difference between the two muscles sets the direction and speed of the paddle |

### Calibration

Every person's muscle signal is different. Before the game starts, the player relaxes for 5 seconds and then contracts each muscle for 5 seconds. The program uses this to learn the player's own minimum and maximum. It uses percentiles (5th and 95th) instead of the exact lowest and highest values, so a single noise spike does not spoil the calibration.

## The game

- **Single player** against the computer, or **two players** against each other
- **Three levels:** Easy, Medium and Hard. In Medium and Hard, the ball gets faster over time.
- **Live bars** that show how strongly each muscle is contracting
- **Summary page** at the end, with the score and plots of Player 1's two muscle channels

| Calibration | Summary |
|---|---|
| ![Calibration](docs/calibration.png) | ![Summary](docs/summary.png) |

*The screenshots are from the real program, running with a simulated EMG signal.*

## What we learned

- How to record EMG signals and why they are noisy
- How to smooth a biological signal in real time
- How to turn muscle activity into a control signal
- Why calibration is needed for each person
- How to connect an Arduino to a Python program with serial communication
- How to put hardware, signal processing and a game together in one working system

## Try it yourself

Install the libraries first:

```bash
pip install -r requirements.txt
```

### Without hardware

You can play with the keyboard. Use `W` to go up and `S` to go down.

```bash
python emg_pong_keyboard.py
```

### With EMG sensors

1. Connect the sensor outputs to the Arduino:

   | Arduino pin | Channel |
   |---|---|
   | A0 | Player 1, UP |
   | A1 | Player 1, DOWN |
   | A2 | Player 2, UP |
   | A3 | Player 2, DOWN |

   Connect each sensor's GND to the Arduino's GND, and its power pin to 5V or 3.3V, depending on the sensor.
2. Upload `arduino/emg_stream/emg_stream.ino` to the Arduino.
3. Write your Arduino's port in `SERIAL_PORT` at the top of `emg_pong.py` (for example `COM4`).
4. Run `python emg_pong.py` and follow the steps on the screen.

If the paddle moves in the wrong direction, swap the player's two channels and calibrate again.

Some text in the menu still says "Keyboard" because this game was built from the keyboard version. The paddles are controlled with EMG.

**Safety:** while the electrodes are on the body, use a laptop on battery, not connected to the power outlet. This is a student project, not a medical device.

### Keys

| Key | Action |
|---|---|
| `1` / `2` | One player / two players (EMG version) |
| `E` / `M` / `H` | Easy / Medium / Hard |
| `Enter` | Start |
| `R` | Restart |
| `C` | Calibrate again during the game (EMG version); close the summary page |
| `Q` | Finish the game |

## Files

| File | Description |
|---|---|
| `emg_pong.py` | The final game, controlled with EMG |
| `arduino/emg_stream/` | The Arduino code for the final game |
| `emg_pong_keyboard.py` | The keyboard version |
| `early_version/` | Our earlier two-channel game and its Arduino code |
| `docs/` | Screenshots |

**Built with:** Python, Pygame, Matplotlib, PySerial, Arduino

