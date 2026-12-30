# ICON joystick
# NAME Spaghetti Escape
# DESC Time your shield to escape ten black holes!

import math
import time

import machine
from presto import Buzzer, Presto
from qwstpad import QwSTPad


presto = Presto(ambient_light=False)
display = presto.display
display.set_font("bitmap8")
buzzer = Buzzer(43)
space, black, violet, purple, coral, orange, gold, white, cyan, blue = [
    display.create_pen(*rgb) for rgb in (
        (9, 10, 32), (1, 1, 9), (52, 31, 92), (135, 86, 213),
        (255, 73, 114), (255, 133, 56), (255, 224, 101), (241, 248, 255),
        (76, 243, 230), (34, 104, 165))]

# The last challenge belongs to the end of level ten.
SURVIVAL_TIME = 12
HOLES = [(120 + int(94 * math.cos(i * math.pi / 5)),
          120 + int(94 * math.sin(i * math.pi / 5))) for i in range(10)]


def box(x, y, w, h, colour):
    display.set_pen(colour)
    display.rectangle(int(x), int(y), w, h)


def dot(x, y, radius, colour):
    display.set_pen(colour)
    display.circle(int(x), int(y), radius)


def centre(text, y, colour=white, scale=1):
    display.set_pen(colour)
    x = (240 - display.measure_text(text, scale)) // 2
    display.text(text, x, y, 240, scale)


def stars(t):
    display.set_pen(space)
    display.clear()
    for i in range(64):
        x = (i * 73 - int(t * (4 + i % 4))) % 240
        box(x, (i * i * 3 + i * 17) % 239, 1 + i % 2, 1, purple if i % 3 else white)


def vortex(x, y, radius, t):
    dot(x, y, radius + 7, violet)
    dot(x, y, radius + 3, coral)
    dot(x, y, radius + 1, gold)
    dot(x, y, radius, black)
    for i in range(42):
        angle = i * 0.15 + t * 2
        dx = math.cos(angle) * radius * 1.64
        dy = math.sin(angle) * radius * 0.25 - dx * 0.23
        if math.sin(angle) > 0 or abs(dx) > radius:
            dot(x + dx, y + dy, 2, orange if i % 4 else gold)


def astronaut(x, y, shield=False):
    if shield:
        dot(x, y, 22, cyan)
        dot(x, y, 20, blue)
    box(x - 6, y, 12, 9, white)
    box(x - 10, y + 1, 20, 4, white)
    box(x - 6, y + 8, 4, 5, white)
    box(x + 2, y + 8, 4, 5, white)
    box(x - 3, y + 3, 6, 3, coral)
    dot(x, y - 6, 8, white)
    dot(x - 1, y - 6, 6, blue)
    box(x - 5, y - 9, 5, 2, cyan)


class Game:
    def __init__(self):
        self.level = 1
        self.enter("title")

    def enter(self, state):
        self.state = state
        self.elapsed = 0
        if state == "escape":
            self.x = self.y = 120.0
            self.active = 0
        elif state == "pull":
            self.duration = 4.4 - 0.24 * (self.level - 1)
            self.window = 1.25 - 0.085 * (self.level - 1)

    def update(self, dt, keys, fire, start):
        self.elapsed += dt
        if self.state in ("title", "won", "early", "late", "caught"):
            if start or fire:
                if self.state == "won":
                    self.level = 1
                self.enter("escape" if self.state == "caught" else "pull")
        elif self.state == "pull":
            remaining = self.duration - self.elapsed
            if remaining <= 0:
                self.enter("late")
            elif fire:
                self.enter("saved" if remaining <= self.window else "early")
        elif self.state == "saved" and self.elapsed >= 1.1:
            if self.level == 10:
                self.enter("briefing")
            else:
                self.level += 1
                self.enter("pull")
        elif self.state == "briefing":
            if start or fire:
                self.enter("escape")
        elif self.state == "escape":
            # Each hole pulls in turn. Gravity strengthens near the edge.
            self.active = int(self.elapsed / 1.2) % 10
            hx, hy = HOLES[self.active]
            dx, dy = hx - self.x, hy - self.y
            distance = max(1, math.sqrt(dx * dx + dy * dy))
            force = 52 + max(0, 94 - distance) * 0.42
            self.x += dt * (dx * force / distance + 99 * (keys["R"] - keys["L"]))
            self.y += dt * (dy * force / distance + 99 * (keys["D"] - keys["U"]))
            if (self.x - 120) ** 2 + (self.y - 120) ** 2 >= 78 ** 2:
                self.enter("caught")
            elif self.elapsed >= SURVIVAL_TIME:
                self.enter("won")

    def draw(self):
        t = self.elapsed
        stars(t)
        if self.state == "title":
            centre("SPAGHETTI", 15, gold, 3)
            centre("ESCAPE", 43, white, 3)
            vortex(79, 117, 40, t)
            astronaut(174, 112 + 6 * math.sin(3 * t), True)
            centre("Wait for SHIELD NOW", 174, cyan)
            centre("Tap A to stop the pull", 189)
            centre("+ START", 211, gold, 2)
            return
        if self.state in ("briefing", "escape", "caught", "won"):
            self.draw_finale()
            return
        centre("BLACK HOLE  %d / 10" % self.level, 9, white, 2)
        for i in range(10):
            box(21 + i * 20, 31, 17, 3, gold if i < self.level else violet)
        vortex(66, 111, 31 + self.level, t)
        if self.state == "pull":
            progress = min(1, t / self.duration)
            ready = self.duration - t <= self.window
            astronaut(214 - 111 * progress * progress, 111 + 4 * math.sin(6 * t))
            box(20, 174, 200, 9, violet)
            width = int(200 * self.window / self.duration)
            box(220 - width, 174, width, 9, cyan)
            box(18 + progress * 200, 170, 4, 17, white)
            centre("A  SHIELD NOW!" if ready else "WAIT...", 198, cyan if ready else gold, 2)
        elif self.state == "saved":
            astronaut(110 + min(1, t * 1.5) * 89, 111, True)
            centre("SHIELD HELD!", 182, cyan, 2)
        else:
            for i in range(6):
                for j in range(24):
                    box(80 + 5 * j, 99 + 4 * i + 5 * math.sin(j * 0.5 + i + t * 4), 5, 2, gold)
            centre("TOO EARLY!" if self.state == "early" else "SPAGHETTI!", 174, coral, 2)
            centre("A  TRY AGAIN", 208, white, 2)

    def draw_finale(self):
        if self.state == "escape":
            dot(120, 120, 79, purple)
            dot(120, 120, 77, space)
            for i, (x, y) in enumerate(HOLES):
                dot(x, y, 13, orange if i == self.active else violet)
                dot(x, y, 9, black)
            astronaut(self.x, self.y)
            centre("NO SHIELD   %ds" % math.ceil(SURVIVAL_TIME - self.elapsed), 3, gold)
            centre("Stay inside the ring", 224)
            return
        vortex(120, 90, 40, self.elapsed)
        if self.state == "won":
            centre("YOU ESCAPED!", 14, gold, 2)
            astronaut(120, 90)
            centre("10 BLACK HOLES BEATEN", 161, cyan)
            centre("+ PLAY AGAIN", 199, white, 2)
        elif self.state == "caught":
            centre("PULLED IN!", 14, coral, 2)
            centre("Push away from orange", 160)
            centre("A RETRY FINALE", 198, gold, 2)
        else:
            centre("SHIELD GONE!", 14, coral, 2)
            centre("Use L R U D to swim", 151)
            centre("away from the orange hole", 166)
            centre("Stay inside for 12 seconds", 181, cyan)
            centre("+ I'M READY", 207, gold, 2)


def run():
    game = Game()
    pad = None
    stop_at = None
    tones = {"saved": 850, "early": 180, "late": 105, "caught": 130, "won": 1046}
    last = time.ticks_ms()
    while True:
        try:
            if pad is None:
                pad = QwSTPad(machine.I2C(0, sda=40, scl=41), 0x21)
                held = pad.read_buttons()
                previous_a, previous_plus = held["A"], held["+"]
                last = time.ticks_ms()
            keys = pad.read_buttons()
        except OSError:
            pad = None
            buzzer.set_tone(-1)
            stars(0)
            centre("CONNECT PAD", 106, gold, 2)
            presto.update()
            time.sleep_ms(300)
            continue
        if keys["-"]:
            buzzer.set_tone(-1)
            machine.reset()
        now = time.ticks_ms()
        dt = min(0.08, time.ticks_diff(now, last) / 1000)
        last = now
        before = game.state
        game.update(dt, keys, keys["A"] and not previous_a, keys["+"] and not previous_plus)
        previous_a, previous_plus = keys["A"], keys["+"]
        if game.state != before and game.state in tones:
            buzzer.set_tone(tones[game.state], 0.15)
            stop_at = time.ticks_add(now, 150)
        if stop_at is not None and time.ticks_diff(now, stop_at) >= 0:
            buzzer.set_tone(-1)
            stop_at = None
        game.draw()
        presto.update()
        time.sleep_ms(12)


run()
