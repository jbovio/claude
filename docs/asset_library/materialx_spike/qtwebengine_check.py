"""MaterialX spike: open a prototype page in Maya's QtWebEngine (the engine of
the stage_maya panel) and report what happened.

    "C:/Program Files/Autodesk/Maya2025/bin/mayapy.exe" qtwebengine_check.py <url> <out.json> [shot.png] [timeout_s]

Shows a plain QWebEngineView (default settings, as stage_maya does) for a few
seconds, then writes JSON: Qt / Chromium versions, WebGL2 / WebGPU / import
map support, the page's window.SPIKE (three_loader.html), the console
messages and the load time. Needs the spike server (serve.py) running.
Uses PySide6 (Maya 2025+) or PySide2 (Maya 2024).
"""
import json
import sys
import time

try:
    from PySide6 import QtCore, QtWidgets
    from PySide6.QtWebEngineCore import QWebEnginePage
    from PySide6.QtWebEngineWidgets import QWebEngineView
    QT = 6
except ImportError:
    from PySide2 import QtCore, QtWidgets
    from PySide2.QtWebEngineWidgets import QWebEnginePage, QWebEngineView
    QT = 5

url, out_path = sys.argv[1], sys.argv[2]
shot = sys.argv[3] if len(sys.argv) > 3 else None
timeout = float(sys.argv[4]) if len(sys.argv) > 4 else 60.0

QtCore.QCoreApplication.setAttribute(QtCore.Qt.AA_ShareOpenGLContexts)
app = QtWidgets.QApplication(sys.argv[:1])
console = []


class Page(QWebEnginePage):
    def javaScriptConsoleMessage(self, level, message, line, source):
        console.append("%s %s (%s:%s)" % (str(level).split(".")[-1], message, source.rsplit("/", 1)[-1], line))


view = QWebEngineView()
view.setPage(Page(view))
view.resize(800, 600)
view.setWindowTitle("MaterialX spike - QtWebEngine check")
view.show()

PROBE = """JSON.stringify({
  ua: navigator.userAgent,
  webgl2: (window.__spikeWebgl2 ??= !!document.createElement('canvas').getContext('webgl2')),
  webgpu: !!navigator.gpu,
  importmap: !!(HTMLScriptElement.supports && HTMLScriptElement.supports('importmap')),
  spike: window.SPIKE ? {ok: window.SPIKE.ok, backend: window.SPIKE.backend, timings: window.SPIKE.timings,
                          errors: window.SPIKE.errors, mats: window.SPIKE.mtlxMaterials,
                          computed: window.SPIKE.computed, revision: window.SPIKE.revision,
                          loadMs: window.SPIKE.loadMs, error: window.SPIKE.error,
                          info: window.SPIKE.info} : null
})"""

state = {"t0": time.time(), "loaded": None, "result": None, "done": False}


def finish(reason):
    if state["done"]:
        return
    state["done"] = True
    if shot:
        view.grab().save(shot)
    out = {"qt": QtCore.qVersion(), "binding": "PySide%d" % QT, "url": url, "reason": reason,
           "load_ok": state["loaded"], "seconds": round(time.time() - state["t0"], 2),
           "probe": state["result"], "console": console[:60]}
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    app.quit()


def got(value):
    try:
        state["result"] = json.loads(value) if value else None
    except Exception:
        state["result"] = {"raw": value}
    spike = (state["result"] or {}).get("spike") or {}
    if spike.get("ok") or spike.get("errors") or spike.get("error"):
        QtCore.QTimer.singleShot(1500, lambda: finish("page finished"))   # let a frame or two draw


def poll():
    if state["done"]:
        return
    if time.time() - state["t0"] > timeout:
        finish("timeout")
        return
    try:
        # PySide6 6.5 and PySide2 5.15: runJavaScript(script, worldId, callback)
        view.page().runJavaScript(PROBE, 0, got)
    except Exception as exc:  # never leave the event loop running forever
        console.append("check script error: %s" % exc)
        finish("check script error")
        return
    QtCore.QTimer.singleShot(500, poll)


# hard stop, whatever happens in the page or above
QtCore.QTimer.singleShot(int((timeout + 10) * 1000), lambda: finish("hard timeout"))


view.loadFinished.connect(lambda ok: state.update(loaded=ok))
view.load(QtCore.QUrl(url))
QtCore.QTimer.singleShot(500, poll)
app.exec() if QT == 6 else app.exec_()
