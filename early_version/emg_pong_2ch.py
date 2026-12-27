import pygame
import random
import sys
import time
import serial
from io import BytesIO
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# === CONFIG ===
plt.style.use('dark_background')
WIDTH, HEIGHT = 800, 700
PADDLE_WIDTH, PADDLE_HEIGHT = 10, 80
BALL_SIZE = 15
WHITE, BLACK, GREEN, RED, CYAN, YELLOW = (255,255,255), (0,0,0), (0,200,0), (200,0,0), (0,255,255), (0,220,0)
FPS = 60

# === SERIAL INIT ===
SERIAL_PORT = 'COM3'  # CHANGE THIS TO YOUR ARDUINO PORT
BAUD_RATE = 9600
try:
    arduino = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
    time.sleep(2)
except Exception as e:
    print(f"Failed to connect to Arduino: {e}")
    arduino = None

# === EMG CALIBRATION DATA ===
calibration = {'p1_min': 200, 'p1_max': 800, 'p2_min': 200, 'p2_max': 800}

# === INIT ===
pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("EMG Pong (Calibrated Version)")
clock = pygame.time.Clock()
font = pygame.font.SysFont("Courier New", 24)
font_large = pygame.font.SysFont("Courier New", 28, bold=True)
glow_surface = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
glow_surface.fill((0, 255, 0, 10))
progress_data = []

# === FUNCTIONS ===
def read_raw_emg():
    if arduino and arduino.in_waiting:
        try:
            line = arduino.readline().decode().strip()
            v = line.split(',')
            if len(v) == 2:
                return int(v[0]), int(v[1])
        except:
            pass
    return 512, 512

def normalize(value, min_val, max_val):
    return max(0.0, min(1.0, (value - min_val) / (max_val - min_val + 1)))

def calibrate_player(player_num):
    draw_text_center(f"Player {player_num} Calibration", 200, True)
    draw_text_center("Relax your muscle...", 250)
    pygame.display.flip()
    time.sleep(3)
    relax_vals = []
    for _ in range(30):
        r1, r2 = read_raw_emg()
        relax_vals.append(r1 if player_num == 1 else r2)
        time.sleep(0.05)

    draw_text_center("Now CONTRACT your muscle!", 300, True)
    pygame.display.flip()
    time.sleep(3)
    contract_vals = []
    for _ in range(30):
        r1, r2 = read_raw_emg()
        contract_vals.append(r1 if player_num == 1 else r2)
        time.sleep(0.05)

    min_val = sum(relax_vals) // len(relax_vals)
    max_val = sum(contract_vals) // len(contract_vals)
    calibration[f'p{player_num}_min'] = min_val
    calibration[f'p{player_num}_max'] = max_val

def calibrate_players():
    screen.fill(BLACK)
    draw_text_center("EMG Calibration", 150, True)
    draw_text_center("Follow the instructions", 190)
    pygame.display.flip()
    time.sleep(2)
    calibrate_player(1)
    if game_mode == "2P":
        calibrate_player(2)

def draw_text_center(text, y, highlight=False):
    color = YELLOW if highlight else WHITE
    surface = font.render(text, True, color)
    rect = surface.get_rect(center=(WIDTH//2, y))
    screen.blit(surface, rect)

def select_menu():
    selected_mode, selected_difficulty = None, None
    while True:
        screen.fill(BLACK)
        draw_text_center("EMG Pong – Calibrated", 60)
        draw_text_center("Select Game Mode:", 110)
        draw_text_center("1 - Single Player (You vs AI)", 140, selected_mode == 1)
        draw_text_center("2 - Two Player (EMG vs EMG)", 170, selected_mode == 2)
        draw_text_center("Select Difficulty:", 240)
        draw_text_center("E - Easy", 270, selected_difficulty == 1)
        draw_text_center("M - Medium", 300, selected_difficulty == 2)
        draw_text_center("H - Hard", 330, selected_difficulty == 3)
        if selected_mode and selected_difficulty:
            draw_text_center("Press ENTER to Start", 400, True)
        screen.blit(glow_surface, (0, 0))
        pygame.display.flip()
        for event in pygame.event.get():
            if event.type == pygame.QUIT: pygame.quit(); sys.exit()
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_1: selected_mode = 1
                elif event.key == pygame.K_2: selected_mode = 2
                elif event.key == pygame.K_e: selected_difficulty = 1
                elif event.key == pygame.K_m: selected_difficulty = 2
                elif event.key == pygame.K_h: selected_difficulty = 3
                elif event.key == pygame.K_RETURN and selected_mode and selected_difficulty:
                    return ("1P" if selected_mode == 1 else "2P"), {1: "easy", 2: "medium", 3: "hard"}[selected_difficulty]

# === GAME INIT ===
game_mode, difficulty = select_menu()
calibrate_players()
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

# === MAIN LOOP ===
running = True
while running:
    clock.tick(FPS)
    t = int(time.time() - start_time)
    for event in pygame.event.get():
        if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_q): running = False
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_r:
            score_left = score_right = 0
            reset_ball()
            start_time = time.time()
            progress_data.clear()

    raw1, raw2 = read_raw_emg()
    emg1 = normalize(raw1, calibration['p1_min'], calibration['p1_max'])
    emg2 = normalize(raw2, calibration['p2_min'], calibration['p2_max'])

    paddle_left.y += int((emg1 - 0.5) * 20)
    if game_mode == "2P":
        paddle_right.y += int((emg2 - 0.5) * 20)
    else:
        move_ai(t)

    paddle_left.clamp_ip(screen.get_rect())
    paddle_right.clamp_ip(screen.get_rect())

    update_ball(t)
    draw(emg1, emg2, t)
    ball_speed, _ = get_current_speed(t)
    progress_data.append((t, score_left, score_right, emg1, emg2, ball_speed))
    pygame.display.flip()

pygame.quit()
