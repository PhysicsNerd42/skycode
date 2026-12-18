"""SkyCode sandbox harness.

Runs inside the sandbox. Reads one job as JSON on stdin:

    {"code": "...", "tests": [{"name": "...", "check": "..."}]}

Executes the student's code, captures printed output and matplotlib figures,
runs hidden test checks against the student's variables, and writes a single
JSON result after a marker line on the real stdout.
"""

import ast
import base64
import contextlib
import io
import json
import os
import signal
import socket
import sys
import time
import traceback

MARKER = "<<<SKYCODE_RESULT>>>"
STUDENT_FILE = "<your code>"
MAX_OUTPUT = 20_000
MAX_IMAGES = 6


class CappedWriter(io.TextIOBase):
    """A stdout replacement that stops storing text after MAX_OUTPUT chars."""

    def __init__(self, limit=MAX_OUTPUT):
        self.parts = []
        self.size = 0
        self.limit = limit
        self.truncated = False

    def writable(self):
        return True

    def write(self, s):
        if not isinstance(s, str):
            s = str(s)
        if self.size < self.limit:
            room = self.limit - self.size
            self.parts.append(s[:room])
            if len(s) > room:
                self.truncated = True
        else:
            self.truncated = True
        self.size += len(s)
        return len(s)

    def getvalue(self):
        return "".join(self.parts)


def link_data_files():
    """Put the course datasets next to the student's code, so pd.read_csv("ok_tornadoes.csv")
    works here as it will on their own computer with the file in the same folder."""
    src = os.environ.get("SKYCODE_DATA_DIR")
    if not src or not os.path.isdir(src):
        return
    for name in os.listdir(src):
        dest = os.path.join(os.getcwd(), name)
        if not os.path.exists(dest):
            try:
                os.symlink(os.path.join(src, name), dest)
            except OSError:
                pass


def map_mock_host():
    """In local dev there is no 'mockapi' DNS name; point it at localhost."""
    target = os.environ.get("SKYCODE_MOCKAPI_HOST")
    if not target:
        return
    real = socket.getaddrinfo

    def patched(host, *args, **kwargs):
        if host == "mockapi":
            host = target
        return real(host, *args, **kwargs)

    socket.getaddrinfo = patched


class RunTimeout(BaseException):
    """Raised by the wall-clock alarm. BaseException so `except Exception` can't swallow it."""


def start_alarm():
    seconds = float(os.environ.get("SKYCODE_TIMEOUT", "0") or 0)
    if seconds <= 0 or not hasattr(signal, "setitimer"):
        return

    def on_alarm(_signum, _frame):
        raise RunTimeout()

    signal.signal(signal.SIGALRM, on_alarm)
    signal.setitimer(signal.ITIMER_REAL, seconds)


def stop_alarm():
    if hasattr(signal, "setitimer"):
        signal.setitimer(signal.ITIMER_REAL, 0)


def no_input(*_args, **_kwargs):
    raise EOFError("input() is not available in SkyCode yet")


def describe_error(exc):
    """Turn an exception into a JSON-friendly dict focused on the student's code."""
    info = {"type": type(exc).__name__, "message": str(exc), "line": None, "code_line": None}
    if isinstance(exc, SyntaxError) and exc.filename == STUDENT_FILE:
        info["message"] = exc.msg
        info["line"] = exc.lineno
        info["code_line"] = (exc.text or "").rstrip("\n") or None
        info["offset"] = exc.offset
    else:
        frames = [f for f in traceback.extract_tb(exc.__traceback__) if f.filename == STUDENT_FILE]
        if frames:
            info["line"] = frames[-1].lineno
    tb_lines = traceback.format_exception(type(exc), exc, exc.__traceback__)
    # Keep only frames from the student's code (hide harness internals).
    kept = [tb_lines[0]] if tb_lines and tb_lines[0].startswith("Traceback") else []
    for chunk in tb_lines[1:]:
        if STUDENT_FILE in chunk or not chunk.startswith("  File"):
            kept.append(chunk)
    info["traceback"] = "".join(kept)[-4000:]
    return info


PLOTS = []  # Summaries of every figure, for tests. See describe_figure.


def _floats(seq):
    out = []
    for v in list(seq)[:2000]:
        try:
            out.append(float(v))
        except (TypeError, ValueError):
            out.append(str(v))
    return out


def describe_figure(fig):
    """Summarize a matplotlib figure as plain data so lesson tests can inspect it."""
    axes = []
    for ax in fig.get_axes():
        lines = [
            {"x": _floats(ln.get_xdata()), "y": _floats(ln.get_ydata()), "label": ln.get_label(),
             "color": ln.get_color(), "marker": str(ln.get_marker()), "linestyle": str(ln.get_linestyle())}
            for ln in ax.get_lines()
        ]
        bars = []
        for c in getattr(ax, "containers", []):
            if type(c).__name__ == "BarContainer":
                bars.append({"heights": [float(r.get_height()) for r in c.patches],
                             "widths": [float(r.get_width()) for r in c.patches],
                             "label": c.get_label()})
        scatters = []
        for coll in ax.collections:
            if type(coll).__name__ == "PathCollection":
                offs = coll.get_offsets()
                scatters.append({"x": _floats(o[0] for o in offs), "y": _floats(o[1] for o in offs),
                                 "label": coll.get_label()})
        legend = ax.get_legend()
        axes.append({
            "title": ax.get_title(),
            "xlabel": ax.get_xlabel(),
            "ylabel": ax.get_ylabel(),
            "lines": lines,
            "bars": bars,
            "scatters": scatters,
            "legend": [t.get_text() for t in legend.get_texts()] if legend else [],
            "xlim": _floats(ax.get_xlim()),
            "ylim": _floats(ax.get_ylim()),
            "aspect": str(ax.get_aspect()),
            "grid": any(gl.get_visible() for gl in ax.get_xgridlines() + ax.get_ygridlines()),
        })
    if hasattr(fig, "get_suptitle"):
        suptitle = fig.get_suptitle()
    else:  # matplotlib < 3.8
        suptitle = fig._suptitle.get_text() if getattr(fig, "_suptitle", None) else ""
    return {"suptitle": suptitle, "axes": axes}


def capture_figures(images):
    plt = sys.modules.get("matplotlib.pyplot")
    if plt is None:
        return
    for num in plt.get_fignums():
        fig = plt.figure(num)
        try:
            PLOTS.append(describe_figure(fig))
        except Exception:
            pass
        if len(images) >= MAX_IMAGES:
            continue
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=100, bbox_inches="tight")
        images.append(base64.b64encode(buf.getvalue()).decode("ascii"))
    plt.close("all")


def writable_mpl_config():
    """The image ships a pre-built font cache in a read-only folder. Matplotlib
    wants a writable config dir, so copy the cache to /tmp first. Done for every
    run, because libraries like MetPy import matplotlib even when the student's
    code never mentions it."""
    cfg = os.environ.get("MPLCONFIGDIR")
    if cfg and os.path.isdir(cfg) and not os.access(cfg, os.W_OK):
        import shutil
        import tempfile

        writable = os.path.join(tempfile.gettempdir(), "mpl")
        os.makedirs(writable, exist_ok=True)
        # Copy contents only (not permissions, which are read-only in the image).
        for root, _dirs, files in os.walk(cfg):
            dest = os.path.join(writable, os.path.relpath(root, cfg))
            os.makedirs(dest, exist_ok=True)
            for name in files:
                try:
                    shutil.copyfile(os.path.join(root, name), os.path.join(dest, name))
                except OSError:
                    pass
        os.environ["MPLCONFIGDIR"] = writable


def prepare_matplotlib(code, images):
    """Import pyplot only when the code mentions it (keeps simple runs fast)."""
    writable_mpl_config()
    if "matplotlib" not in code and "pyplot" not in code:
        return
    os.environ.setdefault("MPLBACKEND", "Agg")
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return

    def show(*_args, **_kwargs):
        capture_figures(images)

    plt.show = show


def called_names(code):
    """Names of functions called anywhere in the code (for tests)."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return set()
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                names.add(node.func.id)
            elif isinstance(node.func, ast.Attribute):
                names.add(node.func.attr)
    return names


def approx(a, b, tol=0.05):
    try:
        return abs(float(a) - float(b)) <= tol
    except (TypeError, ValueError):
        return False


def run_tests(tests, namespace, output, code):
    results = []
    calls = called_names(code)
    lines = [ln.strip() for ln in output.splitlines() if ln.strip()]
    for test in tests:
        env = dict(namespace)
        env.update(
            output=output,
            lines=lines,
            code=code,
            calls=calls,
            approx=approx,
            plots=PLOTS,
        )
        sink = CappedWriter()
        try:
            with contextlib.redirect_stdout(sink):
                exec(compile(test["check"], "<test>", "exec"), env)
            results.append({"name": test.get("name", ""), "passed": True, "message": None})
        except AssertionError as e:
            msg = str(e) or test.get("fail") or "Not quite yet."
            results.append({"name": test.get("name", ""), "passed": False, "message": msg})
        except Exception as e:  # student function crashed while being tested
            err = describe_error(e)
            msg = test.get("fail") or f"Your code raised {err['type']}: {err['message']}"
            results.append({"name": test.get("name", ""), "passed": False, "message": msg, "error": err})
    return results


def main():
    job = json.loads(sys.stdin.read() or "{}")
    code = job.get("code", "")
    tests = job.get("tests") or []
    # When checking, some lessons import the code like a module instead of running it as the main
    # program, so `if __name__ == "__main__":` blocks don't run.
    module_name = "student_code" if job.get("as_module") else "__main__"

    real_stdout = sys.stdout
    map_mock_host()
    link_data_files()

    images = []
    out = CappedWriter()
    namespace = {"__name__": module_name, "__builtins__": __builtins__}
    result = {"stdout": "", "error": None, "images": images, "tests": [], "truncated": False}

    start = time.perf_counter()
    start_alarm()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            import builtins

            builtins.input = no_input
            try:
                prepare_matplotlib(code, images)
                compiled = compile(code, STUDENT_FILE, "exec")
                exec(compiled, namespace)
            except SystemExit:
                pass
            except RunTimeout:
                raise
            except BaseException as e:  # noqa: BLE001 - we report everything
                result["error"] = describe_error(e)
            try:
                capture_figures(images)
            except Exception:
                pass

        if tests and result["error"] is None:
            result["tests"] = run_tests(tests, namespace, out.getvalue(), code)
    except RunTimeout:
        secs = int(float(os.environ.get("SKYCODE_TIMEOUT", "10")))
        result["error"] = {
            "type": "Timeout",
            "message": f"Your code ran longer than {secs} seconds and was stopped.",
            "line": None,
        }
        result["tests"] = []
    finally:
        stop_alarm()
    result["elapsed_ms"] = round((time.perf_counter() - start) * 1000)
    result["stdout"] = out.getvalue()
    result["truncated"] = out.truncated

    real_stdout.write("\n" + MARKER + json.dumps(result) + "\n")
    real_stdout.flush()


if __name__ == "__main__":
    main()
