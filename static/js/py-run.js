// Loaded only on pages with a ```python run block: a small terminal above the
// code. Python itself (py-worker.js) is fetched on the first click.
const text = document.getElementById("py-run").dataset;
const FONT = '"JetBrains Mono Variable", "JetBrains Mono", ui-monospace, Menlo, Consolas, monospace';
const FG = 0xd3d9d5, BG = 0x05070e;
const BASE16 = [0x1c2027, 0xe06c75, 0x98c379, 0xe5c07b, 0x61afef, 0xc678dd, 0x56b6c2, 0xd3d9d5,
  0x5e6b66, 0xff7b86, 0xb5e890, 0xffd68a, 0x7cc4ff, 0xdd8ff2, 0x6fd3df, 0xffffff];

const css = (c) => "#" + c.toString(16).padStart(6, "0");
const isWide = (c) => c >= 0x1100 && (c <= 0x115f || (c >= 0x2e80 && c <= 0xa4cf) || (c >= 0xac00 && c <= 0xd7a3) ||
  (c >= 0xf900 && c <= 0xfaff) || (c >= 0xfe30 && c <= 0xfe6f) || (c >= 0xff00 && c <= 0xff60) || (c >= 0x1f300 && c <= 0x1faff));

function color256(n) {
  if (n < 16) return BASE16[n];
  if (n > 231) return (8 + (n - 232) * 10) * 0x010101;
  const level = (v) => (v ? 55 + v * 40 : 0);
  n -= 16;
  return (level((n / 36) | 0) << 16) | (level(((n / 6) | 0) % 6) << 8) | level(n % 6);
}

// The part of a VT terminal that scripts use: colours, cursor moves, erasing,
// scrolling and the alternate screen.
class Screen {
  constructor(cols, rows) {
    this.cols = cols;
    this.rows = rows;
    this.size = cols * rows;
    this.chars = new Array(this.size).fill(" ");
    this.fg = new Uint32Array(this.size).fill(FG);
    this.bg = new Uint32Array(this.size).fill(BG);
    this.x = this.y = 0;
    this.saved = null;
    this.rest = "";
    this.reset();
  }

  reset() {
    this.f = FG;
    this.b = BG;
    this.inverse = false;
  }

  clear(from, to) {
    this.chars.fill(" ", from, to);
    this.fg.fill(FG, from, to);
    this.bg.fill(this.b, from, to);
  }

  newline() {
    if (++this.y < this.rows) return;
    this.y = this.rows - 1;
    this.chars.copyWithin(0, this.cols);
    this.fg.copyWithin(0, this.cols);
    this.bg.copyWithin(0, this.cols);
    this.clear(this.size - this.cols, this.size);
  }

  put(ch) {
    const width = isWide(ch.codePointAt(0)) ? 2 : 1;
    if (this.x + width > this.cols) {
      this.x = 0;
      this.newline();
    }
    const i = this.y * this.cols + this.x;
    for (let k = 0; k < width; k++) {
      this.chars[i + k] = k ? "" : ch;
      this.fg[i + k] = this.inverse ? this.b : this.f;
      this.bg[i + k] = this.inverse ? this.f : this.b;
    }
    this.x += width;
  }

  write(s) {
    s = this.rest + s;
    this.rest = "";
    for (let i = 0; i < s.length; i++) {
      const c = s.charCodeAt(i);
      if (c === 27) {
        const end = this.escape(s, i);
        if (end < 0) {
          this.rest = s.slice(i);
          return;
        }
        i = end;
      } else if (c === 10) {
        this.x = 0;
        this.newline();
      } else if (c === 13) this.x = 0;
      else if (c === 8) this.x = Math.max(0, this.x - 1);
      else if (c === 9) this.x = Math.min(this.cols - 1, (this.x | 7) + 1);
      else if (c >= 32) {
        const ch = String.fromCodePoint(s.codePointAt(i));
        this.put(ch);
        i += ch.length - 1;
      }
    }
  }

  // Handles the sequence at `i`; returns its last index, -1 when it is cut off.
  escape(s, i) {
    if (i + 1 >= s.length) return -1;
    if (s[i + 1] !== "[") return i + 1;
    let j = i + 2;
    while (j < s.length && s.charCodeAt(j) < 0x40) j++;
    if (j >= s.length) return -1;
    const args = s.slice(i + 2, j);
    if (args[0] === "?") this.mode(args.slice(1), s[j] === "h");
    else this.control(s[j], args.split(";").map(Number));
    return j;
  }

  mode(id, on) {
    if (id !== "1049") return;
    if (on) {
      this.saved = [this.chars.slice(), this.fg.slice(), this.bg.slice(), this.x, this.y];
      this.clear(0, this.size);
    } else if (this.saved) {
      [this.chars, this.fg, this.bg, this.x, this.y] = this.saved;
      this.saved = null;
    }
  }

  control(cmd, a) {
    const n = a[0] || 1, at = this.y * this.cols + this.x;
    if (cmd === "m") this.style(a);
    else if (cmd === "H" || cmd === "f") {
      this.y = n - 1;
      this.x = (a[1] || 1) - 1;
    } else if (cmd === "A") this.y -= n;
    else if (cmd === "B") this.y += n;
    else if (cmd === "C") this.x += n;
    else if (cmd === "D") this.x -= n;
    else if (cmd === "G") this.x = n - 1;
    else if (cmd === "J") this.clear(a[0] ? 0 : at, a[0] === 1 ? at + 1 : this.size);
    else if (cmd === "K") {
      const row = this.y * this.cols;
      this.clear(a[0] ? row : at, a[0] === 1 ? at + 1 : row + this.cols);
    }
    if (cmd === "m") return;
    this.x = Math.max(0, Math.min(this.cols - (cmd === "K" ? 0 : 1), this.x));
    this.y = Math.max(0, Math.min(this.rows - 1, this.y));
  }

  style(a) {
    for (let i = 0; i < a.length; i++) {
      const n = a[i];
      if (n === 0) this.reset();
      else if (n === 7) this.inverse = true;
      else if (n === 27) this.inverse = false;
      else if (n === 39) this.f = FG;
      else if (n === 49) this.b = BG;
      else if (n >= 30 && n <= 37) this.f = BASE16[n - 30];
      else if (n >= 40 && n <= 47) this.b = BASE16[n - 40];
      else if (n >= 90 && n <= 97) this.f = BASE16[n - 82];
      else if (n >= 100 && n <= 107) this.b = BASE16[n - 92];
      else if (n === 38 || n === 48) {
        const rgb = a[i + 1] === 2;
        const c = rgb ? (a[i + 2] << 16) | (a[i + 3] << 8) | a[i + 4] : color256(a[i + 2] || 0);
        if (n === 38) this.f = c;
        else this.b = c;
        i += rgb ? 4 : 2;
      }
    }
  }
}

// Two stacked canvases: cell backgrounds at one pixel per cell, stretched by
// CSS, and the glyphs, where only the cells that changed are drawn again.
class Painter {
  constructor(box, screen, glow) {
    this.s = screen;
    this.box = box;
    const layer = (name) => {
      const c = document.createElement("canvas");
      c.className = name;
      c.setAttribute("aria-hidden", "true");
      box.append(c);
      return c;
    };
    this.back = layer(glow ? "py-back glow" : "py-back");
    this.back.width = screen.cols;
    this.back.height = screen.rows;
    this.backCtx = this.back.getContext("2d");
    this.pixels = this.backCtx.createImageData(screen.cols, screen.rows);
    this.front = layer("py-front");
    this.ctx = this.front.getContext("2d");
    this.frame = 0;
    new ResizeObserver(() => this.fit()).observe(box);
    document.fonts.load(`16px ${FONT}`).then(() => this.fit(true));
  }

  fit(force) {
    const dpr = Math.min(3, window.devicePixelRatio || 1);
    const w = Math.max(1, Math.round((this.box.clientWidth * dpr) / this.s.cols));
    const h = Math.max(1, Math.round((this.box.clientHeight * dpr) / this.s.rows));
    if (!force && w === this.w && h === this.h) return;
    this.w = w;
    this.h = h;
    this.front.width = w * this.s.cols;
    this.front.height = h * this.s.rows;
    this.ctx.font = `100px ${FONT}`;
    this.ctx.font = `${(100 * w) / this.ctx.measureText("0").width}px ${FONT}`;
    this.ctx.textBaseline = "middle";
    this.old = null;
    this.request();
  }

  request() {
    if (!this.frame) this.frame = requestAnimationFrame(() => this.paint());
  }

  paint() {
    this.frame = 0;
    const { s, ctx, w, h, pixels } = this;
    if (!w) return;
    const old = this.old;
    let style = -1;
    for (let i = 0, p = 0; i < s.size; i++, p += 4) {
      const b = s.bg[i];
      pixels.data[p] = b >> 16;
      pixels.data[p + 1] = (b >> 8) & 255;
      pixels.data[p + 2] = b & 255;
      pixels.data[p + 3] = 255;
      if (old && old.chars[i] === s.chars[i] && old.fg[i] === s.fg[i]) continue;
      const x = (i % s.cols) * w, y = ((i / s.cols) | 0) * h, ch = s.chars[i];
      if (ch === "") continue;
      ctx.clearRect(x, y, s.chars[i + 1] === "" ? 2 * w : w, h);
      if (ch === " ") continue;
      if (s.fg[i] !== style) ctx.fillStyle = css((style = s.fg[i]));
      ctx.fillText(ch, x, y + h / 2);
    }
    this.backCtx.putImageData(pixels, 0, 0);
    this.old = { chars: s.chars.slice(), fg: s.fg.slice() };
  }
}

function element(tag, className, content) {
  const e = document.createElement(tag);
  e.className = className;
  if (content) e.textContent = content;
  return e;
}

function setup(block) {
  const { name, args, poster: posters } = block.dataset;
  const cols = +block.dataset.cols, rows = +block.dataset.rows;
  const source = block.querySelector("pre.code code").textContent;
  const poster = block.querySelector(".py-poster");

  const term = element("div", "py-term");
  const bar = element("div", "py-bar");
  const status = element("span", "py-status", text.hint);
  status.setAttribute("role", "status");
  const button = element("button", "py-btn", text.run);
  button.type = "button";
  bar.append(element("span", "py-name", name), status, button);
  const screen = element("div", "py-screen");
  screen.style.setProperty("--cols", cols);
  screen.style.setProperty("--rows", rows);
  if (poster) screen.append(poster);
  const start = element("button", "py-start");
  start.type = "button";
  start.setAttribute("aria-label", `${text.run}: ${name}`);
  screen.append(start);
  term.append(bar, screen);
  block.prepend(term);

  // `worker` stays alive between runs, so only the first one waits for Python.
  let worker = null, running = false, id = 0, watchdog = 0;
  let onScreen = true, canPause = false, loaded = false, arg = args ? args.split(",")[0] : null;

  // Out of sight: sleep, or stop where the browser cannot suspend the script.
  function pause() {
    const paused = document.hidden || !onScreen;
    if (paused && running && loaded && !canPause) stop();
    else worker?.postMessage({ type: "pause", paused });
  }
  new IntersectionObserver(([e]) => {
    onScreen = e.isIntersecting;
    pause();
  }).observe(screen);
  document.addEventListener("visibilitychange", pause);

  function kill() {
    clearTimeout(watchdog);
    // A killed worker can still report an error seconds later: stop listening.
    if (worker) worker.onmessage = worker.onerror = null;
    worker?.terminate();
    worker = null;
    loaded = false;
  }

  function idle(message) {
    running = false;
    button.textContent = text.run;
    term.classList.remove("running", "loading");
    status.textContent = message || "";
  }

  // Ctrl+C where the script can receive it; a script that ignores it is killed.
  function stop() {
    id++;
    idle();
    if (!loaded || !canPause) return kill();
    worker.postMessage({ type: "stop" });
    clearTimeout(watchdog);
    watchdog = setTimeout(kill, 1000);
  }

  function launch(current, terminal, painter) {
    if (!worker) worker = new Worker(new URL("py-worker.js", import.meta.url), { type: "module" });
    worker.onerror = () => {
      kill();
      idle(text.failed);
    };
    worker.onmessage = ({ data }) => {
      if (data.type === "end" || data.id === current) clearTimeout(watchdog);
      if (data.id !== current || current !== id) return;
      if (data.type === "out") {
        terminal.write(data.text);
        painter.request();
      } else if (data.type === "ready") {
        loaded = true;
        canPause = data.canPause;
        term.classList.remove("loading");
        term.classList.add("started");
        status.textContent = "";
        pause();
      } else {
        if (data.type === "failed") kill();
        idle(data.type === "failed" ? text.failed : "");
      }
    };
    worker.postMessage({ type: "run", id: current, source, name, args: arg ? [arg] : [], cols, rows });
    pause();
  }

  function run() {
    if (running) stop();
    const current = ++id;
    screen.querySelectorAll("canvas").forEach((c) => c.remove());
    const terminal = new Screen(cols, rows);
    const painter = new Painter(screen, terminal, "glow" in block.dataset);
    running = true;
    term.classList.remove("started");
    term.classList.add("running", "loading");
    button.textContent = text.stop;
    status.textContent = loaded ? "" : text.loading;
    launch(current, terminal, painter);
    // The previous script never let go: start over with a fresh worker.
    if (loaded) {
      clearTimeout(watchdog);
      watchdog = setTimeout(() => {
        kill();
        status.textContent = text.loading;
        launch(current, terminal, painter);
      }, 1000);
    }
  }

  button.addEventListener("click", () => (running ? stop() : run()));
  start.addEventListener("click", () => {
    button.focus({ preventScroll: true });
    run();
  });

  if (!args) return;
  const tabs = element("div", "py-tabs");
  for (const a of args.split(",")) {
    const tab = element("button", "py-tab", a);
    tab.type = "button";
    tab.setAttribute("aria-pressed", a === arg);
    tab.addEventListener("click", () => {
      arg = a;
      for (const t of tabs.children) t.setAttribute("aria-pressed", t === tab);
      if (poster && posters) poster.src = posters.replace("*", a);
      if (worker) return run();
      screen.querySelectorAll("canvas").forEach((c) => c.remove());
      term.classList.remove("started");
    });
    tabs.append(tab);
  }
  bar.after(tabs);
}

document.querySelectorAll(".pyrun").forEach(setup);
