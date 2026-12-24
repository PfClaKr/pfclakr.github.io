// Runs one Python script with Pyodide, off the page's thread, so an endless
// loop never freezes the post. Stopping it is worker.terminate() in py-run.js.
const PYODIDE = "https://cdn.jsdelivr.net/npm/pyodide@314.0.8/";

// The script's stdout goes to the page; time.sleep() really waits (instead of
// spinning) where the browser can suspend WebAssembly.
const RUNNER = `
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
    if can_run_sync():
        run_sync(term_sleep(seconds * 1000))
    else:
        spin(seconds)

sys.stdout = sys.stderr = Terminal()
sys.stdin = io.StringIO()
time.sleep = sleep
os.environ.update(COLUMNS=str(term_cols), LINES=str(term_rows), TERM="xterm-256color", COLORTERM="truecolor")
sys.argv = [term_name]
term_ready(can_run_sync())
try:
    exec(compile(term_source, term_name, "exec"), {"__name__": "__main__", "__file__": term_name})
except SystemExit:
    pass
except BaseException as e:
    traceback.print_exception(e.with_traceback(e.__traceback__.tb_next))
term_flush()
`;

let buffer = "", last = 0, paused = false, wake = null;

function flush() {
  if (buffer) postMessage({ type: "out", text: buffer });
  buffer = "";
  last = performance.now();
}

function write(s) {
  buffer += s;
  if (performance.now() - last > 50) flush();
}

async function sleep(ms) {
  await new Promise((r) => setTimeout(r, ms));
  if (paused) await new Promise((r) => (wake = r));
}

onmessage = async ({ data }) => {
  if ("paused" in data) {
    paused = data.paused;
    if (!paused && wake) wake = void wake();
    return;
  }
  let py;
  try {
    const { loadPyodide } = await import(PYODIDE + "pyodide.mjs");
    py = await loadPyodide({ indexURL: PYODIDE });
  } catch (e) {
    postMessage({ type: "failed", text: String(e) });
    return;
  }
  const globals = {
    term_write: write, term_flush: flush, term_sleep: sleep,
    term_ready: (canPause) => postMessage({ type: "ready", canPause }),
    term_cols: data.cols, term_rows: data.rows, term_name: data.name, term_source: data.source,
  };
  for (const [k, v] of Object.entries(globals)) py.globals.set(k, v);
  await py.runPythonAsync(RUNNER).catch((e) => write(String(e)));
  flush();
  postMessage({ type: "end" });
};
