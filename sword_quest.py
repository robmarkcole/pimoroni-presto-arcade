# ICON joystick
# NAME Sword Quest
# DESC Dig for swords and battle black holes!

import math
import random
import time

import machine
from presto import Buzzer, Presto
from qwstpad import QwSTPad

presto = Presto(ambient_light=False)
display = presto.display
display.set_font("bitmap8")
buzzer = Buzzer(43)
ink, night, purple, lilac, pink, gold, white, ice, blue, meadow, leaf, lime, soil, sand, red = [
    display.create_pen(*rgb) for rgb in (
        (11, 10, 32), (25, 21, 61), (74, 46, 133), (170, 129, 255),
        (255, 93, 159), (255, 216, 77), (255, 249, 226), (67, 246, 239),
        (26, 121, 175), (97, 184, 104), (27, 99, 81), (177, 228, 99),
        (121, 63, 49), (236, 162, 85), (236, 61, 76))]

MOUNDS = [(30 + i % 4 * 60, 56 + i // 4 * 65) for i in range(12)]
PADS = [(27, 52), (99, 49), (203, 54), (57, 102), (153, 87),
        (214, 132), (111, 139), (27, 182), (78, 194), (174, 185)]
RECHARGE = 3.0


def clamp(value, low, high):
    return max(low, min(value, high))


class Hole:
    def __init__(self, x, y, health, speed):
        self.x, self.y = x, y
        self.hp = self.maximum = health
        self.speed = speed
        self.radius = 17 if health > 3 else 10
        self.push = 0
        self.vx = self.vy = 0

    def repel(self, dx, dy):
        length = max(1, math.sqrt(dx * dx + dy * dy))
        self.vx, self.vy = dx / length, dy / length
        self.push = 0.32

    def move(self, dt, x, y):
        if self.push > 0:
            speed = self.push * 950
            self.x += self.vx * speed * dt
            self.y += self.vy * speed * dt
            self.push = max(0, self.push - dt)
        else:
            dx, dy = x - self.x, y - self.y
            step = min(1, self.speed * dt / max(1, math.sqrt(dx * dx + dy * dy)))
            self.x += dx * step
            self.y += dy * step
        self.x = clamp(self.x, 12, 228)
        self.y = clamp(self.y, 44, 200)


class Quest:
    def __init__(self):
        self.stage = "title"
        self.t = 0
        self.x, self.y = 120, 88
        self.swords = 0
        self.buried = set()
        while len(self.buried) < 6:
            self.buried.add(random.randrange(12))
        self.dug = set()
        self.pressed = set()
        self.remaining = 180
        self.holes = []
        self.shield_delay = self.swing = self.jump = self.flash = 0
        self.angle = -0.8
        self.notice = ""
        self.tone = 0

    def enter(self, stage):
        self.stage, self.t, self.notice = stage, 0, ""
        self.flash = self.jump = self.swing = 0
        if stage in ("boss", "swarm"):
            self.x, self.y = 120, 120
            self.shield_delay = 0
            if stage == "boss":
                self.holes = [Hole(212, 120, 6, 39)]
            else:
                self.holes = [Hole(x, y, 3, 24 + i * 2) for i, (x, y) in enumerate(
                    ((28, 55), (204, 58), (31, 186), (207, 186), (118, 47)))]
        if stage == "launch":
            self.x, self.y = 120, 189
        if stage == "jump":
            self.pressed.clear()
            self.remaining = 180

    def message(self, words, tone):
        self.notice, self.flash, self.tone = words, 0.85, tone

    def nearby(self, places):
        for i, (x, y) in enumerate(places):
            if (x - self.x) ** 2 + (y - self.y) ** 2 <= 21 ** 2:
                return i
        return None

    def update(self, dt, keys, action, jump, plus):
        self.t += dt
        self.tone = 0
        self.flash = max(0, self.flash - dt)
        self.jump = max(0, self.jump - dt)
        if self.stage in ("title", "lost", "won"):
            if plus or action:
                self.__init__()
                self.enter("hunt")
            return
        if self.stage == "timeout":
            if plus or action:
                self.enter("jump")
            return
        if self.stage in ("launch", "warning", "noodles"):
            if self.t >= 2:
                self.enter({"launch": "boss", "warning": "swarm", "noodles": "lost"}[self.stage])
            return

        dx, dy = keys["R"] - keys["L"], keys["D"] - keys["U"]
        step = 93 * min(dt, 0.08) * (0.707 if dx and dy else 1)
        self.x = clamp(self.x + dx * step, 10, 230)
        self.y = clamp(self.y + dy * step, 40, 204)
        if dx or dy:
            self.angle = math.atan2(dy, dx)

        if self.stage == "hunt":
            if plus:
                if self.swords:
                    self.enter("jump")
                else:
                    self.message("Find a sword first!", 150)
            elif action:
                i = self.nearby(MOUNDS)
                if i is None or i in self.dug:
                    self.message("Try a fresh mound", 170)
                else:
                    self.dug.add(i)
                    if i in self.buried:
                        self.swords += 1
                        self.message("Shield unlocked!" if self.swords == 6 else "Found a sword!", 870)
                    else:
                        self.message("Only dirt!", 220)
        elif self.stage == "jump":
            self.remaining -= dt
            if self.remaining <= 0:
                self.enter("timeout")
            elif jump and not self.jump:
                self.jump = 0.34
                i = self.nearby(PADS)
                if i is not None and i not in self.pressed:
                    self.pressed.add(i)
                    self.tone = 490 + 42 * len(self.pressed)
                    if len(self.pressed) == 10:
                        self.enter("launch")
        else:
            self.fight(min(dt, 0.08), keys["A"])

    def fight(self, dt, attack):
        self.shield_delay = max(0, self.shield_delay - dt)
        self.swing = max(0, self.swing - dt)
        for hole in self.holes:
            hole.move(dt, self.x, self.y)
        if attack and not self.swing:
            self.swing = 0.38
            self.tone = 330
            nearest = None
            best = 100000
            for hole in self.holes:
                dist = (hole.x - self.x) ** 2 + (hole.y - self.y) ** 2
                if not hole.push and dist <= (36 + hole.radius) ** 2 and dist < best:
                    nearest, best = hole, dist
            if nearest:
                dx, dy = nearest.x - self.x, nearest.y - self.y
                self.angle = math.atan2(dy, dx)
                nearest.repel(dx, dy)
                nearest.hp -= 1
                self.tone = 640
                if not nearest.hp:
                    self.holes.remove(nearest)
                    if not self.holes:
                        self.enter("warning" if self.stage == "boss" else "won")
                        self.tone = 1046
                        return
        for hole in self.holes:
            dx, dy = hole.x - self.x, hole.y - self.y
            if not hole.push and dx * dx + dy * dy < (hole.radius + 7) ** 2:
                if self.swords == 6 and not self.shield_delay:
                    self.shield_delay = RECHARGE
                    self.message("BLOCKED!", 950)
                    for other in self.holes:
                        other.repel(other.x - self.x, other.y - self.y)
                else:
                    self.enter("noodles")
                    self.tone = 115
                return


def box(x, y, w, h, colour):
    display.set_pen(colour)
    display.rectangle(int(x), int(y), int(w), int(h))


def dot(x, y, r, colour):
    display.set_pen(colour)
    display.circle(int(x), int(y), int(r))


def text(words, y, colour=white, scale=1):
    x = (240 - display.measure_text(words, scale)) // 2
    display.set_pen(colour)
    display.text(words, x, y, 240, scale)


def hero(x, y, angle, swing=0, shield=False):
    if shield:
        dot(x, y, 16, ice)
        dot(x, y, 14, blue)
    box(x - 6, y + 4, 4, 6, ink)
    box(x + 2, y + 4, 4, 6, ink)
    box(x - 6, y - 2, 12, 9, blue)
    box(x - 11, y - 2, 16, 3, red)
    box(x - 6, y - 10, 12, 9, sand)
    box(x - 7, y - 12, 14, 4, soil)
    box(x - 5, y - 15, 6, 5, soil)
    for eye in (-3, 2):
        box(x + eye, y - 7, 2, 3, ink)
    if angle is None:
        return
    if swing > 0.18:
        for i in range(-8, 9):
            a = angle + i * 0.13
            dot(x + 35 * math.cos(a), y + 35 * math.sin(a), 2, gold)
    for i in range(7, 36 if swing > 0.18 else 20, 2):
        dot(x + i * math.cos(angle), y + i * math.sin(angle), 3 if i == 9 else 1,
            gold if i <= 9 else white)


def vortex(x, y, r, t):
    dot(x, y, r + 4, purple)
    dot(x, y, r + 2, pink)
    dot(x, y, r, ink)
    for i in range(18):
        a = t * 3 + i * 0.35
        dx = math.cos(a) * r * 1.45
        if abs(dx) > r or math.sin(a) > 0:
            dot(x + dx, y + math.sin(a) * r * 0.27 - dx * 0.3, 2, gold if i % 3 else lilac)


def field(g):
    box(0, 0, 240, 240, meadow)
    for i in range(44):
        x, y = i * 73 % 240, 32 + (i * 41 % 178)
        box(x, y, 3, 4, lime)
        box(x + 3, y - 2, 2, 4, leaf)
        if i % 4 == 0:
            dot(x, y, 2, white)
    if g.stage == "hunt":
        for i, (x, y) in enumerate(MOUNDS):
            dot(x, y + 3, 12, leaf)
            dot(x, y, 11, soil)
            if i not in g.dug:
                dot(x, y - 2, 10, sand)
                for j in range(-4, 5):
                    box(x + j, y + j - 2, 2, 2, soil)
                    box(x + j, y - j - 2, 2, 2, soil)
            else:
                dot(x, y, 7, ink)
        title = "SWORDS %d/6" % g.swords
        hint = "A Dig or tap an X" if not g.swords else "A Dig   + or tap here to go"
        if g.swords == 6:
            hint = "Shield!  + or tap here to go"
    else:
        for i, (x, y) in enumerate(PADS):
            done = i in g.pressed
            dot(x, y + 4, 13, leaf)
            dot(x, y, 12, ink)
            dot(x, y, 10, ice if done else gold)
            if done:
                dot(x, y, 4, blue)
            else:
                box(x - 1, y - 5, 3, 11, soil)
                box(x - 5, y - 1, 11, 3, soil)
        seconds = math.ceil(g.remaining)
        title = "%d/10  %d:%02d" % (len(g.pressed), seconds // 60, seconds % 60)
        hint = "B Jump or tap gold buttons"
    dot(g.x, g.y + 7, 6, leaf)
    hero(g.x, g.y - 14 * math.sin(g.jump * math.pi / 0.34), None, shield=g.swords == 6)
    box(0, 0, 240, 26, night)
    box(0, 217, 240, 23, night)
    text(title, 5, gold, 2)
    text(g.notice if g.flash else hint, 224)


def draw(g):
    if g.stage in ("hunt", "jump"):
        field(g)
        return
    box(0, 0, 240, 240, night)
    for i in range(50):
        box(i * 47 % 240, (i * i * 3 + g.t * 9) % 240, 2, 2, lilac if i % 4 else white)
    if g.stage in ("boss", "swarm"):
        text("BLACK HOLE" if g.stage == "boss" else "SWARM   %d LEFT" % len(g.holes), 4, gold, 2)
        for h in g.holes:
            vortex(h.x, h.y, h.radius, g.t)
            box(h.x - 11, h.y - h.radius - 10, 22, 4, ink)
            box(h.x - 10, h.y - h.radius - 9, 20 * h.hp // h.maximum, 2, ice if h.push else pink)
        hero(g.x, g.y, g.angle, g.swing, g.swords == 6 and not g.shield_delay)
        status = "No shield"
        if g.swords == 6:
            status = "Shield ready" if not g.shield_delay else "Recharge %ds" % math.ceil(g.shield_delay)
        text(g.notice if g.flash else "Hold A to swing   " + status, 224, ice)
    elif g.stage == "noodles":
        vortex(120, 80, 33, g.t)
        for i in range(7):
            for j in range(25):
                dot(103 + i * 6 + 5 * math.sin(j * 0.5 + g.t * 7 + i),
                    85 + j * min(4, g.t * 5), 2, gold if i % 2 else sand)
        for x in (113, 127):
            dot(x, 123, 7, white)
            dot(x + 2, 125, 3, ink)
        text("SPAGHETTI!", 202, gold, 2)
    elif g.stage == "launch":
        y = 189 - g.t * g.t * 50
        for i in range(6):
            dot(120, y + 12 + i * 5, 6 - i, gold if i % 2 else red)
        hero(120, y, -0.8, shield=g.swords == 6)
        text("LIFTOFF!", 208, ice, 2)
    else:
        if g.stage == "title":
            text("SWORD QUEST", 19, gold, 3)
            text("Black Hole Battle", 51, white, 2)
            vortex(154, 114, 32, g.t)
            hero(64, 127, -0.7, 0.3, True)
            text("Dig at X marks for swords", 162)
            text("Find all 6 for a shield", 177, ice)
            text("+ OR TAP", 204, gold, 2)
        elif g.stage == "warning":
            text("SWARM!", 67, pink, 3)
            text("Watch your back!", 115, white, 2)
            text("Move and hold A to fight", 157, ice)
        elif g.stage == "won":
            text("YOU WON!", 49, gold, 3)
            hero(120, 121, -0.9, 0.32, True)
            text("The stars are safe!", 158)
            text("+ OR TAP AGAIN", 196, ice, 2)
        else:
            timeout = g.stage == "timeout"
            text("TIME UP!" if timeout else "GAME OVER", 66, pink, 3)
            text("Try the buttons again" if timeout else "Back to the treasure hunt!", 128)
            text("+ OR TAP TO RETRY", 180, gold, 2)


def run():
    game = Quest()
    pad = stop_at = None
    idle = dict.fromkeys(("A", "B", "+", "-", "L", "R", "U", "D"), False)
    previous = idle
    last = retry = time.ticks_ms()
    touching = False
    disconnected = False
    touch_target = None
    while True:
        now = time.ticks_ms()
        dt = time.ticks_diff(now, last) / 1000
        last = now
        keys = idle.copy()
        try:
            if pad is None and time.ticks_diff(now, retry) >= 0:
                pad = QwSTPad(machine.I2C(0, sda=40, scl=41), 0x21)
                previous = dict(pad.read_buttons())
                disconnected = False
            if pad is not None:
                keys.update(pad.read_buttons())
        except OSError:
            if pad is not None:
                disconnected = True
            pad = None
            retry = time.ticks_add(now, 1000)

        touch = presto.touch
        touch.poll()
        tapped = touch.state and not touching
        touching = touch.state
        if keys["-"] or (tapped and touch.x < 29 and touch.y < 26):
            buzzer.set_tone(-1)
            machine.reset()
        if disconnected:
            if not tapped:
                buzzer.set_tone(-1)
                box(0, 0, 240, 240, night)
                text("Pad disconnected", 95, gold, 2)
                text("Tap to play by touch", 135)
                presto.update()
                time.sleep_ms(30)
                continue
            disconnected = tapped = False
        action = keys["A"] and not previous["A"]
        jump = keys["B"] and not previous["B"]
        plus = keys["+"] and not previous["+"]
        previous = keys.copy()
        if game.stage in ("hunt", "jump"):
            if tapped:
                if touch.y >= 216 and game.stage == "hunt":
                    plus = True
                    touch_target = None
                else:
                    touch_target = (touch.x, touch.y)
            if any(keys[k] for k in ("L", "R", "U", "D")) or plus:
                touch_target = None
            if touch_target:
                dx = touch_target[0] - game.x
                dy = touch_target[1] - game.y
                if abs(dx) < 7 and abs(dy) < 7:
                    action = game.stage == "hunt"
                    jump = game.stage == "jump"
                    touch_target = None
                else:
                    keys.update(L=dx < -4, R=dx > 4, U=dy < -4, D=dy > 4)
        else:
            touch_target = None
            if game.stage in ("boss", "swarm") and touching:
                keys.update(L=touch.x < game.x - 8, R=touch.x > game.x + 8,
                            U=touch.y < game.y - 8, D=touch.y > game.y + 8, A=True)
            elif tapped:
                plus = True
        game.update(dt, keys, action, jump, plus)
        if game.tone:
            buzzer.set_tone(game.tone, 0.15)
            stop_at = time.ticks_add(now, 85)
        elif stop_at is not None and time.ticks_diff(now, stop_at) >= 0:
            buzzer.set_tone(-1)
            stop_at = None
        draw(game)
        box(0, 0, 24, 22, ink)
        for y in (5, 10, 15):
            box(5, y, 14, 2, white)
        presto.update()
        time.sleep_ms(12)


run()
