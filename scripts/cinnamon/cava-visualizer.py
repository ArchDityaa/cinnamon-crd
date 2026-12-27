#!/usr/bin/env python3
"""Cava desktop visualizer (kartu Catppuccin Macchiato) di pojok kiri bawah.

Cava diberi input audio sintetis lewat FIFO supaya selalu bergerak meskipun
tidak ada lagu yang diputar. Output raw ASCII dari cava digambar ulang dengan
GTK3 + Cairo sebagai kartu rounded yang senada dengan Conky.
"""
import os
import sys
import math
import time
import fcntl
import signal
import subprocess
import threading

import numpy as np
import warnings
import gi

warnings.filterwarnings("ignore", category=DeprecationWarning)

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, Gdk, Pango, PangoCairo, GLib  # noqa: E402
import cairo  # noqa: E402

# ---------------------------------------------------------------- geometry
W, H = 308, 142
MARGIN_X = 28
MARGIN_BOTTOM = 28
BARS = 28

FIFO = "/tmp/cava-visualizer.fifo"
LOCK_PATH = "/tmp/cava-visualizer.lock"
CAVA_CONF = os.path.expanduser("~/.config/cava/config")
CAVA_BIN = "/usr/bin/cava"

# ---------------------------------------------------------------- palette
def rgb(hex_color):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


PALETTE = [
    "#c6a0f6",  # mauve
    "#f5bde6",  # pink
    "#f5a97f",  # peach
    "#eed49f",  # yellow
    "#a6da95",  # green
    "#8bd5ca",  # teal
    "#91d7e3",  # sky
    "#8aadf4",  # blue
    "#b7bdf8",  # lavender
]
PALETTE_RGB = [rgb(c) for c in PALETTE]


def palette_color(u):
    u = max(0.0, min(1.0, u)) * (len(PALETTE_RGB) - 1)
    i = min(int(u), len(PALETTE_RGB) - 2)
    f = u - i
    a, b = PALETTE_RGB[i], PALETTE_RGB[i + 1]
    return tuple(a[k] + (b[k] - a[k]) * f for k in range(3))


# ---------------------------------------------------------------- synth audio
SR = 44100
BEAT = 0.5                 # 120 BPM
BAR_DUR = 4 * BEAT         # 2 detik per akor
CHORDS = [
    (110.00, (220.00, 261.63, 329.63, 440.00)),   # Am
    (87.31,  (174.61, 220.00, 261.63, 329.63)),   # Fmaj7
    (130.81, (261.63, 329.63, 392.00, 493.88)),   # Cmaj7
    (98.00,  (196.00, 246.94, 293.66, 392.00)),   # G
]
LOOP = BAR_DUR * len(CHORDS)
NOTE_MAT = np.array([c[1] for c in CHORDS])
ROOT_ARR = np.array([c[0] for c in CHORDS])
ARP_PAT = np.array([0, 1, 2, 3, 2, 1, 3, 2])
ARP_OCT = np.array([2, 4, 2, 4, 2, 4, 2, 4])
_rng = np.random.default_rng(7)


def synth_chunk(n0, n):
    """Menghasilkan n frame PCM stereo 16-bit berisi pola musik sintetis."""
    t = (n0 + np.arange(n, dtype=np.float64)) / SR
    tl = np.mod(t, LOOP)
    ci = (np.floor(tl / BAR_DUR).astype(np.int64)) % len(CHORDS)
    tc = np.mod(tl, BAR_DUR)
    tb = np.mod(t, BEAT)
    white = _rng.standard_normal(n)
    hp = np.diff(white, prepend=white[0])  # aksen frekuensi tinggi

    # pink-ish noise: energi merata per oktaf supaya bar tengah/atas seimbang
    sp = np.fft.rfft(white)
    fr = np.fft.rfftfreq(n, 1.0 / SR)
    fr[0] = fr[1]
    pink = np.fft.irfft(sp / np.sqrt(fr), n)
    pink /= (np.std(pink) + 1e-9)

    # kick tiap beat
    kick_phase = 2.0 * np.pi * (48.0 * tb + (115.0 / 38.0) * (1.0 - np.exp(-38.0 * tb)))
    kick = 0.50 * np.exp(-tb * 26.0) * np.sin(kick_phase)

    # snare di beat 2 & 4
    beat_idx = np.floor(t / BEAT).astype(np.int64) % 4
    snare_mask = ((beat_idx == 1) | (beat_idx == 3)).astype(np.float64)
    snare = 0.17 * snare_mask * np.exp(-tb * 20.0) * (
        0.75 * white + 0.65 * np.sin(2.0 * np.pi * 185.0 * tb)
    )

    # hi-hat tiap 1/8
    th = np.mod(t, 0.25)
    hats = 0.11 * np.exp(-th * 85.0) * hp

    # bass mengikuti akar akor
    root = ROOT_ARR[ci]
    bass_env = (
        np.clip(tc / 0.02, 0.0, 1.0)
        * np.clip((BAR_DUR - tc) / 0.06, 0.0, 1.0)
        * (0.62 + 0.38 * np.exp(-tb * 4.0))
    )
    bass = 0.30 * bass_env * (
        np.sin(2.0 * np.pi * root * tc) + 0.30 * np.sin(4.0 * np.pi * root * tc)
    )

    # pad akor (dengan oktaf tambahan supaya bar tengah ikut hidup)
    pad = np.zeros(n)
    for k, (_, notes) in enumerate(CHORDS):
        m = ci == k
        if not np.any(m):
            continue
        tcc = tc[m]
        penv = np.clip(tcc / 0.30, 0.0, 1.0) * np.clip((BAR_DUR - tcc) / 0.40, 0.0, 1.0)
        s = np.zeros(tcc.shape[0])
        for f in notes:
            s += (
                np.sin(2.0 * np.pi * f * tcc)
                + 0.55 * np.sin(4.0 * np.pi * f * tcc)
                + 0.22 * np.sin(8.0 * np.pi * f * tcc)
                + 0.25 * np.sin(2.0 * np.pi * f * 1.004 * tcc)
            )
        pad[m] = s * penv * 0.070

    # arpeggio 1/16
    step = np.floor(t / 0.125).astype(np.int64) % len(ARP_PAT)
    ta = np.mod(t, 0.125)
    f_arp = NOTE_MAT[ci, ARP_PAT[step]] * ARP_OCT[step]
    ph = 2.0 * np.pi * f_arp * ta
    arp_env = (1.0 - np.exp(-ta * 450.0)) * np.exp(-ta * 15.0)
    arp = 0.26 * arp_env * (
        np.sin(ph) + 0.35 * np.sin(2.0 * ph) + 0.15 * np.sin(3.0 * ph)
    )

    # kilau halus di frecuencia menengah-atas
    shimmer = 0.036 * pink * (0.65 + 0.35 * np.sin(2.0 * np.pi * 0.25 * t))

    mix = kick + snare + hats + bass + pad + arp + shimmer
    sig = np.tanh(mix * 0.95) * 0.86
    pcm = (sig * 32767.0).astype("<i2")
    return np.stack((pcm, pcm), axis=1).tobytes()


class Generator(threading.Thread):
    def __init__(self, stop_evt):
        super().__init__(daemon=True)
        self.stop_evt = stop_evt

    def run(self):
        try:
            fd = os.open(FIFO, os.O_WRONLY)
        except OSError:
            return
        n = 0
        chunk = 1024
        # Beri sedikit lead (~0.12 dtk) supaya cava punya buffer, lalu kejar
        # jadwal real-time agar sintesis tidak berjalan tanpa henti.
        t_start = time.monotonic() + 0.12
        sr = float(SR)
        try:
            while not self.stop_evt.is_set():
                data = synth_chunk(n, chunk)
                n += chunk
                view = memoryview(data)
                while view and not self.stop_evt.is_set():
                    written = os.write(fd, view)
                    view = view[written:]
                delay = t_start + n / sr - time.monotonic()
                if delay > 0.002:
                    time.sleep(delay)
                elif delay < -0.5:
                    # tertinggal jauh (mis. sistem sempat sleep) -> sinkronkan ulang
                    t_start = time.monotonic() - n / sr + 0.12
        except (BrokenPipeError, OSError):
            pass
        finally:
            try:
                os.close(fd)
            except OSError:
                pass


class CavaReader(threading.Thread):
    def __init__(self, proc, shared, lock):
        super().__init__(daemon=True)
        self.proc = proc
        self.shared = shared
        self.lock = lock

    def run(self):
        try:
            for line in self.proc.stdout:
                parts = line.strip().split(";")
                vals = []
                for p in parts:
                    p = p.strip()
                    if not p:
                        continue
                    try:
                        vals.append(float(p))
                    except ValueError:
                        pass
                if len(vals) >= BARS:
                    with self.lock:
                        self.shared["target"] = [max(0.0, min(1000.0, v)) for v in vals[:BARS]]
                        self.shared["last"] = time.monotonic()
        except Exception:
            pass


class Pipeline:
    """Menjalankan cava + generator audio sintetis, dan bisa auto-restart."""

    def __init__(self, shared, lock):
        self.shared = shared
        self.lock = lock
        self.proc = None
        self.gen_stop = None
        self.gen = None
        self.reader = None

    def start(self):
        try:
            if os.path.exists(FIFO):
                os.unlink(FIFO)
            os.mkfifo(FIFO)
        except OSError:
            pass
        self.gen_stop = threading.Event()
        self.proc = subprocess.Popen(
            [CAVA_BIN, "-p", CAVA_CONF],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
        )
        self.gen = Generator(self.gen_stop)
        self.gen.start()
        self.reader = CavaReader(self.proc, self.shared, self.lock)
        self.reader.start()

    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def stop(self):
        if self.gen_stop is not None:
            self.gen_stop.set()
        if self.proc is not None and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=1.0)
            except Exception:
                self.proc.kill()
        try:
            if os.path.exists(FIFO):
                os.unlink(FIFO)
        except OSError:
            pass


# ---------------------------------------------------------------- drawing
def rounded_rect(cr, x, y, w, h, r):
    r = min(r, w / 2.0, h / 2.0)
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2.0, 0.0)
    cr.arc(x + w - r, y + h - r, r, 0.0, math.pi / 2.0)
    cr.arc(x + r, y + h - r, r, math.pi / 2.0, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3.0 * math.pi / 2.0)
    cr.close_path()


def pill(cr, x, y_top, w, h):
    r = w / 2.0
    if h < w:
        h = w
    y_bot = y_top + h
    cr.new_sub_path()
    cr.arc(x + w - r, y_bot - r, r, 0.0, math.pi / 2.0)
    cr.arc(x + r, y_bot - r, r, math.pi / 2.0, math.pi)
    cr.line_to(x, y_top + r)
    cr.arc(x + r, y_top + r, r, math.pi, 3.0 * math.pi / 2.0)
    cr.arc(x + w - r, y_top + r, r, 3.0 * math.pi / 2.0, 2.0 * math.pi)
    cr.close_path()


class Visualizer(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_app_paintable(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_below(True)
        self.set_accept_focus(False)
        self.set_focus_on_map(False)
        self.set_title("Cava Visualizer")
        self.stick()

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual is not None and screen.is_composited():
            self.set_visual(visual)
        self.set_default_size(W, H)
        self.set_size_request(W, H)

        screen = self.get_screen()
        area = screen.get_monitor_workarea(screen.get_primary_monitor())
        self.pos_x = area.x + MARGIN_X
        self.pos_y = area.y + area.height - MARGIN_BOTTOM - H
        self.move(self.pos_x, self.pos_y)

        self.connect("draw", self.on_draw)
        self.connect("destroy", self.on_destroy)

        self.display_vals = [0.0] * BARS
        self.peak_vals = [0.0] * BARS
        self.shared = {"target": [0.0] * BARS, "last": 0.0}
        self.lock = threading.Lock()
        self.pipeline = Pipeline(self.shared, self.lock)
        self.pipeline.start()

        GLib.timeout_add(25, self.on_tick)
        GLib.timeout_add(1500, self.on_watchdog)

    # ----- lifecycle
    def on_destroy(self, *_):
        self.pipeline.stop()

    def on_watchdog(self):
        if not self.pipeline.alive():
            self.pipeline.stop()
            self.pipeline.start()
        return True

    def on_tick(self):
        with self.lock:
            target = list(self.shared["target"])
            last = self.shared["last"]
        now = time.monotonic()
        if now - last > 0.5:
            target = [0.0] * BARS
        for i in range(BARS):
            d = target[i] - self.display_vals[i]
            k = 0.40 if d > 0 else 0.16
            self.display_vals[i] += d * k
            if self.display_vals[i] >= self.peak_vals[i]:
                self.peak_vals[i] = self.display_vals[i]
            else:
                self.peak_vals[i] = max(self.display_vals[i], self.peak_vals[i] - 12.0)
        self.queue_draw()
        return True

    # ----- drawing
    def font(self, size_px, bold=False):
        desc = Pango.FontDescription()
        desc.set_family("JetBrainsMono Nerd Font Mono")
        if bold:
            desc.set_weight(Pango.Weight.BOLD)
        desc.set_absolute_size(size_px * Pango.SCALE)
        return desc

    def on_draw(self, _widget, cr):
        # bersihkan area transparan
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0.0, 0.0, 0.0, 0.0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)

        # kartu rounded, identik dengan kartu Conky
        rounded_rect(cr, 1.5, 1.5, W - 3.0, H - 3.0, 18.0)
        cr.set_source_rgba(0x24 / 255.0, 0x27 / 255.0, 0x3A / 255.0, 0.90)
        cr.fill_preserve()
        cr.set_source_rgba(0x49 / 255.0, 0x4D / 255.0, 0x64 / 255.0, 0.85)
        cr.set_line_width(1.25)
        cr.stroke()

        # ---------- header
        layout = PangoCairo.create_layout(cr)
        layout.set_font_description(self.font(13.0, bold=True))
        layout.set_text("\uf001  CAVA", -1)
        cr.set_source_rgba(*rgb("#f5bde6"))
        cr.move_to(18.0, 13.0)
        PangoCairo.show_layout(cr, layout)

        layout.set_font_description(self.font(11.0, bold=False))
        layout.set_text("AUTO", -1)
        _ink, logical = layout.get_pixel_extents()
        text_w = logical.width
        x_text = W - 20.0 - text_w
        cr.set_source_rgba(*rgb("#939ab7"))
        cr.move_to(x_text, 15.0)
        PangoCairo.show_layout(cr, layout)

        bass = sum(self.display_vals[:5]) / (5.0 * 1000.0)
        bass = max(0.0, min(1.0, bass * 1.5))
        dot_x = x_text - 9.0
        dot_y = 15.0 + logical.height / 2.0
        cr.arc(dot_x, dot_y, 2.8 + 0.9 * bass, 0.0, 2.0 * math.pi)
        cr.set_source_rgba(*rgb("#a6da95"), 0.45 + 0.55 * bass)
        cr.fill()

        # ---------- bar spectrum
        left, right = 20.0, W - 20.0
        top, bottom = 45.0, H - 20.0
        max_h = bottom - top
        pitch = (right - left) / BARS
        bar_w = 6.0
        gap = pitch - bar_w

        for i in range(BARS):
            v = max(0.0, min(1000.0, self.display_vals[i]))
            h = max(bar_w, (v / 1000.0) ** 0.9 * max_h)
            x = left + i * pitch + gap / 2.0
            y = bottom - h
            r, g, b = palette_color(i / float(BARS - 1))

            # halo lembut
            pill(cr, x - 1.6, y - 1.6, bar_w + 3.2, h + 3.2)
            cr.set_source_rgba(r, g, b, 0.14)
            cr.fill()

            # batang utama dengan gradasi vertikal
            grad = cairo.LinearGradient(0.0, y, 0.0, bottom)
            grad.add_color_stop_rgba(0.0, r, g, b, 1.0)
            grad.add_color_stop_rgba(1.0, r, g, b, 0.58)
            pill(cr, x, y, bar_w, h)
            cr.set_source(grad)
            cr.fill()

            # peak cap tipis
            pv = self.peak_vals[i]
            if pv > v + 25.0:
                ph = max(bar_w, (pv / 1000.0) ** 0.9 * max_h)
                py = bottom - ph
                pill(cr, x, py, bar_w, bar_w)
                cr.set_source_rgba(r, g, b, 0.55)
                cr.fill()

        return False


def main():
    # single instance
    lock_file = open(LOCK_PATH, "w")
    try:
        fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return 0
    lock_file.write(str(os.getpid()))
    lock_file.flush()

    win = Visualizer()
    win.show_all()
    win.move(win.pos_x, win.pos_y)

    def quit_handler(*_args):
        GLib.idle_add(Gtk.main_quit)

    signal.signal(signal.SIGTERM, quit_handler)
    signal.signal(signal.SIGINT, quit_handler)

    try:
        Gtk.main()
    finally:
        win.pipeline.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
