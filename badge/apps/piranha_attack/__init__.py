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
hat_image = hw.load_image("assets/hat.png")
man_sheet = hw.load_sheet("assets/man.png", 8, 1)
fall_sheet = hw.load_sheet("assets/man_fall.png", 2, 2)
fish_sheet = hw.load_sheet("assets/piranha.png", 6, 2)

MAN_W, MAN_H = 44, 42
MAN_X, MAN_Y = 54, 45
FALL_SIZE = 48
FALL_PIVOT = (22, 24)  # man-sprite pixel the fall frames rotate around
FALL_ANGLES = (50, 90)  # tilt of each fall frame, degrees
CANOE_X, CANOE_Y = 25, 63
FISH_W, FISH_H = 20, 16
FISH_MOUTH = {0: (17, 9), 1: (2, 9)}  # mouth position in the sprite per facing row

# Top-left of the piranha sprite where it leaves the water / reaches the man.
SPOT = {LEFT: (14, 65), RIGHT: (122, 89)}
STRIKE = {LEFT: (46, 53), RIGHT: (88, 53)}
# Where the man lands when he is pulled overboard.
ENTRY = {LEFT: (46, 74), RIGHT: (112, 98)}

# Man sprite frames.
IDLE, L_WIND, L_STRIKE, R_WIND, R_STRIKE, CROUCH, OUCH, IDLE_2 = range(8)
# Piranha sprite frames.
F_SHUT, F_BITE, F_DIZZY, F_FIN, F_WIG_UP, F_WIG_DOWN = range(6)
WIGGLE = (F_WIG_UP, F_BITE, F_WIG_DOWN, F_BITE)

# Body parts the piranhas latch on to, in bite order. Points are in man-sprite
# pixels for each pose: (left side, right side).
KNEE, SHOULDER, FACE = range(3)
ANCHORS = {
    KNEE: {"stand": ((18, 33), (25, 33)), "crouch": ((15, 35), (29, 35)), "ouch": ((18, 33), (25, 33))},
    SHOULDER: {"stand": ((19, 18), (25, 18)), "crouch": ((19, 26), (25, 26)), "ouch": ((20, 18), (26, 18))},
    FACE: {"stand": ((18, 13), (23, 13)), "crouch": ((18, 21), (23, 21)), "ouch": ((19, 13), (24, 13))},
}

# Man actions (each must finish before another can start).
SWING, DODGE, HURT = 1, 2, 3
SWING_WINDUP = 70
SWING_STRIKE = 170
SWING_MS = 390
DODGE_MS = 520
HURT_MS = 650
ACTION_MS = {SWING: SWING_MS, DODGE: DODGE_MS, HURT: HURT_MS}

# Piranha states.
WARN, JUMP, OVER, SWIM, KNOCKED, FALL, ATTACHED = range(7)
OVER_MS = 620
SWIM_MS = 1300
HIT_FROM = 0.45  # jump progress after which a swing connects
JUMP_ARC = 22
OVER_ARC = 34
GRAVITY = 320

# Final-bite sequence, in ms after the third bite.
FALL_AT = 500
SPLASH_AT = 1150
CALM_AT = SPLASH_AT + 3200
CALM_MS = 2600

INTRO, PLAYING, GAME_OVER = range(3)

BLACK = hw.rgb(16, 10, 30)
WHITE = hw.rgb(246, 236, 220)
AMBER = hw.rgb(250, 170, 64)
MINT = hw.rgb(196, 240, 220)
RIPPLE = hw.rgb(150, 120, 190)
FOAM = hw.rgb(230, 226, 246)
CHURN = hw.rgb(120, 92, 170)
BLOOD = hw.rgb(180, 50, 70)
SHADE = hw.rgb(16, 8, 30, 150)
PANEL = hw.rgb(20, 10, 36, 190)
FLASH = hw.rgb(220, 40, 40, 90)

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
    return x + FISH_W // 2, y + FISH_H - 4


def facing_row(side):
    # Left-side fish face right (row 0); right-side fish face left (row 1).
    return 0 if side == LEFT else 1


def draw_fish_frame(frame, row, x, y):
    hw.blit_sprite(fish_sheet, frame, row, x, y, FISH_W, FISH_H)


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

    def pose(self):
        if self.action == DODGE:
            return "crouch"
        if self.action == HURT:
            return "ouch"
        return "stand"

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
        self.part = None
        self.done = False

    def pending(self):
        return self.state in (WARN, JUMP, OVER, SWIM)

    def launch(self, vx, vy, state, land_y=None):
        self.state = state
        self.vx = vx
        self.vy = vy
        self.land_y = land_y if land_y is not None else SPOT[self.side][1] + 4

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
                elif not game.bite(self):
                    self.launch(self.side * 45, -50, FALL)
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
        elif self.state == ATTACHED:
            self.x, self.y = game.attach_point(self)
        else:
            sec = dt / 1000
            self.vy += GRAVITY * sec
            self.x += self.vx * sec
            self.y += self.vy * sec
            if self.x < -FISH_W or self.x > SCREEN_W:
                self.done = True
            elif self.vy > 0 and self.y >= self.land_y:
                game.splash(self.x + FISH_W // 2, self.y + FISH_H - 4)
                self.done = True

    def attach(self, part, man):
        self.state = ATTACHED
        self.part = part
        self.t = random.randint(0, 400)
        self.x, self.y = self.attach_point(man)

    def attach_point(self, man):
        left, right = ANCHORS[self.part][man.pose()]
        ax, ay = left if self.side == LEFT else right
        mx, my = FISH_MOUTH[facing_row(self.side)]
        return MAN_X + ax - mx, MAN_Y + ay - my

    def draw(self, now):
        row = facing_row(self.side)
        if self.state == WARN:
            draw_warning(self.side, self.t / self.warn_ms, now)
        elif self.state == SWIM:
            draw_swimming(self.side, self.t, now)
        elif self.state == ATTACHED:
            frame = WIGGLE[(self.t // 110) % len(WIGGLE)]
            jiggle = 1 if (self.t // 70) % 2 else 0
            draw_fish_frame(frame, row, self.x + jiggle * self.side, self.y)
        elif self.state == JUMP:
            draw_fish_frame(F_BITE if self.t > self.jump_ms * 0.55 else F_SHUT, row, self.x, self.y)
        elif self.state == KNOCKED:
            draw_fish_frame(F_DIZZY, row, self.x, self.y)
        else:
            draw_fish_frame(F_SHUT, row, self.x, self.y)


def draw_fin(x, y, row):
    hw.blit_sprite(fish_sheet, F_FIN, row, x - FISH_W // 2, y - 12, FISH_W, FISH_H)


def draw_ripples(cx, wy, q):
    hw.set_pen(RIPPLE)
    r = 3 + int(q * 9)
    hw.fill_rect(cx - r, wy, 3, 1)
    hw.fill_rect(cx + r - 3, wy, 3, 1)
    r = 1 + int(q * 5)
    hw.fill_rect(cx - r - 1, wy + 2, 2, 1)
    hw.fill_rect(cx + r - 1, wy + 2, 2, 1)


def draw_ring(cx, cy, r):
    for i in range(12):
        a = i * math.pi / 6
        hw.fill_rect(cx + math.cos(a) * r - 1, cy + math.sin(a) * r * 0.35, 3, 1)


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
        self.hops = []
        self.score = 0
        self.bites = 0
        self.flash_until = 0
        self.dying_at = None
        self.fall_side = LEFT
        self.fell = False
        self.splashed = False
        self.cur_phase = None
        self.next_spawn = hw.ticks() + 900

    def splash(self, x, y, count=8, power=1.0):
        for _ in range(count):
            self.particles.append([
                x + random.randint(-3, 3),
                y,
                random.randint(-45, 45) * power,
                random.randint(-95, -40) * power,
                random.randint(350, 600),
            ])
        if len(self.particles) > 200:
            self.particles = self.particles[-200:]

    def hit(self, fish):
        self.score += 1
        self.popups.append([fish.x + 4, fish.y - 4, 700])

    def bite(self, fish):
        """A piranha reached the man: it latches on. Returns False if it bounces off."""
        if self.dying_at is not None or self.man.action == HURT:
            return False
        part = self.bites
        self.bites += 1
        fish.attach(part, self.man)
        self.man.start(HURT)
        self.flash_until = hw.ticks() + 140
        if part == FACE:
            self.dying_at = hw.ticks()
            self.fall_side = fish.side
        return True

    def phase(self, now):
        return None if self.dying_at is None else now - self.dying_at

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

    def start_fall(self):
        """The man topples overboard. Latched piranhas keep biting and go in with him."""
        self.fell = True
        for fish in self.fish:
            if fish.state in (WARN, SWIM):
                fish.done = True
            elif fish.state in (JUMP, OVER):
                fish.launch(fish.side * random.randint(25, 55), -random.randint(40, 80), FALL, fish.y + 14)

    def fall_pose(self, phase):
        """Centre, sprite column and tilt (degrees) of the man while he topples."""
        p = min(1.0, (phase - FALL_AT) / (SPLASH_AT - FALL_AT))
        start = (MAN_X + MAN_W // 2, MAN_Y + MAN_H // 2)
        end = ENTRY[self.fall_side]
        x, y = arc(start, (end[0], end[1] - 4), p, 12)
        col = 0 if p < 0.4 else 1
        return x, y, col, self.fall_side * FALL_ANGLES[col]

    def attach_point(self, fish):
        """Sprite position that keeps a latched piranha's mouth on its body part."""
        phase = self.cur_phase
        mx, my = FISH_MOUTH[facing_row(fish.side)]
        if phase is None or phase < FALL_AT:
            left, right = ANCHORS[fish.part][self.man.pose()]
            ax, ay = left if fish.side == LEFT else right
            return MAN_X + ax - mx, MAN_Y + ay - my
        # Rotate the anchor the same way the fall frames rotate the man.
        left, right = ANCHORS[fish.part]["ouch"]
        ax, ay = left if fish.side == LEFT else right
        x, y, _, angle = self.fall_pose(min(phase, SPLASH_AT))
        a = math.radians(angle)
        sx, sy = ax - FALL_PIVOT[0], ay - FALL_PIVOT[1]
        dx = sx * math.cos(a) - sy * math.sin(a)
        dy = sx * math.sin(a) + sy * math.cos(a)
        return x + dx - mx, y + dy - my

    def draw_attached(self, now):
        for fish in self.fish:
            if fish.state == ATTACHED:
                fish.draw(now)

    def update_churn(self, phase, dt):
        cx, cy = ENTRY[self.fall_side]
        churning = SPLASH_AT <= phase < CALM_AT
        if churning:
            fade = min(1.0, (CALM_AT - phase) / 700)
            for _ in range(int(55 * fade * dt / 1000 + random.random())):
                self.splash(cx + random.randint(-24, 22), cy + random.randint(-3, 5), 3, 0.7 + random.random() * 0.9)
            for _ in range(int(11 * fade * dt / 1000 + random.random())):
                self.hops.append([
                    cx + random.randint(-26, 14),
                    cy - 8 + random.randint(-2, 4),
                    0,
                    random.randint(240, 420),
                    random.randint(0, 1),
                    random.randint(6, 22),
                ])
        for hop in self.hops:
            hop[2] += dt
        self.hops = [h for h in self.hops if h[2] < h[3]]

    def update(self, now, dt):
        man = self.man
        phase = self.phase(now)
        self.cur_phase = phase
        if phase is None and not man.busy():
            if hw.pressed(hw.LEFT_KEYS):
                man.start(SWING, LEFT)
            elif hw.pressed(hw.RIGHT_KEYS):
                man.start(SWING, RIGHT)
            elif hw.pressed(hw.DODGE_KEYS):
                man.start(DODGE)
        man.update(dt)

        if phase is None and now >= self.next_spawn:
            self.spawn(now)
        if phase is not None:
            if phase >= FALL_AT and not self.fell:
                self.start_fall()
            if phase >= SPLASH_AT and not self.splashed:
                self.splashed = True
                cx, cy = ENTRY[self.fall_side]
                self.splash(cx, cy, 26, 1.5)
            self.update_churn(phase, dt)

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
        return self.dying_at is not None and now - self.dying_at >= CALM_AT

    def draw_falling(self, phase, now):
        x, y, col, _ = self.fall_pose(phase)
        row = 0 if self.fall_side == LEFT else 1
        half = FALL_SIZE // 2
        hw.blit_sprite(fall_sheet, col, row, x - half, y - half, FALL_SIZE, FALL_SIZE)
        self.draw_attached(now)

    def draw_water_effects(self, phase, now):
        cx, cy = ENTRY[self.fall_side]
        if SPLASH_AT <= phase < CALM_AT:
            fade = min(1.0, (CALM_AT - phase) / 700)
            for i in range(int(26 * fade) + 2):
                hw.set_pen(FOAM if i % 3 else CHURN)
                hw.fill_rect(cx + random.randint(-26, 22), cy + random.randint(-4, 5), random.randint(2, 5), 1)
            hw.set_pen(BLOOD)
            for i in range(5):
                hw.fill_rect(cx - 14 + ((now // 60 + i * 7) % 28), cy + 2 + i % 3, 3, 1)
            for hop in self.hops:
                q = hop[2] / hop[3]
                hx, hy = hop[0], hop[1] - hop[5] * 4 * q * (1 - q)
                draw_fish_frame(F_BITE if (hop[2] // 80) % 2 else F_SHUT, hop[4], hx, hy)
        elif phase >= CALM_AT:
            t = phase - CALM_AT
            if t < CALM_MS:
                hw.set_pen(RIPPLE)
                for k in range(3):
                    r = 6 + t / 40 + k * 9
                    if r < 6 + CALM_MS / 40 - (2 - k) * 9:
                        draw_ring(cx, cy, r)
        if phase >= SPLASH_AT:
            bob = 1 if (now // 400) % 2 else 0
            drift = min(14, (phase - SPLASH_AT) / 300)
            hw.blit(hat_image, cx - 8 + self.fall_side * drift, cy - 7 + bob)

    def draw(self, now):
        phase = self.phase(now)
        behind = self.fall_side == LEFT
        for fish in self.fish:
            if fish.state in (WARN, SWIM):
                fish.draw(now)
        if phase is not None and behind:
            self.draw_water_effects(phase, now)
        if phase is None or phase < FALL_AT:
            self.man.draw(now)
        elif phase < SPLASH_AT and behind:
            self.draw_falling(phase, now)
        hw.blit(canoe_front, CANOE_X, CANOE_Y)
        if phase is not None and FALL_AT <= phase < SPLASH_AT and not behind:
            self.draw_falling(phase, now)
        if phase is not None and not behind:
            self.draw_water_effects(phase, now)
        falling = phase is not None and phase >= FALL_AT
        for fish in self.fish:
            if fish.state in (WARN, SWIM) or (falling and fish.state == ATTACHED):
                continue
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
        shadow_text("SCORE %d" % self.score, 3, 1)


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
    hw.fill_rect(0, 22, SCREEN_W, 46)
    hw.set_font("ziplock")
    center_text("GAME OVER", 26, AMBER)
    hw.set_font("nope")
    center_text("Score: %d" % game.score, 42)
    best = "New best!" if new_best else "Best: %d" % save["highscore"]
    center_text(best, 54, MINT)
    if now - game_over_at > 700 and (now // 500) % 2:
        center_text(hw.START_HELP, 108, AMBER)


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

    game.update(now, dt)
    game.draw(now)

    if state == PLAYING:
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

    draw_game_over(now)
    if now - game_over_at > 700 and hw.pressed(hw.START_KEYS):
        game = Game()
        state = PLAYING


run(update)
