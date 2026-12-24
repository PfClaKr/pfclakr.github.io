"""ASCII 크리스마스 트리 다섯 가지 (표준 라이브러리만 사용)
실행: python3 christmas.py [classic|layers|spiral|branches|forest]
종료: Ctrl+C"""
import math

FPS, LENGTH = 60, 20
COLS, ROWS = 98, 66
SHAPE = "classic"

GREEN, GOLD, RED = (52, 158, 88), (236, 186, 72), (226, 42, 58)
WARM, SILVER, WOOD = (255, 236, 196), (206, 218, 240), (188, 116, 62)
PINE, FROST, SNOW = (38, 128, 92), (66, 140, 138), (228, 236, 250)
LEAF, TRUNK, GARLAND, BALL, LIGHT = range(5)
GLOW = .1, .02, .32, .5, 2.2  # 종류별 빛 번짐
STILL = LEAF, TRUNK, BALL  # 다 자라면 안 바뀌는 것


def noise(n):
    """n마다 고정된 0~1 난수"""
    v = math.sin(n * 12.9898 + 4.137) * 43758.5453
    return v - math.floor(v)


def pick(text, n):
    return text[int(noise(n) * len(text))]


def shade(rgb, k):
    r, g, b = rgb
    return min(255, int(r * k)), min(255, int(g * k)), min(255, int(b * k))


class Grid:
    """한 프레임: 칸마다 글자, 색, 빛 번짐 세기"""
    def __init__(self):
        self.chars = [" "] * (ROWS * COLS)
        self.rgb = [(0, 0, 0)] * (ROWS * COLS)
        self.glow = [0] * (ROWS * COLS)

    def put(self, row, col, char, rgb, glow=0):
        if 0 <= row < ROWS and 0 <= col < COLS:
            i = row * COLS + col
            self.chars[i], self.rgb[i], self.glow[i] = char, rgb, glow


class Winter:
    """눈 쌓인 바닥, 별, 내리는 눈"""
    def __init__(self):
        self.ground, self.flakes = Grid(), []
        for row in range(int(ROWS * .56), ROWS):
            depth = (row / ROWS - .56) / .44
            for col in range(COLS):
                n = noise(row * 131 + col * 7)
                if n < .45 + .5 * depth:
                    char = "-" if n < .3 * depth else "."
                    self.ground.put(row, col, char, shade((92, 104, 128), .35 + .5 * depth))
        for i in range(int(ROWS * COLS / 26)):
            near = noise(i * 3 + 1)
            self.flakes.append((noise(i * 5) * COLS, noise(i * 7 + 2) * ROWS,
                                1.2 + 4.5 * near, near, noise(i * 11) * 6.28))

    def fill(self, frame, t):
        frame.chars = self.ground.chars[:]
        frame.rgb = self.ground.rgb[:]
        for x, y, speed, near, phase in self.flakes:
            col = int(x + 1.6 * math.sin(t * .7 + phase)) % COLS
            row = int(y + speed * t) % ROWS
            char = "*" if near > .72 else "+" if near > .5 else "."
            frame.put(row, col, char, shade((226, 234, 250), .3 + .7 * near), .12 * near)


def trunk(mid, top, bottom, half, foot=0):
    """나무 기둥. foot만큼 밑동이 넓어진다"""
    for row in range(top, bottom):
        wide = half + foot * (row > bottom - 3)
        for col in range(int(mid - wide), int(mid + wide) + 1):
            n = row * 17 + col
            yield row, col, pick("HHH|", n), shade(WOOD, .7 + .4 * noise(n)), TRUNK, 0, 0


def foliage(mid, top, bottom, outline, tint=GREEN, wraps=6.2, lights=.05, salt=0, snowy=False):
    """잎, 줄 장식, 전구. outline(u)는 높이 u(0=꼭대기, 1=밑단)에서 반폭"""
    span = bottom - top
    for row in range(top, bottom + 1):
        u = (row - top) / span
        for col in range(COLS):
            n, side = row * 211 + col + salt, (col - mid) / outline(u)
            if abs(side) > .9 + .16 * noise(n):
                continue
            if u > .96 and noise(n + 9) < .45:
                continue
            light = (.62 + .6 * noise(n + 1)) * (1.08 - .3 * side) * (1.1 - .3 * abs(side))
            born = .5 + 4.6 * (1 - u) + .3 * noise(n + 2)
            yield row, col, pick("xXvVxWw%&*", n + 3), shade(tint, light), LEAF, born, noise(n + 4) * 6.28

            if snowy and abs(side) > .55 + .5 * noise(n + 12):
                yield row, col, pick("##*%", n + 13), shade(SNOW, .7 + .3 * noise(n + 14)), LEAF, born + 2.5, 0
            elif wraps and u > .1 and (u * wraps - .32 * side * (1 - .5 * side * side)) % 1 < 1.15 * wraps / span:
                yield (row, col, pick("~+=-~o", n + 5), shade(GOLD, .7 + .35 * noise(n + 6)), GARLAND,
                       6 + 2.4 * u + .4 * side, noise(n + 7) * 6.28)
            elif noise(n + 8) < lights:
                yield row, col, pick("@@*", n), WARM, LIGHT, 9.2 + 1.6 * noise(n + 10), noise(n + 11) * 6.28


def ball(row, col, rgb, size, born, phase=0):
    """두 줄짜리 방울"""
    for k in range(size * 2):
        char, lit = ("@", 1.12) if k < size else ("O", .82)
        yield row + k // size, col + k % size - 1, char, shade(rgb, lit), BALL, born, phase


def ornaments(mid, top, bottom, outline, count, small=False):
    for i in range(count):
        u = .12 + .82 * (i / (count - 1)) ** .8
        side = 1.64 * ((i * .618 + .2) % 1) - .82
        rgb, size = (RED, GOLD, SILVER, RED, GOLD)[i % 5], 2 if small else 3 + (u > .45)
        yield from ball(int(top + u * (bottom - top)), int(mid + side * outline(u)), rgb, size, 7.6 + 2 * noise(i * 3), i)


def classic():
    """줄 장식을 감은 기본 트리"""
    mid, top, bottom = COLS / 2, int(ROWS * .18), int(ROWS * .87)

    def outline(u):
        return COLS * (.022 + .325 * u ** .9) * (.88 + .17 * (u * 5 % 1))

    yield from trunk(mid, bottom - 2, int(ROWS * .95), 2.4, 1.4)
    yield from foliage(mid, top, bottom, outline)
    yield from ornaments(mid, top, bottom, outline, 26)


def layers():
    """층마다 처마처럼 벌어지고 눈이 쌓인 전나무"""
    mid, top, bottom = COLS / 2, int(ROWS * .18), int(ROWS * .85)

    def outline(u):
        tier = min(3.999, u * 4)
        return COLS * (.02 + (.1 + .075 * int(tier)) * (.22 + .78 * (tier % 1) ** 1.3) * 1.15)

    yield from trunk(mid, bottom - 1, int(ROWS * .95), 3)
    yield from foliage(mid, top, bottom, outline, PINE, wraps=0, lights=.035, salt=5000, snowy=True)
    for tier in range(4):
        u, count = (tier + .93) / 4, 3 + tier * 2
        for i in range(count):
            col = mid + (i / (count - 1) - .5) * 1.7 * outline(u)
            rgb = (RED, GOLD)[(i + tier) % 2]
            yield from ball(int(top + u * (bottom - top)), int(col), rgb, 3, 7 + .25 * i + .5 * tier, i)


def branches():
    """가지 하나하나가 뻗어 나오는 성긴 나무"""
    mid, top, bottom, balls = COLS / 2, int(ROWS * .2), int(ROWS * .95), []
    yield from trunk(mid, top, bottom, 1, 2)
    for k in range(9):
        u = (k + .4) / 9
        root, reach = top + u * (bottom - top) * .82, COLS * (.05 + .37 * u ** .9)
        for way in (-1, 1):
            for s in range(2, int(reach)):
                far, col = s / reach, int(mid + way * s)
                row = int(root + way * 1.2 + (1.5 + 5 * u) * far ** 1.5)
                born, n = .5 + 3.6 * (1 - u) + 1.6 * far, row * 211 + col + k * 37
                for drop in range(1, 2 + int(2.4 * noise(n + 2) * (1.1 - far * .5))):
                    yield (row + drop, col, pick("/|xv" if way < 0 else "\\|xv", n + drop),
                           shade(GREEN, .55 + .6 * noise(n + 3 + drop)), LEAF, born + .3, 0)
                yield row, col, pick("xXv%", n + 9), shade(GREEN, .8 + .5 * noise(n + 6)), LEAF, born, 0
                if far < .55:
                    yield row, col, "=" if far < .35 else "-", shade(WOOD, 1.05 - .4 * far), TRUNK, born, 0
                if noise(n + 4) < .55:
                    yield row - 1, col, pick("*#*", n), shade(SNOW, .65 + .35 * noise(n + 1)), LEAF, born + 3, 0
                if s % 7 == 5:
                    yield row + 1, col, "@", WARM, LIGHT, 8.4 + far, noise(n + 5) * 6.28
                if s == int(reach) - 1 or (k > 2 and s == int(reach * .55)):
                    balls.append((row + 1, col, (RED, GOLD, SILVER)[len(balls) % 3], 3, 6.6 + u + far, k))
    for one in balls:
        yield from ball(*one)


def forest():
    """크기가 다른 나무 세 그루"""
    for mid, top, bottom, wide, tint, wraps, salt in (
            (.2, .44, .84, .17, FROST, 0, 900), (.81, .36, .86, .19, PINE, 0, 1700), (.5, .2, .92, .23, GREEN, 6, 0)):
        mid, top, bottom = COLS * mid, int(ROWS * top), int(ROWS * bottom)

        def outline(u):
            return COLS * (.015 + wide * u ** .9) * (.86 + .2 * (u * 4 % 1))

        yield from trunk(mid, bottom - 1, bottom + 4, 1.4)
        yield from foliage(mid, top, bottom, outline, tint, wraps, .06, salt, snowy=not wraps)
        yield from ornaments(mid, top, bottom, outline, 16 if wraps else 9, small=True)


def spiral():
    """기둥만 세워 둔다. 나선은 매 프레임 swirl()이 그린다"""
    yield from trunk(COLS / 2, int(ROWS * .18), int(ROWS * .95), .6, 3)


def coil():
    """원뿔을 감는 점: (높이, 각도, 반지름, 기울기, 금색 띠인지, 글자, 아랫글자, 번호)"""
    for gold in (True, False):
        for i in range(1000):
            u = ((i + .5) / 1000) ** .6
            text, under = ("~=+-", "") if gold else ("xXvW%&", pick("xv*w", i + 7))
            yield (u, u ** .85 * 42 + math.pi * gold, COLS * (.012 + .36 * u), .5 + 3 * u,
                   gold, pick(text, i), under, i)


def swirl(frame, t):
    """띠 두 줄을 돌린다. 뒤쪽을 먼저 그려서 앞쪽 띠가 가리게 한다"""
    front = []
    for u, angle, radius, tilt, gold, char, under, i in ribbon:
        age = t - .5 - 5 * (1 - u)
        if age < 0:
            continue
        depth = math.cos(angle + t * 1.1)
        near, light = .65 + .35 * depth, .1
        rgb, bright = GOLD if gold else GREEN, near * (1.1 if gold else 1.25)
        if gold:
            light = max(.45 * near, .6 - age)
            if i % 20 < 3 and t > 7 + 2 * u:
                pulse = .6 + .4 * math.sin(t * 3.1 + i // 20)
                char, rgb, bright = "@", (RED, WARM, SILVER)[i // 20 % 3], near * pulse * 1.3
                light = 1.2 * near * pulse
        row = int(ROWS * (.18 + .7 * u) + depth * tilt)
        col = int(COLS / 2 + radius * math.sin(angle + t * 1.1))
        dots = [(row, col, char, shade(rgb, bright), light)]
        if under:
            dots.append((row + 1, col, under, shade(rgb, near * .8), .06))
        if depth > 0:
            front += dots
            continue
        for dot in dots:
            frame.put(*dot)
    for dot in front:
        frame.put(*dot)


# 모양마다: 칸을 만드는 함수, 꼭대기 별 (열, 행, 크기, 켜지는 시각)
SHAPES = {
    "classic": (classic, [(.5, .125, 1, 5.4)]),
    "layers": (layers, [(.5, .125, 1, 5.4)]),
    "spiral": (spiral, [(.5, .125, 1, 5.8)]),
    "branches": (branches, [(.5, .14, 1, 5.4)]),
    "forest": (forest, [(.2, .41, .55, 5.8), (.81, .33, .6, 6.2), (.5, .155, .85, 5.4)]),
}


def visible(tree, t):
    for cell in tree:
        if cell[5] <= t:
            yield cell


def glow(kind, pulse, fresh):
    return max(GLOW[kind] * (.15 + .85 * pulse), .6 * fresh)


def crown(frame, t, left, high, scale, born):
    """꼭대기 별: born에 켜지고 천천히 숨쉰다"""
    age = t - born
    if age < 0:
        return
    size, mid = max(2, ROWS / 14 * scale), COLS * left
    center, power = ROWS * high, min(1, age * 2)
    beat = .86 + .14 * math.sin(t * 2.4) + max(0, 1 - age)
    for row in range(int(center - size), int(center + size) + 1):
        for col in range(int(mid - 2 * size), int(mid + 2 * size) + 1):
            x, y = (col - mid) / 1.5, row - center
            far, angle = math.hypot(x, y), math.atan2(x, -y)
            point = abs((angle / (math.tau / 5) + .5) % 1 - .5) * 2
            edge = size * power * (1 - .56 * point)
            if far <= edge:
                char = "@" if far < edge * .4 else "#" if far < edge * .78 else "*"
                frame.put(row, col, char, shade((255, 212, 84), beat), .8 * power)


def christmas_tree(t):
    frame = Grid()
    snow.fill(frame, t)
    for row, col, char, rgb, kind, born, phase in visible(tree, t):
        age = t - born
        fresh = max(0, 1 - age / .55)
        pulse = 1
        if fresh == 0 and kind in STILL:
            frame.put(row, col, char, rgb, GLOW[kind])
            continue
        if kind == LIGHT:
            pulse = .5 + .5 * math.sin(t * 3.1 + phase)
            rgb = shade(rgb, .34 + .66 * pulse)
        elif kind == GARLAND:
            rgb = shade(rgb, .95 + .3 * math.sin(t * 2.2 + phase))
        if fresh > .35:
            char, rgb = "#" if kind == LEAF else char, (240, 248, 255)
        frame.put(row, col, char, rgb, glow(kind, pulse, fresh))
    if SHAPE == "spiral":
        swirl(frame, t)
    for star in SHAPES[SHAPE][1]:
        crown(frame, t, *star)
    return frame


def setup(shape, rows, cols):
    """(행, 열, 글자, 색, 종류, 생기는 시각, 위상) 목록과 띠, 눈을 준비"""
    global SHAPE, ROWS, COLS, tree, ribbon, snow
    SHAPE, ROWS, COLS = shape, rows, cols
    tree, ribbon, snow = list(SHAPES[shape][0]()), list(coil()), Winter()


def render(frame):
    """트루컬러 터미널용 문자열"""
    out, last = ["\x1b[H"], None
    for i, char in enumerate(frame.chars):
        if i and i % COLS == 0:
            out.append("\x1b[0m\x1b[K\n")
            last = None
        r, g, b = frame.rgb[i]
        k = min(1, frame.glow[i]) * .3
        style = (r, g, b, int(5 + r * k), int(7 + g * k), int(14 + b * k))
        if style != last:
            out.append("\x1b[38;2;%d;%d;%d;48;2;%d;%d;%dm" % style)
            last = style
        out.append(char)
    out.append("\x1b[0m")
    return "".join(out)


def main():
    import os, shutil, sys, time
    shape = sys.argv[1] if len(sys.argv) > 1 else "classic"
    if shape not in SHAPES:
        sys.exit("모양을 골라 주세요: " + ", ".join(SHAPES))
    os.system("")  # Windows 콘솔에서 ANSI 색 켜기
    size = shutil.get_terminal_size((100, 50))
    rows = max(24, min(66, size.lines - 1))
    setup(shape, rows, min(size.columns, rows * 2))
    sys.stdout.write("\x1b[?1049h\x1b[?25l\x1b[2J")
    start = time.perf_counter()
    try:
        while True:
            now = time.perf_counter()
            sys.stdout.write(render(christmas_tree((now - start) % LENGTH)))
            sys.stdout.flush()
            time.sleep(max(0, 1 / FPS - (time.perf_counter() - now)))
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write("\x1b[0m\x1b[?25h\x1b[?1049l")


if __name__ == "__main__":
    main()
