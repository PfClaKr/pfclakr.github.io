"""ASCII 크리스마스 트리 (표준 라이브러리만 사용)
실행: python3 christmas.py   종료: Ctrl+C"""
import math

FPS, LENGTH = 60, 20
COLS, ROWS = 98, 66

GREEN, GOLD, RED = (52, 158, 88), (236, 186, 72), (226, 42, 58)
WARM, SILVER, WOOD = (255, 236, 196), (206, 218, 240), (188, 116, 62)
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


def outline(u):
    """높이 u(0=꼭대기, 1=밑단)에서 나무 반폭"""
    tier = u * 5 % 1
    return COLS * (.022 + .325 * u ** .9) * (.88 + .17 * tier)


def build():
    """(행, 열, 글자, 색, 종류, 생기는 시각, 위상) 목록"""
    cells, mid = [], COLS / 2
    top, bottom = int(ROWS * .18), int(ROWS * .87)
    span = bottom - top

    for row in range(bottom - 2, int(ROWS * .95)):
        half = 2.4 + 1.4 * (row > ROWS * .92)
        for col in range(int(mid - half), int(mid + half) + 1):
            n = row * 17 + col
            cells.append((row, col, pick("HHH|", n), shade(WOOD, .7 + .4 * noise(n)), TRUNK, 0, 0))

    for row in range(top, bottom + 1):
        u = (row - top) / span
        for col in range(COLS):
            n, side = row * 211 + col, (col - mid) / outline(u)
            if abs(side) > .9 + .16 * noise(n):
                continue
            if u > .96 and noise(n + 9) < .45:
                continue
            light = (.62 + .6 * noise(n + 1)) * (1.08 - .3 * side) * (1.1 - .3 * abs(side))
            born = .5 + 4.6 * (1 - u) + .3 * noise(n + 2)
            cells.append((row, col, pick("xXvVxWw%&*", n + 3), shade(GREEN, light), LEAF, born, noise(n + 4) * 6.28))

            wrap = (u * 6.2 - .32 * side * (1 - .5 * side * side)) % 1
            if u > .1 and wrap < 1.15 / (span / 6.2):
                cells.append((row, col, pick("~+=-~o", n + 5), shade(GOLD, .7 + .35 * noise(n + 6)), GARLAND,
                              6 + 2.4 * u + .4 * side, noise(n + 7) * 6.28))
            elif noise(n + 8) < .05:
                cells.append((row, col, pick("@@*", n), WARM, LIGHT, 9.2 + 1.6 * noise(n + 10), noise(n + 11) * 6.28))

    for i in range(26):
        u = .12 + .82 * (i / 25) ** .8
        side = 1.64 * ((i * .618 + .2) % 1) - .82
        row, col = int(top + u * span), int(mid + side * outline(u))
        rgb, size = (RED, GOLD, SILVER, RED, GOLD)[i % 5], 3 + (u > .45)
        for k in range(size * 2):
            char, lit = ("@", 1.12) if k < size else ("O", .82)
            cells.append((row + k // size, col + k % size - 1, char, shade(rgb, lit), BALL, 7.6 + 2 * noise(i * 3), i))
    return cells


def visible(tree, t):
    for cell in tree:
        if cell[5] <= t:
            yield cell


def glow(kind, pulse, fresh):
    return max(GLOW[kind] * (.15 + .85 * pulse), .6 * fresh)


def crown(frame, t):
    """꼭대기 별: 5.4초에 켜지고 천천히 숨쉰다"""
    age = t - 5.4
    if age < 0:
        return
    size, mid = max(3, ROWS / 14), COLS / 2
    center, power = ROWS * .125, min(1, age * 2)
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
    crown(frame, t)
    return frame


def resize(rows, cols):
    global ROWS, COLS, tree, snow
    ROWS, COLS = rows, cols
    tree, snow = build(), Winter()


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
    os.system("")  # Windows 콘솔에서 ANSI 색 켜기
    size = shutil.get_terminal_size((100, 50))
    rows = max(24, min(66, size.lines - 1))
    resize(rows, min(size.columns, rows * 2))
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


tree, snow = build(), Winter()

if __name__ == "__main__":
    main()
