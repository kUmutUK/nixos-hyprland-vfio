#!/usr/bin/env python3
"""Wayland game subtitle translator MVP: grim -> Tesseract -> translate-shell -> GTK layer overlay."""

from __future__ import annotations

import argparse
import difflib
import queue
import re
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from typing import Callable


ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")


def clean_ocr(text: str) -> str:
    """Normalize Tesseract output while retaining punctuation and line order."""
    lines: list[str] = []
    for raw_line in text.replace("\r", "\n").split("\n"):
        line = re.sub(r"\s+", " ", raw_line).strip(" \t|¦_~")
        if len(line) < 2:
            continue
        alnum = sum(char.isalnum() for char in line)
        if alnum / max(1, len(line)) < 0.25:
            continue
        if not lines or line.casefold() != lines[-1].casefold():
            lines.append(line)
    return " ".join(lines)[:500]


@dataclass
class SubtitleStabilizer:
    """Only publish text that remains stable for N consecutive OCR reads."""

    required_frames: int = 2
    candidate: str = ""
    candidate_frames: int = 0
    last_emitted: str = ""
    empty_frames: int = 0

    def feed(self, raw_text: str) -> str | None:
        text = clean_ocr(raw_text)
        if not text:
            self.empty_frames += 1
            self.candidate = ""
            self.candidate_frames = 0
            if self.empty_frames >= 3:
                self.last_emitted = ""
            return None

        self.empty_frames = 0
        if self.candidate and difflib.SequenceMatcher(
            None, self.candidate.casefold(), text.casefold()
        ).ratio() >= 0.90:
            self.candidate_frames += 1
            self.candidate = text
        else:
            self.candidate = text
            self.candidate_frames = 1

        if self.candidate_frames >= max(1, self.required_frames):
            if self.candidate.casefold() != self.last_emitted.casefold():
                self.last_emitted = self.candidate
                return self.candidate
        return None


def select_region() -> str:
    result = subprocess.run(
        ["slurp"], check=False, text=True, capture_output=True, timeout=120
    )
    if result.returncode != 0 or not result.stdout.strip():
        raise RuntimeError("Ekran bölgesi seçilmedi (slurp iptal edildi).")
    return result.stdout.strip()


def capture_frame(region: str) -> bytes:
    result = subprocess.run(
        ["grim", "-g", region, "-"],
        check=True,
        capture_output=True,
        timeout=5,
    )
    if not result.stdout:
        raise RuntimeError("grim boş görüntü döndürdü.")
    return result.stdout


def recognize(frame: bytes) -> str:
    result = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", "eng", "--psm", "6"],
        input=frame,
        check=True,
        capture_output=True,
        text=True,
        timeout=8,
    )
    return clean_ocr(result.stdout)


def translate(text: str, command: str) -> str:
    result = subprocess.run(
        [command, "-b", "en:tr", text],
        check=True,
        capture_output=True,
        text=True,
        timeout=18,
    )
    translated = ANSI_RE.sub("", result.stdout).strip()
    if not translated:
        raise RuntimeError("Çeviri motoru boş sonuç döndürdü.")
    return translated


class TranslationRunner:
    def __init__(
        self,
        region: str,
        interval: float,
        stable_frames: int,
        translator: str,
        on_result: Callable[[str, str], None],
    ) -> None:
        self.region = region
        self.interval = max(0.15, interval)
        self.translator = translator
        self.on_result = on_result
        self.stabilizer = SubtitleStabilizer(required_frames=stable_frames)
        self.pending: queue.Queue[str] = queue.Queue(maxsize=4)
        self.stop_event = threading.Event()
        self.capture_thread = threading.Thread(
            target=self._capture_loop, name="game-translator-capture", daemon=True
        )
        self.translate_thread = threading.Thread(
            target=self._translation_loop, name="game-translator-translation", daemon=True
        )

    def start(self) -> None:
        self.capture_thread.start()
        self.translate_thread.start()

    def stop(self) -> None:
        self.stop_event.set()

    def _capture_loop(self) -> None:
        while not self.stop_event.is_set():
            started = time.monotonic()
            try:
                frame = capture_frame(self.region)
                text = recognize(frame)
                stable = self.stabilizer.feed(text)
                if stable:
                    self._enqueue(stable)
            except subprocess.TimeoutExpired:
                print("game-translator: yakalama/OCR zaman aşımı", file=sys.stderr)
            except subprocess.CalledProcessError as error:
                detail = error.stderr.strip() if isinstance(error.stderr, str) else ""
                print(f"game-translator: araç hatası: {detail or error}", file=sys.stderr)
            except Exception as error:  # Keep the overlay alive if one frame fails.
                print(f"game-translator: kare atlandı: {error}", file=sys.stderr)

            remaining = self.interval - (time.monotonic() - started)
            self.stop_event.wait(max(0.01, remaining))

    def _enqueue(self, text: str) -> None:
        try:
            self.pending.put_nowait(text)
        except queue.Full:
            # Prefer current dialogue over stale queued lines if the network is slow.
            try:
                self.pending.get_nowait()
            except queue.Empty:
                pass
            try:
                self.pending.put_nowait(text)
            except queue.Full:
                pass

    def _translation_loop(self) -> None:
        while not self.stop_event.is_set():
            try:
                source = self.pending.get(timeout=0.25)
            except queue.Empty:
                continue
            try:
                translated = translate(source, self.translator)
            except Exception as error:
                print(f"game-translator: çeviri başarısız: {error}", file=sys.stderr)
                translated = f"[ÇEVİRİ HATASI] {source}"
            self.on_result(source, translated)


def run_overlay(runner_factory: Callable[[Callable[[str, str], None]], TranslationRunner]) -> int:
    try:
        import cairo
        from ctypes import CDLL

        # gtk4-layer-shell must load before PyGObject initializes Wayland.
        CDLL("libgtk4-layer-shell.so")
        import gi

        gi.require_version("Gtk", "4.0")
        gi.require_version("Gtk4LayerShell", "1.0")
        from gi.repository import Gdk, GLib, Gtk, Gtk4LayerShell
    except Exception as error:
        print(
            "GTK4 Layer Shell başlatılamadı. NixOS paketini yeniden derleyip "
            f"Wayland oturumunda deneyin: {error}",
            file=sys.stderr,
        )
        return 2

    class Overlay:
        def __init__(self, application: Gtk.Application) -> None:
            self.window = Gtk.ApplicationWindow(application=application)
            self.window.set_decorated(False)
            self.window.set_resizable(False)
            self.window.set_default_size(1400, 126)
            self.window.add_css_class("game-translator-window")

            Gtk4LayerShell.init_for_window(self.window)
            Gtk4LayerShell.set_namespace(self.window, "game-translator-linux")
            Gtk4LayerShell.set_layer(self.window, Gtk4LayerShell.Layer.TOP)
            Gtk4LayerShell.set_anchor(self.window, Gtk4LayerShell.Edge.BOTTOM, True)
            Gtk4LayerShell.set_anchor(self.window, Gtk4LayerShell.Edge.LEFT, True)
            Gtk4LayerShell.set_anchor(self.window, Gtk4LayerShell.Edge.RIGHT, True)
            Gtk4LayerShell.set_margin(self.window, Gtk4LayerShell.Edge.BOTTOM, 76)
            Gtk4LayerShell.set_margin(self.window, Gtk4LayerShell.Edge.LEFT, 90)
            Gtk4LayerShell.set_margin(self.window, Gtk4LayerShell.Edge.RIGHT, 90)
            Gtk4LayerShell.set_exclusive_zone(self.window, 0)
            Gtk4LayerShell.set_keyboard_mode(
                self.window, Gtk4LayerShell.KeyboardMode.NONE
            )

            panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
            panel.set_halign(Gtk.Align.CENTER)
            panel.set_valign(Gtk.Align.CENTER)
            panel.set_margin_top(8)
            panel.set_margin_bottom(8)
            panel.set_margin_start(20)
            panel.set_margin_end(20)
            panel.add_css_class("game-translator-panel")

            self.translation_label = Gtk.Label(label="Oyun altyazısı bekleniyor…")
            self.translation_label.set_wrap(True)
            self.translation_label.set_justify(Gtk.Justification.CENTER)
            self.translation_label.set_max_width_chars(110)
            self.translation_label.add_css_class("game-translator-text")

            self.source_label = Gtk.Label(label="")
            self.source_label.set_wrap(True)
            self.source_label.set_justify(Gtk.Justification.CENTER)
            self.source_label.set_max_width_chars(120)
            self.source_label.add_css_class("game-translator-source")

            panel.append(self.translation_label)
            panel.append(self.source_label)
            self.window.set_child(panel)

            css = Gtk.CssProvider()
            css.load_from_data(
                """
                window.game-translator-window {
                    background: transparent;
                    background-color: transparent;
                }
                .game-translator-panel {
                    background-color: rgba(8, 10, 16, 0.88);
                    border: 1px solid rgba(255, 255, 255, 0.14);
                    border-radius: 14px;
                    padding: 10px 18px;
                }
                .game-translator-text {
                    color: #ffffff;
                    font-family: sans-serif;
                    font-size: 25px;
                    font-weight: 700;
                }
                .game-translator-source {
                    color: rgba(225, 232, 245, 0.72);
                    font-family: sans-serif;
                    font-size: 13px;
                }
                """
            )
            display = Gdk.Display.get_default()
            Gtk.StyleContext.add_provider_for_display(
                display, css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )
            self.window.present()

            def make_click_through() -> bool:
                surface = self.window.get_surface()
                if surface is not None:
                    surface.set_input_region(cairo.Region())
                return GLib.SOURCE_REMOVE

            GLib.idle_add(make_click_through)

        def update(self, source: str, translated: str) -> None:
            GLib.idle_add(self._set_text, source, translated)

        def _set_text(self, source: str, translated: str) -> bool:
            self.translation_label.set_text(translated)
            self.source_label.set_text(source)
            return GLib.SOURCE_REMOVE

    runner_holder: dict[str, TranslationRunner] = {}
    application = Gtk.Application(application_id="org.kumutuk.GameTranslatorLinux")

    def on_activate(app: Gtk.Application) -> None:
        overlay = Overlay(app)
        runner = runner_factory(overlay.update)
        runner_holder["runner"] = runner
        runner.start()

    def on_shutdown(_app: Gtk.Application) -> None:
        if "runner" in runner_holder:
            runner_holder["runner"].stop()

    application.connect("activate", on_activate)
    application.connect("shutdown", on_shutdown)
    return application.run([])


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Hyprland/Wayland için ekrandan Türkçe oyun altyazısı çevirisi."
    )
    parser.add_argument(
        "--region",
        help='Slurp geometrisi; örnek: "0,800 1920x220". Verilmezse seçim aracı açılır.',
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=0.45,
        help="OCR kare aralığı (saniye; varsayılan: 0.45).",
    )
    parser.add_argument(
        "--stable-frames",
        type=int,
        default=2,
        help="Çeviri öncesi gereken ardışık aynı OCR sonucu (varsayılan: 2).",
    )
    parser.add_argument(
        "--translator",
        default="trans",
        help="translate-shell çalıştırılabilir dosyası (varsayılan: trans).",
    )
    parser.add_argument(
        "--print-only",
        action="store_true",
        help="GTK katmanını açma; çevirileri terminale yazdır.",
    )
    args = parser.parse_args()

    try:
        region = args.region or select_region()
    except Exception as error:
        print(f"game-translator: {error}", file=sys.stderr)
        return 1

    def factory(callback: Callable[[str, str], None]) -> TranslationRunner:
        return TranslationRunner(
            region, args.interval, args.stable_frames, args.translator, callback
        )

    if args.print_only:
        def print_result(source: str, translated: str) -> None:
            print(f"\n{translated}\n  [{source}]", flush=True)

        runner = factory(print_result)
        runner.start()
        stop = threading.Event()
        signal.signal(signal.SIGINT, lambda *_: stop.set())
        signal.signal(signal.SIGTERM, lambda *_: stop.set())
        try:
            while not stop.wait(0.5):
                pass
        finally:
            runner.stop()
        return 0

    return run_overlay(factory)


if __name__ == "__main__":
    raise SystemExit(main())
