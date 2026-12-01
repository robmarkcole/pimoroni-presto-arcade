# ICON joystick
# NAME Hedgehog Mudball
# DESC Splat the pink things and burst the flying mud sack!

import math
import time

import machine
from presto import Buzzer, Presto
from qwstpad import ADDRESSES, QwSTPad

presto = Presto(ambient_light=False)
screen = presto.display
pad = QwSTPad(machine.I2C(id=0, sda=40, scl=41), ADDRESSES[0])
ink, sky, grass, leaves, bark, pink, blush, cream, stone, mud, gold = [
    screen.create_pen(*rgb) for rgb in (
        (42, 32, 48), (156, 220, 220), (111, 178, 102), (40, 120, 84),
        (114, 69, 48), (255, 131, 175), (203, 72, 124), (255, 234, 192),
        (109, 111, 124), (123, 78, 40), (245, 183, 75))]
screen.set_font("bitmap8")


# Each effect has a priority and a sequence of (frequency, milliseconds) notes.
SHOT = (1, ((420, 28), (235, 30)))
SPLAT = (2, ((210, 35), (120, 55)))
BURST = (3, ((740, 44), (510, 44), (330, 44), (160, 70)))
CLEAR = (4, ((523, 75), (659, 75), (784, 140)))


class Sound:
    def __init__(self):
        self.buzzer = Buzzer(43)
        self.effect = None

    def play(self, effect, now):
        if self.effect and self.effect[0] > effect[0]:
            return
        self.effect = effect
        self.index = 0
        self.deadline = now
        self.update(now)

    def update(self, now):
        if self.effect is None or time.ticks_diff(now, self.deadline) < 0:
            return
        notes = self.effect[1]
        if self.index == len(notes):
            self.buzzer.set_tone(-1)
            self.effect = None
            return
        frequency, duration = notes[self.index]
        self.buzzer.set_tone(frequency, 0.20)
        self.deadline = time.ticks_add(now, duration)
        self.index += 1


def dot(x, y, radius, colour):
    screen.set_pen(colour)
    screen.circle(int(x), int(y), radius)


def box(x, y, w, h, colour):
    screen.set_pen(colour)
    screen.rectangle(int(x), int(y), w, h)


def label(words, x, y, colour=cream, scale=1):
    screen.set_pen(colour)
    screen.text(words, x, y, 240, scale)


def targets_for(wave):
    count = wave + 2
    targets = []
    if wave >= 3:
        targets.extend([(183, 107, "head"), (202, 138, "rump")])
    # Limit the active crowd; later waves replenish it as targets get hit.
    for i in range(min(count - len(targets), 14)):
        targets.append((20 + (i * 71) % (138 if wave >= 3 else 200),
                        91 + (i * 23) % 74, "walker"))
    return targets


def location(target, t):
    x, y, kind = target
    if kind == "walker":
        return int(x + 11 * math.sin(t * 2 + y)), int(y + 3 * math.sin(t * 4 + x))
    return x, int(y + 2 * math.sin(t * 3))


def scenery(wave):
    screen.set_pen(sky)
    screen.clear()
    dot(207, 43, 16, cream)
    box(0, 145, 240, 95, grass)
    if wave >= 2:
        for x, y in ((14, 68), (220, 64), (69, 57)):
            box(x - 5, y, 10, 85, bark)
            dot(x, y, 25, leaves)
            dot(x - 10, y - 7, 15, grass)
    if wave >= 3:
        dot(194, 145, 36, stone)
        box(158, 145, 73, 9, stone)
        dot(202, 144, 16, ink)
        box(186, 144, 33, 10, ink)
        dot(183, 114, 9, ink)


def creature(x, y, kind):
    if kind == "rump":
        dot(x - 4, y, 6, pink)
        dot(x + 4, y, 6, pink)
        dot(x, y - 4, 3, blush)
    else:
        dot(x - 5, y - 6, 3, blush)
        dot(x + 5, y - 6, 3, blush)
        dot(x, y, 8, pink)
        dot(x - 3, y - 1, 1, ink)
        dot(x + 3, y - 1, 1, ink)
        dot(x, y + 3, 2, blush)


def hedgehog(x):
    for dx, dy in ((-9, 0), (-7, -5), (-3, -8), (2, -8), (6, -5)):
        dot(x + dx, 211 + dy, 4, ink)
    dot(x - 2, 212, 9, bark)
    dot(x + 6, 213, 6, cream)
    dot(x + 12, 214, 2, ink)
    dot(x + 7, 211, 1, ink)
    box(x - 4, 188, 8, 20, stone)
    box(x - 6, 187, 12, 5, ink)
    dot(x, 207, 5, gold)


def run():
    sound = Sound()
    mode = "ready"
    wave = 1
    x = 120
    advance_at = time.ticks_ms()
    last = time.ticks_ms()
    while True:
        now = time.ticks_ms()
        dt = min(0.05, time.ticks_diff(now, last) / 1000)
        last = now
        sound.update(now)
        buttons = pad.read_buttons()
        if buttons["-"]:
            machine.reset()
        if mode != "play" and time.ticks_diff(now, advance_at) >= 0:
            if mode == "clear":
                wave += 1
            targets = targets_for(wave)
            reserve = wave + 2 - len(targets)
            shots, rain, splats = [], [], []
            sack = wave >= 2
            t = cooldown = 0
            mode = "play"
        scenery(wave)
        if mode == "play":
            t += dt
            x = max(12, min(227, x + (int(buttons["R"]) - int(buttons["L"])) * dt * 142))
            cooldown -= dt
            if buttons["A"] and cooldown <= 0:
                shots.append([x, 187])
                sound.play(SHOT, now)
                cooldown = 0.22
            fx = int(120 + 88 * math.sin(t * 0.85))
            fy = int(44 + 11 * math.sin(t * 3))
            if wave >= 2:
                wing = int(4 * math.sin(t * 12))
                dot(fx - 7, fy - 4 + wing, 6, cream)
                dot(fx + 7, fy - 4 + wing, 6, cream)
                dot(fx, fy, 7, bark)
                dot(fx + 3, fy - 1, 1, ink)
                if sack:
                    dot(fx, fy + 13, 10, mud)
                    box(fx - 5, fy + 4, 10, 3, gold)
            for target in targets:
                tx, ty = location(target, t)
                creature(tx, ty, target[2])
            for balls, speed in ((shots, -190), (rain, 120)):
                for ball in balls[:]:
                    ball[1] += speed * dt
                    bx, by = ball
                    dot(bx, by, 3, mud)
                    if balls is shots and sack and abs(bx - fx) < 13 and abs(by - fy - 13) < 13:
                        sound.play(BURST, now)
                        sack = False
                        balls.remove(ball)
                        for lane in range(8, 240, 12):
                            rain.append([lane, fy + 14 - abs(lane - fx) // 5])
                        continue
                    for target in targets:
                        tx, ty = location(target, t)
                        if abs(bx - tx) <= 10 and abs(by - ty) <= 10:
                            sound.play(SPLAT, now)
                            targets.remove(target)
                            balls.remove(ball)
                            splats.append([tx, ty, 0.25])
                            if reserve:
                                targets.append((20 + reserve * 31 % 136, 94 + reserve * 17 % 66, "walker"))
                                reserve -= 1
                            break
                    else:
                        if by < 17 or by > 218:
                            balls.remove(ball)
            for splash in splats[:]:
                sx, sy, ttl = splash
                dot(sx, sy, 7, mud)
                dot(sx - 9, sy - 4, 2, mud)
                dot(sx + 8, sy - 6, 3, mud)
                splash[2] -= dt
                if splash[2] <= 0:
                    splats.remove(splash)
            if not targets:
                sound.play(CLEAR, now)
                mode = "clear"
                advance_at = time.ticks_add(now, 1500)
        hedgehog(int(x))
        box(0, 0, 240, 18, ink)
        label("HEDGEHOG MUDBALL", 5, 5)
        label("Wave " + str(wave), 173, 5, gold)
        if mode == "play":
            label("L/R  Move     A  Fire mud", 22, 227, ink)
        else:
            box(13, 77, 214, 82, ink)
            label("Wave cleared!", 24, 86, gold, 2)
            label("L/R  Move     A  Fire mud", 26, 112)
            label("Next wave coming...", 26, 134)
        presto.update()
        time.sleep_ms(12)


run()
