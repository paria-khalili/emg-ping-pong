import pygame
import random
import sys
import time
import os
from io import BytesIO
import matplotlib
matplotlib.use('Agg')  # Prevent backend conflicts with Pygame
import matplotlib.pyplot as plt

# === Added for Arduino/EMG ===
import serial
import math
# =============================

# === CONFIG ===
plt.style.use('dark_background')
WIDTH, HEIGHT = 800, 700
PADDLE_WIDTH, PADDLE_HEIGHT = 10, 80
BALL_SIZE = 15
WHITE, BLACK, GREEN, RED, CYAN, YELLOW = (255,255,255), (0,0,0), (0,200,0), (200,0,0), (0,255,255), (0,220,0)
FPS = 60

# ---- Serial / EMG I/O (from your EMG script) ----
SERIAL_PORT = 'COM4'     # <-- change to your Arduino port
BAUD_RATE   = 115200
USE_MEAN_COLS = False    # True → use mean columns if your Arduino sends 6/12 columns
EMA_ALPHA = 0.25         # smoothing for raw EMG

# Try to connect to Arduino
try:
    arduino = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=0.01)
    time.sleep(2)
    arduino.reset_input_buffer()
except Exception as e:
    print(f"Failed to connect to Arduino: {e}")
    arduino = None  # game still runs; values will default

# Calibration state (now 4 channels for 2P)
calibration = {
    'ch0_min': 200, 'ch0_max': 800,
    'ch1_min': 200, 'ch1_max': 800,
    'ch2_min': 200, 'ch2_max': 800,
    'ch3_min': 200, 'ch3_max': 800
}
# EMA state for up to 4 channels
ema_ch = [0.0, 0.0, 0.0, 0.0]

# === INIT ===
pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.DOUBLEBUF)
pygame.display.set_caption("EMG Pong Final (Keyboard Version)")
clock = pygame.time.Clock()
font = pygame.font.SysFont("Courier New", 24)
font_large = pygame.font.SysFont("Courier New", 28, bold=True)
glow_surface = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
glow_surface.fill((0, 255, 0, 10))
progress_data = []

# === CHARTS (unchanged visuals) ===
def render_progress_charts():
    if len(progress_data) < 2:
        return None, None

    times = [t for t, *_ in progress_data]
    emg1s = [e1 for _, _, _, e1, _, _ in progress_data]  # we keep plotting P1's two bars
    emg2s = [e2 for _, _, _, _, e2, _ in progress_data]

    def make_chart(data, title, color):
        fig, ax = plt.subplots(figsize=(5, 1.5), dpi=100)
        ax.plot(times, data, color=color, linewidth=1.5)
        ax.set_title(title, fontsize=10, pad=4)
        ax.set_xlabel("Time (s)", fontsize=8)
        ax.set_ylabel("EMG", fontsize=8)
        ax.tick_params(labelsize=7)
        fig.tight_layout(pad=0.5)
        buffer = BytesIO()
        plt.savefig(buffer, format='PNG', bbox_inches='tight', pad_inches=0.1)
        plt.close(fig)
        buffer.seek(0)
        image = pygame.image.load(buffer).convert_alpha()
        image = pygame.transform.smoothscale(image, (500, 120))
        return image

    chart1 = make_chart(emg1s, "Player 1 Muscle Activation", "green")
    chart2 = make_chart(emg2s, "Player 2 Muscle Activation", "red")
    return chart1, chart2

# === TEXT (unchanged) ===
def draw_text_center(text, y, highlight=False):
    color = YELLOW if highlight else WHITE
    surface = font.render(text, True, color)
    rect = surface.get_rect(center=(WIDTH//2, y))
    screen.blit(surface, rect)

# === EMG helpers (from your EMG script) ===
def percentile_simple(values, p):
    """Approximate percentile without numpy."""
    if not values:
        return None
    vals = sorted(values)
    k = (len(vals) - 1) * (p / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return float(vals[int(k)])
    return vals[f] * (c - k) + vals[c] * (k - f)

def read_multi_from_serial(expected_channels):
    """
    Read 2 or 4 channels.
    Supports:
      - 2/4 columns: ch0 ch1 [ch2 ch3]
      - 6/12 columns: v0 m0 i0 v1 m1 i1 [v2 m2 i2 v3 m3 i3]
    Returns a tuple with length == expected_channels (or 512 defaults).
    """
    if not arduino:
        return tuple([512.0] * expected_channels)

    vals = None
    for _ in range(200):
        if arduino.in_waiting == 0:
            break
        try:
            line = arduino.readline().decode('ascii', errors='ignore').strip()
        except Exception:
            break
        if not line:
            continue
        parts = line.replace(',', ' ').split()
        try:
            nums = [float(p) for p in parts]
        except:
            continue

        n = expected_channels
        # 12/6-column formats (means or raw per triplet)
        if len(nums) >= 3*n:
            if USE_MEAN_COLS:
                vals = [nums[3*k + 1] for k in range(n)]  # mean columns
            else:
                vals = [nums[3*k + 0] for k in range(n)]  # raw v0,v1,...
        # Simple 2/4-column format
        elif len(nums) >= n:
            vals = nums[:n]

        if vals is not None:
            break

    if vals is None:
        vals = [512.0] * expected_channels
    return tuple(vals)

def normalize(value, min_val, max_val):
    if max_val <= min_val:
        return 0.0
    y = (value - min_val) / (max_val - min_val)
    y = 0.0 if y < 0 else 1.0 if y > 1 else y
    if y < 0.05:  # small dead-zone
        return 0.0
    if y > 0.95:
        return 1.0
    return y

def _calibrate_two_channels(ch_up_idx, ch_down_idx):
    """
    Calibrate a pair of channels (UP/DOWN). UI text/style matches your original.
    Sequence: relax → contract UP → contract DOWN.
    """
    # Relax
    screen.fill(BLACK)
    draw_text_center("Calibration", 150, True)
    draw_text_center("Relax both muscles (5 s)...", 200, False)
    pygame.display.flip()
    t0 = time.time()
    rel_up, rel_dn = [], []
    while time.time() - t0 < 5.0:
        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); sys.exit()
        vals = read_multi_from_serial(4)  # safe even if only 2 present; extra ignored
        v_up, v_dn = vals[ch_up_idx], vals[ch_down_idx]
        rel_up.append(v_up); rel_dn.append(v_dn)
        time.sleep(0.03)
    ch_min_up = percentile_simple(rel_up, 5) or 200
    ch_min_dn = percentile_simple(rel_dn, 5) or 200

    # UP max
    screen.fill(BLACK)
    draw_text_center("Calibration", 150, True)
    draw_text_center("CONTRACT CH0/CH2 (UP) – 5 s", 200, False)
    pygame.display.flip()
    t1 = time.time()
    up_up = []
    while time.time() - t1 < 5.0:
        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); sys.exit()
        vals = read_multi_from_serial(4)
        up_up.append(vals[ch_up_idx])
        time.sleep(0.03)
    ch_max_up = percentile_simple(up_up, 95) or (ch_min_up + 300)
    if ch_max_up <= ch_min_up: ch_max_up = ch_min_up + 1

    # DOWN max
    screen.fill(BLACK)
    draw_text_center("Calibration", 150, True)
    draw_text_center("CONTRACT CH1/CH3 (DOWN) – 5 s", 200, False)
    pygame.display.flip()
    t2 = time.time()
    up_dn = []
    while time.time() - t2 < 5.0:
        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); sys.exit()
        vals = read_multi_from_serial(4)
        up_dn.append(vals[ch_down_idx])
        time.sleep(0.03)
    ch_max_dn = percentile_simple(up_dn, 95) or (ch_min_dn + 300)
    if ch_max_dn <= ch_min_dn: ch_max_dn = ch_min_dn + 1

    # Store
    if ch_up_idx == 0:
        calibration['ch0_min'], calibration['ch0_max'] = float(ch_min_up), float(ch_max_up)
        calibration['ch1_min'], calibration['ch1_max'] = float(ch_min_dn), float(ch_max_dn)
        ema_ch[0], ema_ch[1] = calibration['ch0_min'], calibration['ch1_min']
    else:
        calibration['ch2_min'], calibration['ch2_max'] = float(ch_min_up), float(ch_max_up)
        calibration['ch3_min'], calibration['ch3_max'] = float(ch_min_dn), float(ch_max_dn)
        ema_ch[2], ema_ch[3] = calibration['ch2_min'], calibration['ch3_min']

    # Summary + wait for key
    screen.fill(BLACK)
    lines = [
        "Calibration complete",
        f"UP  MIN≈{ch_min_up:.1f}  MAX≈{ch_max_up:.1f}",
        f"DOWN MIN≈{ch_min_dn:.1f}  MAX≈{ch_max_dn:.1f}",
        "Press any key to start..."
    ]
    y = HEIGHT//2 - 40
    for txt in lines:
        s = font.render(txt, True, CYAN)
        screen.blit(s, s.get_rect(center=(WIDTH//2, y))); y += 30
    pygame.display.flip()
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); sys.exit()
            if e.type == pygame.KEYDOWN: return
        time.sleep(0.04)

def calibrate_for_mode():
    """Run calibration for the current mode: once for 1P, twice for 2P."""
    _calibrate_two_channels(0, 1)                 # Player 1 (CH0/CH1)
    if game_mode == "2P":
        _calibrate_two_channels(2, 3)             # Player 2 (CH2/CH3)

# === MENU (same visuals; Two Player restored) ===
def select_menu():
    # Auto-highlight Single Player from the start (unchanged visuals)
    selected_mode, selected_difficulty = 1, None

    while True:
        screen.fill(BLACK)
        draw_text_center("EMG Pong – Keyboard Simulation", 60)
        draw_text_center("Select Game Mode:", 110)
        draw_text_center("1 - Single Player (You vs AI)", 140, selected_mode == 1)
        draw_text_center("2 - Two Player (Keyboard vs Keyboard)", 170, selected_mode == 2)  # text kept as-is

        draw_text_center("Select Difficulty:", 240)
        draw_text_center("E - Easy",   270, selected_difficulty == 1)
        draw_text_center("M - Medium", 300, selected_difficulty == 2)
        draw_text_center("H - Hard",   330, selected_difficulty == 3)

        # Green prompt appears as soon as a difficulty is chosen (as you wanted)
        if selected_difficulty:
            draw_text_center("Press ENTER to Start", 400, True)

        screen.blit(glow_surface, (0, 0))
        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_1:
                    selected_mode = 1
                elif event.key == pygame.K_2:
                    selected_mode = 2
                elif event.key == pygame.K_e:
                    selected_difficulty = 1
                elif event.key == pygame.K_m:
                    selected_difficulty = 2
                elif event.key == pygame.K_h:
                    selected_difficulty = 3
                elif event.key == pygame.K_RETURN and selected_difficulty:
                    mode = "2P" if selected_mode == 2 else "1P"
                    return mode, {1: "easy", 2: "medium", 3: "hard"}[selected_difficulty]

# === SUMMARY (unchanged visuals) ===
def show_summary_screen(duration):
    chart1, chart2 = render_progress_charts()
    while True:
        screen.fill(BLACK)
        draw_text_center(" Game Summary ", 80, True)
        draw_text_center(f"Game Mode: {'Single Player' if game_mode == '1P' else 'Two Player'}", 140)
        draw_text_center(f"Difficulty: {difficulty.capitalize()}", 180)
        draw_text_center(f"Duration: {duration} seconds", 220)
        draw_text_center(f"Player 1 Score: {score_left}", 260)
        draw_text_center(f"Player 2 Score: {score_right}", 300)
        if score_left > score_right:
            draw_text_center("Winner: Player 1 :D", 340, True)
        elif score_right > score_left:
            draw_text_center("Winner: Player 2 :D", 340, True)
        else:
            draw_text_center("It's a draw!", 340, True)
        draw_text_center("Press C to close the game", 370, True)
        if chart1: screen.blit(chart1, chart1.get_rect(center=(WIDTH//2, HEIGHT - 210)))
        if chart2: screen.blit(chart2, chart2.get_rect(center=(WIDTH//2, HEIGHT - 80)))
        screen.blit(glow_surface, (0, 0))
        pygame.display.flip()
        for event in pygame.event.get():
            if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_c):
                return

# === INITIAL SETUP ===
game_mode, difficulty = select_menu()
angle_range = 6 if difficulty == "hard" else 3
base_ball_speed = 4
base_ai_speed = {"easy": 2, "medium": 3, "hard": 4}[difficulty]
speed_interval = 0 if difficulty == "easy" else 5
speed_scale = {"easy": 0, "medium": 0.5, "hard": 1}[difficulty]
max_ball_speed = 12
max_ai_speed = 7

paddle_left = pygame.Rect(30, HEIGHT//2 - PADDLE_HEIGHT//2, PADDLE_WIDTH, PADDLE_HEIGHT)
paddle_right = pygame.Rect(WIDTH - 40, HEIGHT//2 - PADDLE_HEIGHT//2, PADDLE_WIDTH, PADDLE_HEIGHT)
ball = pygame.Rect(WIDTH//2, HEIGHT//2, BALL_SIZE, BALL_SIZE)
ball_dir_x = 1 if random.choice([True, False]) else -1
ball_dy = random.randint(-angle_range, angle_range) or 1
score_left = score_right = 0
start_time = time.time()

# === GAME FUNCTIONS (unchanged visuals) ===
def get_current_speed(t):
    steps = t // speed_interval if speed_interval else 0
    return min(max_ball_speed, base_ball_speed + steps * speed_scale), min(max_ai_speed, base_ai_speed + steps * speed_scale)

def get_sharp_angle(): return random.choice([-7, -5, -3, 3, 5, 7])
def reset_ball():
    global ball_dir_x, ball_dy
    ball.center = (WIDTH//2, HEIGHT//2)
    ball_dir_x = 1 if random.choice([True, False]) else -1
    ball_dy = random.randint(-angle_range, angle_range) or 1

def draw(emg1=0.5, emg2=0.5, t=0):
    screen.fill(BLACK)
    screen.blit(font.render(f"{score_left} : {score_right}", True, WHITE), (WIDTH//2 - 20, 30))
    timer = font.render(f"Time: {t//60:02}:{t%60:02}", True, CYAN)
    screen.blit(timer, (WIDTH//2 - timer.get_width()//2, 75))
    ball_speed, _ = get_current_speed(t)
    spd = font_large.render(f"Ball Speed: {round(ball_speed, 1)}", True, YELLOW)
    screen.blit(spd, spd.get_rect(center=(WIDTH//2, 120)))
    pygame.draw.rect(screen, WHITE, paddle_left)
    pygame.draw.rect(screen, WHITE, paddle_right)
    pygame.draw.ellipse(screen, WHITE, ball)
    pygame.draw.rect(screen, WHITE, (50, HEIGHT - 40, 200, 15), 2)
    pygame.draw.rect(screen, GREEN, (50, HEIGHT - 40, int(emg1 * 200), 15))
    pygame.draw.rect(screen, WHITE, (50, HEIGHT - 65, 200, 15), 2)
    pygame.draw.rect(screen, RED, (50, HEIGHT - 65, int(emg2 * 200), 15))
    screen.blit(font.render("[Q] Quit   [R] Restart", True, CYAN), (WIDTH - 350, HEIGHT - 40))
    screen.blit(glow_surface, (0, 0))

def move_ai(t):
    _, ai_speed = get_current_speed(t)
    if ball.centery > paddle_right.centery + 10: paddle_right.y += ai_speed
    elif ball.centery < paddle_right.centery - 10: paddle_right.y -= ai_speed

def update_ball(t):
    global ball_dir_x, ball_dy, score_left, score_right
    ball_speed, _ = get_current_speed(t)
    ball.x += ball_dir_x * ball_speed
    ball.y += ball_dy
    if ball.top <= 0 or ball.bottom >= HEIGHT: ball_dy = -ball_dy
    if ball.colliderect(paddle_left): ball.left = paddle_left.right; ball_dir_x = 1; ball_dy = get_sharp_angle()
    elif ball.colliderect(paddle_right): ball.right = paddle_right.left; ball_dir_x = -1; ball_dy = get_sharp_angle()
    if ball.left <= 0: score_right += 1; reset_ball()
    elif ball.right >= WIDTH: score_left += 1; reset_ball()

# === CALIBRATE BEFORE PLAY (per mode) ===
calibrate_for_mode()

# === MAIN LOOP ===
running = True
while running:
    clock.tick(FPS)
    t = int(time.time() - start_time)

    for event in pygame.event.get():
        if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_q):
            running = False
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_r:
            score_left = score_right = 0
            reset_ball()
            start_time = time.time()
            progress_data.clear()
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_c:
            calibrate_for_mode()

    # EMG READ: expect 4 channels for 2P, else 2
    expected = 4 if game_mode == "2P" else 2
    vals = read_multi_from_serial(expected)

    # Update EMA for available channels
    for i in range(expected):
        ema_ch[i] = EMA_ALPHA * vals[i] + (1 - EMA_ALPHA) * ema_ch[i]

    # Player 1 (left paddle)
    p1_up   = normalize(ema_ch[0], calibration['ch0_min'], calibration['ch0_max'])
    p1_down = normalize(ema_ch[1], calibration['ch1_min'], calibration['ch1_max'])
    paddle_left.y += int((p1_up - p1_down) * 20)

    # Player 2 (right paddle) — EMG only in 2P, otherwise AI
    if game_mode == "2P" and expected >= 4:
        p2_up   = normalize(ema_ch[2], calibration['ch2_min'], calibration['ch2_max'])
        p2_down = normalize(ema_ch[3], calibration['ch3_min'], calibration['ch3_max'])
        paddle_right.y += int((p2_up - p2_down) * 20)
    else:
        move_ai(t)

    paddle_left.clamp_ip(screen.get_rect())
    paddle_right.clamp_ip(screen.get_rect())

    update_ball(t)
    draw(p1_up, p1_down, t)  # keep UI bars for Player 1 (visuals unchanged)
    ball_speed, _ = get_current_speed(t)
    progress_data.append((t, score_left, score_right, p1_up, p1_down, ball_speed))
    pygame.display.flip()

# === GAME END ===
show_summary_screen(int(time.time() - start_time))
pygame.quit()
