import math
import os
import random
import sys

APP_DIR = "/system/apps/piranha_attack"
os.chdir(APP_DIR)
sys.path.insert(0, APP_DIR)

import compat as hw
from compat import run_app as run

SAVE_KEY = "piranha_attack"

LEFT = -1
RIGHT = 1

SCREEN_W = 160

background = hw.load_image("assets/background.png")
canoe_front = hw.load_image("assets/canoe_front.png")
man_sheet = hw.load_sheet("assets/man.png", 8, 1)
fish_sheet = hw.load_sheet("assets/piranha.png", 4, 2)

MAN_W, MAN_H = 44, 42
MAN_X, MAN_Y = 54, 45
CANOE_X, CANOE_Y = 25, 63
FISH_W, FISH_H = 20, 14

# Top-left of the piranha sprite where it leaves the water / reaches the man.
SPOT = {LEFT: (14, 66), RIGHT: (122, 90)}
STRIKE = {LEFT: (46, 54), RIGHT: (88, 54)}

# Man sprite frames.
IDLE, L_WIND, L_STRIKE, R_WIND, R_STRIKE, CROUCH, OUCH, IDLE_2 = range(8)
# Piranha sprite frames.
F_SHUT, F_BITE, F_DIZZY, F_FIN = range(4)

# Man actions (each must finish before another can start).
SWING, DODGE, HURT = 1, 2, 3
SWING_WINDUP = 70
SWING_STRIKE = 170
SWING_MS = 390
DODGE_MS = 520
HURT_MS = 650
ACTION_MS = {SWING: SWING_MS, DODGE: DODGE_MS, HURT: HURT_MS}

# Piranha states.
WARN, JUMP, OVER, SWIM, KNOCKED, FALL = range(6)
OVER_MS = 620
SWIM_MS = 1300
HIT_FROM = 0.45  # jump progress after which a swing connects
JUMP_ARC = 22
OVER_ARC = 34
GRAVITY = 320

INTRO, PLAYING, GAME_OVER = range(3)

BLACK = hw.rgb(16, 10, 30)
WHITE = hw.rgb(246, 236, 220)
AMBER = hw.rgb(250, 170, 64)
MINT = hw.rgb(196, 240, 220)
RIPPLE = hw.rgb(150, 120, 190)
FOAM = hw.rgb(230, 226, 246)
HEART = hw.rgb(226, 62, 52)
HEART_EMPTY = hw.rgb(70, 40, 78)
SHADE = hw.rgb(16, 8, 30, 150)
PANEL = hw.rgb(20, 10, 36, 190)
FLASH = hw.rgb(220, 40, 40, 90)

HEART_ROWS = ((1, 0, 2), (4, 0, 2), (0, 1, 7), (0, 2, 7), (1, 3, 5), (2, 4, 3), (3, 5, 1))

save = {"highscore": 0}
try:
    hw.State.load(SAVE_KEY, save)
    save["highscore"] = max(0, int(save.get("highscore", 0)))
except Exception:
    save = {"highscore": 0}


def arc(start, end, p, height):
    x = start[0] + (end[0] - start[0]) * p
    y = start[1] + (end[1] - start[1]) * p - height * 4 * p * (1 - p)
    return x, y


def water_point(side):
    x, y = SPOT[side]
    return x + FISH_W // 2, y + FISH_H - 3


def facing_row(side):
    # Left-side fish face right (row 0); right-side fish face left (row 1).
    return 0 if side == LEFT else 1


class Man:
    def __init__(self):
        self.action = None
        self.side = 0
        self.t = 0

    def busy(self):
        return self.action is not None

    def start(self, action, side=0):
        self.action = action
        self.side = side
        self.t = 0

    def update(self, dt):
        if self.action is None:
            return
        self.t += dt
        if self.t >= ACTION_MS[self.action]:
            self.action = None

    def striking(self, side):
        return (
            self.action == SWING
            and self.side == side
            and SWING_WINDUP <= self.t < SWING_WINDUP + SWING_STRIKE
        )

    def dodging(self):
        return self.action == DODGE and self.t < DODGE_MS - 40

    def frame(self, now):
        if self.action == SWING:
            wind = self.t < SWING_WINDUP
            if self.side == LEFT:
                return L_WIND if wind else L_STRIKE
            return R_WIND if wind else R_STRIKE
        if self.action == DODGE:
            return CROUCH
        if self.action == HURT:
            return OUCH
        return IDLE_2 if (now // 600) % 2 else IDLE

    def draw(self, now):
        hw.blit_sprite(man_sheet, self.frame(now), 0, MAN_X, MAN_Y, MAN_W, MAN_H)


class Piranha:
    def __init__(self, side, warn_ms, jump_ms):
        self.side = side
        self.warn_ms = warn_ms
        self.jump_ms = jump_ms
        self.state = WARN
        self.t = 0
        self.x, self.y = SPOT[side]
        self.vx = 0
        self.vy = 0
        self.land_y = 0
        self.done = False

    def pending(self):
        return self.state in (WARN, JUMP, OVER, SWIM)

    def launch(self, vx, vy, state):
        self.state = state
        self.vx = vx
        self.vy = vy
        self.land_y = SPOT[self.side][1] + 4

    def update(self, dt, game):
        self.t += dt
        if self.state == WARN:
            if self.t >= self.warn_ms:
                self.state = JUMP
                self.t = 0
                game.splash(*water_point(self.side))
        elif self.state == JUMP:
            p = min(1.0, self.t / self.jump_ms)
            self.x, self.y = arc(SPOT[self.side], STRIKE[self.side], p, JUMP_ARC)
            if p >= HIT_FROM and game.man.striking(self.side):
                self.launch(self.side * 120, -120, KNOCKED)
                game.hit(self)
            elif p >= 1.0:
                if game.man.dodging():
                    self.state = OVER
                    self.t = 0
                else:
                    self.launch(self.side * 45, -50, FALL)
                    game.bitten()
        elif self.state == OVER:
            p = min(1.0, self.t / OVER_MS)
            self.x, self.y = arc(STRIKE[self.side], SPOT[-self.side], p, OVER_ARC)
            if p >= 1.0:
                self.side = -self.side
                self.state = SWIM
                self.t = 0
                game.splash(*water_point(self.side))
        elif self.state == SWIM:
            if self.t >= SWIM_MS:
                self.state = WARN
                self.t = 0
        else:
            sec = dt / 1000
            self.vy += GRAVITY * sec
            self.x += self.vx * sec
            self.y += self.vy * sec
            if self.x < -FISH_W or self.x > SCREEN_W:
                self.done = True
            elif self.vy > 0 and self.y >= self.land_y:
                game.splash(self.x + FISH_W // 2, self.y + FISH_H - 3)
                self.done = True

    def draw(self, now):
        row = facing_row(self.side)
        if self.state == WARN:
            draw_warning(self.side, self.t / self.warn_ms, now)
        elif self.state == SWIM:
            draw_swimming(self.side, self.t, now)
        elif self.state == JUMP:
            frame = F_BITE if self.t > self.jump_ms * 0.55 else F_SHUT
            hw.blit_sprite(fish_sheet, frame, row, self.x, self.y, FISH_W, FISH_H)
        elif self.state == OVER:
            hw.blit_sprite(fish_sheet, F_SHUT, row, self.x, self.y, FISH_W, FISH_H)
        elif self.state == KNOCKED:
            hw.blit_sprite(fish_sheet, F_DIZZY, row, self.x, self.y, FISH_W, FISH_H)
        else:
            hw.blit_sprite(fish_sheet, F_SHUT, row, self.x, self.y, FISH_W, FISH_H)


def draw_fin(x, y, row):
    hw.blit_sprite(fish_sheet, F_FIN, row, x - FISH_W // 2, y - 11, FISH_W, FISH_H)


def draw_ripples(cx, wy, q):
    hw.set_pen(RIPPLE)
    r = 3 + int(q * 9)
    hw.fill_rect(cx - r, wy, 3, 1)
    hw.fill_rect(cx + r - 3, wy, 3, 1)
    r = 1 + int(q * 5)
    hw.fill_rect(cx - r - 1, wy + 2, 2, 1)
    hw.fill_rect(cx + r - 1, wy + 2, 2, 1)


def draw_warning(side, p, now):
    """Telegraph a jump: a fin glides in, then ripples, bubbles and a flashing '!'."""
    cx, wy = water_point(side)
    if p < 0.5:
        q = p / 0.5
        draw_fin(cx + side * (1 - q) * 18, wy, facing_row(side))
        return
    q = (p - 0.5) / 0.5
    draw_ripples(cx, wy, q)
    hw.set_pen(FOAM)
    for i in range(3):
        hw.fill_rect(cx - 4 + i * 4, wy - ((now // 45 + i * 3) % 7), 1, 1)
    if q > 0.45 and (now // 90) % 2 == 0:
        hw.set_pen(AMBER)
        hw.fill_rect(cx - 1, wy - 20, 2, 6)
        hw.fill_rect(cx - 1, wy - 12, 2, 2)


def draw_swimming(side, t, now):
    """After a dodge the piranha circles in the water before attacking again."""
    cx, wy = water_point(side)
    phase = t / 170
    offset = math.sin(phase) * 12
    moving_right = math.cos(phase) > 0
    draw_fin(cx + offset, wy, 0 if moving_right else 1)
    hw.set_pen(RIPPLE)
    trail = -5 if moving_right else 5
    hw.fill_rect(cx + offset + trail - 2, wy + 1, 3, 1)
    hw.fill_rect(cx + offset + trail * 2 - 1, wy + 2, 2, 1)


def draw_heart(x, y, pen):
    hw.set_pen(pen)
    for dx, dy, w in HEART_ROWS:
        hw.fill_rect(x + dx, y + dy, w, 1)


def shadow_text(value, x, y, pen=WHITE):
    hw.set_pen(BLACK)
    hw.text(value, x + 1, y + 1)
    hw.set_pen(pen)
    hw.text(value, x, y)


def center_text(value, y, pen=WHITE):
    shadow_text(value, (SCREEN_W - hw.measure(value)) // 2, y, pen)


class Game:
    def __init__(self):
        self.man = Man()
        self.fish = []
        self.particles = []
        self.popups = []
        self.score = 0
        self.lives = 3
        self.flash_until = 0
        self.ended_at = None
        self.next_spawn = hw.ticks() + 900

    def splash(self, x, y):
        for _ in range(8):
            self.particles.append([
                x + random.randint(-3, 3),
                y,
                random.randint(-45, 45),
                random.randint(-95, -40),
                random.randint(350, 600),
            ])

    def hit(self, fish):
        self.score += 1
        self.popups.append([fish.x + 4, fish.y - 4, 700])

    def bitten(self):
        if self.man.action == HURT or self.lives <= 0:
            return
        self.lives -= 1
        self.man.start(HURT)
        self.flash_until = hw.ticks() + 140
        if self.lives <= 0:
            self.ended_at = hw.ticks() + HURT_MS + 300

    def difficulty(self):
        level = min(self.score, 30)
        warn_ms = max(560, 950 - level * 13)
        jump_ms = max(470, 760 - level * 10)
        interval = max(700, 1900 - level * 40)
        max_fish = 1 if self.score < 4 else (2 if self.score < 14 else 3)
        return warn_ms, jump_ms, interval, max_fish

    def spawn(self, now):
        warn_ms, jump_ms, interval, max_fish = self.difficulty()
        active = [f for f in self.fish if f.pending()]
        if len(active) < max_fish:
            left = sum(1 for f in active if f.side == LEFT)
            right = len(active) - left
            if left == right:
                side = random.choice((LEFT, RIGHT))
            else:
                side = LEFT if left < right else RIGHT
            self.fish.append(Piranha(side, warn_ms, jump_ms))
        self.next_spawn = now + interval + random.randint(-200, 300)

    def update(self, now, dt):
        man = self.man
        if self.lives > 0 and not man.busy():
            if hw.pressed(hw.LEFT_KEYS):
                man.start(SWING, LEFT)
            elif hw.pressed(hw.RIGHT_KEYS):
                man.start(SWING, RIGHT)
            elif hw.pressed(hw.DODGE_KEYS):
                man.start(DODGE)
        man.update(dt)

        if self.lives > 0 and now >= self.next_spawn:
            self.spawn(now)

        for fish in self.fish:
            fish.update(dt, self)
        self.fish = [f for f in self.fish if not f.done]

        sec = dt / 1000
        for p in self.particles:
            p[3] += GRAVITY * sec
            p[0] += p[2] * sec
            p[1] += p[3] * sec
            p[4] -= dt
        self.particles = [p for p in self.particles if p[4] > 0]
        for pop in self.popups:
            pop[1] -= 18 * sec
            pop[2] -= dt
        self.popups = [p for p in self.popups if p[2] > 0]

    def over(self, now):
        return self.ended_at is not None and now >= self.ended_at

    def draw(self, now):
        for fish in self.fish:
            if fish.state in (WARN, SWIM):
                fish.draw(now)
        self.man.draw(now)
        hw.blit(canoe_front, CANOE_X, CANOE_Y)
        for fish in self.fish:
            if fish.state not in (WARN, SWIM):
                fish.draw(now)
        hw.set_pen(FOAM)
        for p in self.particles:
            hw.fill_rect(p[0], p[1], 1, 1)
        hw.set_font("nope")
        for pop in self.popups:
            shadow_text("+1", pop[0], pop[1], AMBER)
        if now < self.flash_until:
            hw.set_pen(FLASH)
            hw.fill_rect(0, 0, SCREEN_W, 120)
        self.draw_hud()

    def draw_hud(self):
        hw.set_font("nope")
        shadow_text("SCORE %d" % self.score, 3, 1)
        for i in range(3):
            draw_heart(SCREEN_W - 28 + i * 9, 2, HEART if i < self.lives else HEART_EMPTY)


state = INTRO
game = None
idle_man = Man()
game_over_at = 0
new_best = False


def draw_intro(now):
    for side in (LEFT, RIGHT):
        draw_swimming(side, now + (0 if side == LEFT else 600), now)
    idle_man.draw(now)
    hw.blit(canoe_front, CANOE_X, CANOE_Y)

    hw.set_font("ziplock")
    center_text("PIRANHA ATTACK", 12, AMBER)
    hw.set_font("nope")
    center_text("Best: %d" % save["highscore"], 28, MINT)

    hw.set_pen(PANEL)
    hw.fill_rect(8, 86, SCREEN_W - 16, 32)
    center_text(hw.HELP[0], 88)
    center_text(hw.HELP[1], 97)
    if (now // 500) % 2:
        center_text(hw.START_HELP, 107, AMBER)


def draw_game_over(now):
    hw.set_pen(SHADE)
    hw.fill_rect(0, 0, SCREEN_W, 120)
    hw.set_font("ziplock")
    center_text("GAME OVER", 30, AMBER)
    hw.set_font("nope")
    center_text("Score: %d" % game.score, 52)
    best = "New best!" if new_best else "Best: %d" % save["highscore"]
    center_text(best, 64, MINT)
    if now - game_over_at > 700 and (now // 500) % 2:
        center_text(hw.START_HELP, 88, AMBER)


def update():
    global state, game, game_over_at, new_best

    now = hw.ticks()
    dt = min(hw.delta(), 100)
    hw.blit(background, 0, 0)

    if state == INTRO:
        draw_intro(now)
        if hw.pressed(hw.START_KEYS):
            game = Game()
            state = PLAYING
        return

    if state == PLAYING:
        game.update(now, dt)
        game.draw(now)
        if game.over(now):
            state = GAME_OVER
            game_over_at = now
            new_best = game.score > save["highscore"]
            if new_best:
                save["highscore"] = game.score
                try:
                    hw.State.save(SAVE_KEY, save)
                except Exception as error:
                    print("piranha_attack: could not save high score:", error)
        return

    game.update(now, dt)
    game.draw(now)
    draw_game_over(now)
    if now - game_over_at > 700 and hw.pressed(hw.START_KEYS):
        game = Game()
        state = PLAYING


run(update)
