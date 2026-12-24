// Runs Python scripts with Pyodide, off the page's thread, so an endless loop
// never freezes the post. One worker runs one script at a time.
const PYODIDE = "https://cdn.jsdelivr.net/npm/pyodide@314.0.8/";

// stdout goes to the page. Where the browser can suspend WebAssembly,
// time.sleep() really waits, and is where pausing and Ctrl+C take effect.
const SETUP = `
import io, os, sys, time, traceback
from pyodide.ffi import can_run_sync, run_sync

class Terminal(io.TextIOBase):
    def write(self, s):
        term_write(s)
        return len(s)
    def flush(self):
        term_flush()
    def isatty(self):
        return True

def sleep(seconds, spin=time.sleep):
    term_flush()
    if not can_run_sync():
        spin(seconds)
    elif run_sync(term_sleep(seconds * 1000)):
        raise KeyboardInterrupt

def run_script(source, name, args, cols, rows):
    term_ready(can_run_sync())
    sys.stdout = sys.stderr = Terminal()
    sys.stdin = io.StringIO()
    sys.argv = [name, *args]
    os.environ.update(COLUMNS=str(cols), LINES=str(rows), TERM="xterm-256color", COLORTERM="truecolor")
    try:
        exec(compile(source, name, "exec"), {"__name__": "__main__", "__file__": name})
    except SystemExit as e:
        if isinstance(e.code, str):
            print(e.code)
    except BaseException as e:
        traceback.print_exception(e.with_traceback(e.__traceback__.tb_next))
    term_flush()

time.sleep = sleep
`;

let python = null, job = null, next = null;
let paused = false, interrupted = false, wake = () => {};
let buffer = "", last = 0;

function flush() {
  if (buffer) postMessage({ type: "out", id: job.id, text: buffer });
  buffer = "";
  last = performance.now();
}

function write(s) {
  buffer += s;
  if (performance.now() - last > 50) flush();
}

// Resolves to true when the script was interrupted meanwhile. Always yields
// once, so a script running behind schedule still hears the page.
async function sleep(ms) {
  const until = performance.now() + ms;
  do {
    await new Promise((resolve) => {
      wake = resolve;
      if (!paused) setTimeout(resolve, until - performance.now());
    });
  } while (!interrupted && (paused || performance.now() < until - 2)); // timers round down
  return interrupted;
}

async function load() {
  const { loadPyodide } = await import(PYODIDE + "pyodide.mjs");
  const py = await loadPyodide({ indexURL: PYODIDE });
  py.globals.set("term_write", write);
  py.globals.set("term_flush", flush);
  py.globals.set("term_sleep", sleep);
  py.globals.set("term_ready", (canPause) => postMessage({ type: "ready", id: job.id, canPause }));
  py.runPython(SETUP);
  return py;
}

async function work() {
  while (next) {
    [job, next, interrupted] = [next, null, false];
    try {
      python = python || (await load());
    } catch (e) {
      postMessage({ type: "failed", id: job.id, text: String(e) });
      break;
    }
    python.globals.set("job", python.toPy([job.source, job.name, job.args, job.cols, job.rows]));
    await python.runPythonAsync("run_script(*job)").catch((e) => write(String(e)));
    flush();
    postMessage({ type: "end", id: job.id });
  }
  job = null;
}

onmessage = ({ data }) => {
  if (data.type === "pause") paused = data.paused;
  else interrupted = true;
  if (data.type === "run") next = data;
  wake();
  if (next && !job) work();
};
