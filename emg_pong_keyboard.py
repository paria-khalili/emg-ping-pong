import pygame
import random
import sys
import time
import os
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

# === CHARTS ===
def render_progress_charts():
    if len(progress_data) < 2:
        return None, None

    times = [t for t, *_ in progress_data]
    emg1s = [e1 for _, _, _, e1, _, _ in progress_data]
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

# === TEXT ===
def draw_text_center(text, y, highlight=False):
    color = YELLOW if highlight else WHITE
    surface = font.render(text, True, color)
    rect = surface.get_rect(center=(WIDTH//2, y))
    screen.blit(surface, rect)

# === MENU ===
def select_menu():
    # Auto-highlight Single Player from the start
    selected_mode, selected_difficulty = 1, None

    while True:
        screen.fill(BLACK)
        draw_text_center("EMG Pong – Keyboard Simulation", 60)
        draw_text_center("Select Game Mode:", 110)
        draw_text_center("1 - Single Player (You vs AI)", 140, selected_mode == 1)
        # (Two-Player option intentionally removed; everything else unchanged.)

        draw_text_center("Select Difficulty:", 240)
        draw_text_center("E - Easy",   270, selected_difficulty == 1)
        draw_text_center("M - Medium", 300, selected_difficulty == 2)
        draw_text_center("H - Hard",   330, selected_difficulty == 3)

        # Show the green prompt once a difficulty is picked
        if selected_difficulty:
            draw_text_center("Press ENTER to Start", 400, True)

        screen.blit(glow_surface, (0, 0))
        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_1:
                    selected_mode = 1   # optional; only affects the highlight
                elif event.key == pygame.K_e:
                    selected_difficulty = 1
                elif event.key == pygame.K_m:
                    selected_difficulty = 2
                elif event.key == pygame.K_h:
                    selected_difficulty = 3
                elif event.key == pygame.K_RETURN and selected_difficulty:
                    return ("1P", {1: "easy", 2: "medium", 3: "hard"}[selected_difficulty])

# === SUMMARY ===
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

# === GAME FUNCTIONS ===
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

    keys = pygame.key.get_pressed()
    emg1 = 0.2 if keys[pygame.K_w] else 0.8 if keys[pygame.K_s] else 0.5
    emg2 = 0.2 if keys[pygame.K_UP] else 0.8 if keys[pygame.K_DOWN] else 0.5
    paddle_left.y += int((emg1 - 0.5) * 20)
    if game_mode == "2P": paddle_right.y += int((emg2 - 0.5) * 20)
    else: move_ai(t)

    paddle_left.clamp_ip(screen.get_rect())
    paddle_right.clamp_ip(screen.get_rect())

    update_ball(t)
    draw(emg1, emg2, t)
    ball_speed, _ = get_current_speed(t)
    progress_data.append((t, score_left, score_right, emg1, emg2, ball_speed))
    pygame.display.flip()

# === GAME END ===
show_summary_screen(int(time.time() - start_time))
pygame.quit()
