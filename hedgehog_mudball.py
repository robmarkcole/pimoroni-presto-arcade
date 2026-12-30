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


def location(target, distance):
    seed, height, kind = target
    if kind == "walker":
        # Runners move forward more slowly than the scrolling ground.
        return int((seed + 140 - distance * 0.32) % 280) - 12, 203 + int(2 * math.sin(distance / 4 + seed))
    cave_x = int((230 - distance + 44) % 360) - 44
    return cave_x + (0 if kind == "head" else 19), (167 if kind == "head" else 194)


def shield_up(target, t):
    return target[2] == "walker" and (t + target[0] * 0.07) % 2.8 < 1.0


def scenery(wave, distance):
    screen.set_pen(sky)
    screen.clear()
    dot(207, 43, 16, cream)
    box(0, 145, 240, 95, grass)
    for i in range(8):
        box((i * 34 - int(distance)) % 272 - 8, 219, 8, 2, leaves)
    if wave >= 2:
        for offset in (20, 98, 230):
            x = int((offset - distance * 0.55) % 290) - 25
            box(x - 5, 74, 10, 80, bark)
            dot(x, 68, 25, leaves)
            dot(x - 10, 61, 15, grass)
    if wave >= 3:
        cx, cy = location((0, 0, "head"), distance)
        dot(cx + 8, 200, 34, stone)
        box(cx - 26, 200, 68, 8, stone)
        dot(cx + 19, 199, 13, ink)
        dot(cx, cy + 5, 8, ink)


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


def hedgehog(x, y):
    for dx, dy in ((-9, 0), (-7, -5), (-3, -8), (2, -8), (6, -5)):
        dot(x + dx, y - 1 + dy, 4, ink)
    dot(x - 2, y, 9, bark)
    dot(x + 6, y + 1, 6, cream)
    dot(x + 12, y + 2, 2, ink)
    dot(x + 7, y - 1, 1, ink)
    box(x + 3, y - 7, 17, 5, stone)
    box(x + 17, y - 8, 4, 7, ink)
    dot(x + 3, y - 4, 4, gold)


def little_person(x, y):
    dot(x, y - 6, 4, cream)
    box(x - 4, y - 10, 8, 3, gold)
    box(x - 3, y - 2, 7, 7, blush)
    box(x - 7, y, 5, 2, cream)
    box(x + 3, y, 5, 2, cream)
    box(x - 3, y + 5, 2, 3, ink)
    box(x + 2, y + 5, 2, 3, ink)


def run():
    sound = Sound()
    mode = "ready"
    wave = 1
    x = 46
    y = 212.0
    flying = False
    velocity = distance = 0.0
    bounced = charged = jump_held = False
    jump_id = 0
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
            tag_ready = 1.0
        scenery(wave, distance)
        if mode == "play":
            t += dt
            distance = (distance + dt * 58) % 252000
            x = max(25, min(96, x + (int(buttons["R"]) - int(buttons["L"])) * dt * 85))
            spring_x = int((152 - distance + 24) % 245) - 24
            box(spring_x - 15, 205, 31, 4, ink)
            box(spring_x - 16, 202, 33, 3, gold)
            for leg in (-12, 10):
                box(spring_x + leg, 209, 3, 9, stone)
            if buttons["B"] and not jump_held and y >= 212 and not flying:
                velocity = -190
                jump_id += 1
            jump_held = buttons["B"]
            if flying:
                y += max(-150 * dt, min(150 * dt, 154 + 3 * math.sin(t * 3) - y))
                dot(x - 8, y + 9, 2, gold)
            else:
                old_y = y
                velocity += 560 * dt
                y += velocity * dt
                if old_y <= 194 <= y and abs(x - spring_x) < 20 and not charged:
                    velocity = -295
                    y = 194
                    bounced = True
                if y >= 212 or (charged and old_y <= 194 <= y and abs(x - spring_x) < 20):
                    y = min(y, 212)
                    velocity = 0
                    flying = charged
                    if flying:
                        tag_ready = t + 0.7
                    bounced = charged = False
            person_x = int((245 - distance * 1.05) % 295) - 20
            person_y = 208 - int(62 * max(0, math.sin(t * 2.3)))
            little_person(person_x, person_y)
            if flying and t >= tag_ready and person_y < 198 and abs(x - person_x) < 13 and abs(y - person_y) < 13:
                flying = False
                velocity = 60
                jump_id += 1
            cooldown -= dt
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
            aim_x, aim_y = 260, y - 4
            for target in targets:
                tx, ty = location(target, distance)
                creature(tx, ty, target[2])
                if target[2] == "walker":
                    stride = int(t * 10 + target[0]) % 2
                    box(tx - 5 - stride, ty + 6, 4, 3, ink)
                    box(tx + 3 + stride, ty + 6, 4, 3, ink)
                    if shield_up(target, t):
                        box(tx - 12, ty - 10, 5, 20, stone)
                        box(tx - 13, ty - 6, 2, 12, gold)
                if x + 20 < tx < aim_x:
                    aim_x, aim_y = tx, ty
            if buttons["A"] and cooldown <= 0:
                if buttons["U"] and sack:
                    aim_x, aim_y = fx, fy + 13
                dx, dy = aim_x - (x + 18), aim_y - (y - 4)
                length = max(1, math.sqrt(dx * dx + dy * dy))
                shots.append([x + 18, y - 4, 240 * dx / length, 240 * dy / length,
                              jump_id if bounced else -1])
                sound.play(SHOT, now)
                cooldown = 0.22
            for balls in (shots, rain):
                for ball in balls[:]:
                    ball[0] += ball[2] * dt
                    ball[1] += ball[3] * dt
                    bx, by = ball[:2]
                    dot(bx, by, 3, mud)
                    if balls is shots and sack and abs(bx - fx) < 13 and abs(by - fy - 13) < 13:
                        sound.play(BURST, now)
                        sack = False
                        balls.remove(ball)
                        for lane in range(8, 240, 12):
                            rain.append([lane, fy + 14 - abs(lane - fx) // 5, 0, 120, -1])
                        continue
                    for target in targets:
                        tx, ty = location(target, distance)
                        if abs(bx - tx) <= 10 and abs(by - ty) <= 10:
                            if shield_up(target, t):
                                balls.remove(ball)
                                break
                            sound.play(SPLAT, now)
                            if bounced and ball[4] == jump_id:
                                charged = True
                            targets.remove(target)
                            balls.remove(ball)
                            splats.append([tx, ty, 0.25])
                            if reserve:
                                targets.append((20 + reserve * 31 % 136, 94 + reserve * 17 % 66, "walker"))
                                reserve -= 1
                            break
                    else:
                        if by < 17 or by > 220 or bx < -4 or bx > 244:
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
        if mode == "play" and not flying and y >= 212:
            stride = int(t * 12) % 2
            box(int(x) - 5 - stride, 218, 4, 3, ink)
            box(int(x) + 2 + stride, 218, 4, 3, ink)
        hedgehog(int(x), int(y))
        box(0, 0, 240, 18, ink)
        label("HEDGEHOG MUDBALL", 5, 5)
        label("Wave " + str(wave), 173, 5, gold)
        if mode == "play":
            if charged:
                label("Land to fly!", 22, 227, ink)
            elif bounced:
                label("A  Splat a runner now!", 22, 227, ink)
            elif flying:
                label("Flying! Dodge the tagger", 22, 227, ink)
            else:
                label("B Jump on pad   A Shoot", 15, 227, ink)
        else:
            box(13, 77, 214, 82, ink)
            label("Wave cleared!", 24, 86, gold, 2)
            label("B Jump    A Fire mud", 26, 112)
            label("Next wave coming...", 26, 134)
        presto.update()
        time.sleep_ms(12)


run()
