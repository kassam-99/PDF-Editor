#!/usr/bin/env python3
"""PDF Editor -- branded CLI dashboard for the image-to-PDF converter.

This is the canonical launcher (``python3 dashboard.py``). It wraps the real
converter in :mod:`img_to_pdf` with a polished, ``rich``-powered menu (with a
plain-ANSI fallback when ``rich`` is not installed).

Modes (argparse):
    python3 dashboard.py            # interactive menu loop
    python3 dashboard.py --demo     # scripted, non-interactive showcase
    python3 dashboard.py --help     # argparse help

The demo is fully self-contained: it paints a couple of sample images into a
temp dir with Pillow, runs the real per-image and merge conversions, prints a
summary, cleans up, and exits 0 within a few seconds. It never blocks, never
touches the network, and never requires a TTY.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

# Make sure sibling modules import regardless of CWD.
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import img_to_pdf  # noqa: E402

APP_NAME = "PDF Editor"
TAGLINE = "Batch image -> PDF, one page at a time (or all in one)."

# ---------------------------------------------------------------------------
# rich (optional) -- lazy guard with a plain fallback.
# ---------------------------------------------------------------------------
try:  # pragma: no cover - trivial import guard
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    from rich.prompt import Prompt
    from rich import box

    _RICH = True
    _console = Console()
except Exception:  # pragma: no cover
    _RICH = False
    _console = None


# ANSI colors for the fallback path.
class _C:
    R = "\033[0m"
    B = "\033[1m"
    CY = "\033[36m"
    GR = "\033[32m"
    RD = "\033[31m"
    YL = "\033[33m"
    MG = "\033[35m"


def _plain(text: str) -> None:
    print(text)


def banner() -> None:
    """Print the branded banner."""
    if _RICH:
        _console.print(
            Panel(
                f"[bold cyan]{APP_NAME}[/]\n[dim]{TAGLINE}[/]",
                box=box.DOUBLE,
                border_style="cyan",
                padding=(1, 4),
            )
        )
    else:
        line = "=" * 60
        _plain(f"{_C.CY}{line}{_C.R}")
        _plain(f"{_C.B}{_C.CY}  {APP_NAME}{_C.R}")
        _plain(f"  {TAGLINE}")
        _plain(f"{_C.CY}{line}{_C.R}")


def ok(msg: str) -> None:
    if _RICH:
        _console.print(f"[bold green]OK[/] {msg}")
    else:
        _plain(f"{_C.GR}OK{_C.R} {msg}")


def err(msg: str) -> None:
    if _RICH:
        _console.print(f"[bold red]ERR[/] {msg}")
    else:
        _plain(f"{_C.RD}ERR{_C.R} {msg}")


def info(msg: str) -> None:
    if _RICH:
        _console.print(f"[cyan]{msg}[/]")
    else:
        _plain(f"{_C.CY}{msg}{_C.R}")


# ---------------------------------------------------------------------------
# EOF/pipe-safe prompt.
# ---------------------------------------------------------------------------
_EOF = object()


def prompt(text: str, default: str = "", eof=_EOF) -> str:
    """Prompt for input; EOF/non-TTY safe.

    Returns ``default`` on empty input. On EOF (closed / piped stdin) returns
    ``eof`` if provided, else ``default`` -- so the caller can treat EOF as a
    graceful quit rather than looping forever.
    """
    if not sys.stdin.isatty():
        # Non-interactive stdin: do not block. Try a single read; treat any
        # unavailable line as EOF.
        try:
            raw = input().strip()
            return raw or default
        except EOFError:
            return default if eof is _EOF else eof
    try:
        if _RICH:
            raw = Prompt.ask(text, default=default, show_default=False).strip()
        else:
            raw = input(text).strip()
    except EOFError:
        return default if eof is _EOF else eof
    return raw or default


# ---------------------------------------------------------------------------
# State + real actions.
# ---------------------------------------------------------------------------
class State:
    def __init__(self) -> None:
        self.input_folder = os.environ.get("PDF_INPUT", os.getcwd())
        self.output_folder = os.environ.get(
            "PDF_OUTPUT", os.path.join(os.getcwd(), "output")
        )


def status_panel(state: State) -> None:
    """Show current folders and image count."""
    try:
        images = img_to_pdf.find_images(state.input_folder)
        count = str(len(images))
        count_style = "green" if images else "yellow"
    except FileNotFoundError:
        count = "missing folder"
        count_style = "red"

    if _RICH:
        t = Table.grid(padding=(0, 2))
        t.add_column(style="dim", justify="right")
        t.add_column()
        t.add_row("Input folder", state.input_folder)
        t.add_row("Output folder", state.output_folder)
        t.add_row("Images found", f"[{count_style}]{count}[/]")
        _console.print(Panel(t, title="Status", border_style="blue", box=box.ROUNDED))
    else:
        _plain(f"{_C.B}Status{_C.R}")
        _plain(f"  Input folder : {state.input_folder}")
        _plain(f"  Output folder: {state.output_folder}")
        _plain(f"  Images found : {count}")


def action_list(state: State) -> list:
    """List convertible images in the input folder (real find_images)."""
    try:
        images = img_to_pdf.find_images(state.input_folder)
    except FileNotFoundError as exc:
        err(str(exc))
        return []

    if not images:
        info(f"No supported images in {state.input_folder}")
        return []

    if _RICH:
        t = Table(box=box.SIMPLE, show_edge=False)
        t.add_column("#", style="dim", justify="right")
        t.add_column("Image", style="cyan")
        t.add_column("Size", justify="right", style="green")
        for i, path in enumerate(images[:30], 1):
            size = os.path.getsize(path)
            t.add_row(str(i), os.path.basename(path), f"{size:,} B")
        _console.print(t)
        if len(images) > 30:
            info(f"... and {len(images) - 30} more")
    else:
        for i, path in enumerate(images[:30], 1):
            _plain(f"  {i:>2}. {os.path.basename(path)}")
        if len(images) > 30:
            _plain(f"  ... and {len(images) - 30} more")
    ok(f"{len(images)} image(s) found.")
    return images


def action_convert_each(state: State) -> None:
    """Convert every image to its own PDF (real img_to_pdf.run)."""
    try:
        converted, _skipped, failed = img_to_pdf.run(
            state.input_folder, state.output_folder
        )
    except FileNotFoundError as exc:
        err(str(exc))
        return
    if converted:
        ok(f"Wrote {converted} PDF(s) to {state.output_folder} (failed={failed}).")
    else:
        info(f"Nothing converted (failed={failed}).")


def action_merge(state: State, name: str = "combined.pdf") -> None:
    """Merge all images into one multi-page PDF (real merge path)."""
    try:
        pages, _skipped, failed = img_to_pdf.run(
            state.input_folder, state.output_folder, merge=name
        )
    except FileNotFoundError as exc:
        err(str(exc))
        return
    if pages:
        target = os.path.join(state.output_folder, name)
        ok(f"Merged {pages} page(s) -> {target} (failed={failed}).")
    else:
        info(f"Nothing merged (failed={failed}).")


def action_show_output(state: State) -> None:
    """Show the output location and the PDFs produced so far."""
    out = state.output_folder
    if not os.path.isdir(out):
        info(f"Output folder does not exist yet: {out}")
        return
    pdfs = sorted(f for f in os.listdir(out) if f.lower().endswith(".pdf"))
    info(f"Output location: {out}")
    if not pdfs:
        info("  (no PDFs yet -- run a conversion first)")
        return
    for f in pdfs:
        size = os.path.getsize(os.path.join(out, f))
        if _RICH:
            _console.print(f"  [cyan]{f}[/]  [green]{size:,} B[/]")
        else:
            _plain(f"  {f}  ({size:,} B)")
    ok(f"{len(pdfs)} PDF(s) in output folder.")


def set_folders(state: State) -> None:
    """Let the user change input/output folders."""
    state.input_folder = prompt(
        f"Input folder [{state.input_folder}]", default=state.input_folder
    )
    state.output_folder = prompt(
        f"Output folder [{state.output_folder}]", default=state.output_folder
    )
    ok("Folders updated.")


# ---------------------------------------------------------------------------
# Interactive menu loop.
# ---------------------------------------------------------------------------
MENU = [
    ("1", "Set input / output folders", set_folders),
    ("2", "List images", action_list),
    ("3", "Convert each image to its own PDF", action_convert_each),
    ("4", "Merge all images into one PDF", None),  # needs a name prompt
    ("5", "Show output location / PDFs", action_show_output),
    ("q", "Quit", None),
]


def print_menu() -> None:
    if _RICH:
        t = Table(box=box.SIMPLE, show_header=False, padding=(0, 2))
        t.add_column(style="bold magenta", justify="right")
        t.add_column(style="white")
        for key, label, _ in MENU:
            t.add_row(key, label)
        _console.print(Panel(t, title="Menu", border_style="magenta", box=box.ROUNDED))
    else:
        _plain(f"\n{_C.B}{_C.MG}Menu{_C.R}")
        for key, label, _ in MENU:
            _plain(f"  {_C.MG}{key}{_C.R}) {label}")


def interactive() -> int:
    state = State()
    banner()
    status_panel(state)

    while True:
        print_menu()
        choice = prompt("Choose", eof="q").lower()

        if choice in ("q", "quit", "exit"):
            info("Bye.")
            return 0
        elif choice == "1":
            set_folders(state)
            status_panel(state)
        elif choice == "2":
            action_list(state)
        elif choice == "3":
            action_convert_each(state)
        elif choice == "4":
            name = prompt("Merged PDF name [combined.pdf]", default="combined.pdf")
            action_merge(state, name)
        elif choice == "5":
            action_show_output(state)
        else:
            err(f"Unknown option: {choice!r}")


# ---------------------------------------------------------------------------
# Demo mode -- real features end to end, self-contained.
# ---------------------------------------------------------------------------
def _paint_sample(path: str, size, bg, fg) -> None:
    """Draw a simple labelled sample image with Pillow."""
    from PIL import Image, ImageDraw

    img = Image.new("RGB", size, bg)
    d = ImageDraw.Draw(img)
    w, h = size
    # A few shapes so the PDFs are visibly non-blank.
    d.rectangle([w * 0.1, h * 0.1, w * 0.9, h * 0.9], outline=fg, width=4)
    d.ellipse([w * 0.3, h * 0.3, w * 0.7, h * 0.7], fill=fg)
    d.line([0, 0, w, h], fill=fg, width=3)
    label = os.path.basename(path)
    d.text((int(w * 0.12), int(h * 0.12)), label, fill=fg)
    img.save(path)


def run_demo(as_json: bool = False) -> int:
    banner()
    info("Running self-contained demo (real conversion pipeline)...")

    workdir = tempfile.mkdtemp(prefix="pdf_editor_demo_")
    in_dir = os.path.join(workdir, "images")
    out_dir = os.path.join(workdir, "output")
    os.makedirs(in_dir, exist_ok=True)

    results: dict = {"workdir": workdir}
    try:
        # 1) Generate a couple of sample images.
        samples = [
            ("red.png", (240, 180), (250, 245, 240), (200, 40, 40)),
            ("blue.jpg", (240, 180), (245, 248, 252), (40, 80, 200)),
            ("green.bmp", (240, 180), (244, 250, 244), (30, 150, 60)),
        ]
        for name, size, bg, fg in samples:
            _paint_sample(os.path.join(in_dir, name), size, bg, fg)
        found = img_to_pdf.find_images(in_dir)
        ok(f"Generated {len(found)} sample image(s) in {in_dir}")
        results["images"] = [os.path.basename(p) for p in found]

        # 2) Convert each image to its own PDF.
        converted, _s, failed = img_to_pdf.run(in_dir, out_dir)
        ok(f"convert-each: {converted} PDF(s) written, {failed} failed.")
        results["converted_each"] = converted

        # 3) Merge all into one PDF.
        pages, _s, mfailed = img_to_pdf.run(in_dir, out_dir, merge="combined.pdf")
        ok(f"merge: combined.pdf with {pages} page(s), {mfailed} failed.")
        results["merged_pages"] = pages

        # 4) Show produced PDFs.
        pdfs = sorted(f for f in os.listdir(out_dir) if f.endswith(".pdf"))
        rows = []
        for f in pdfs:
            fp = os.path.join(out_dir, f)
            with open(fp, "rb") as fh:
                magic = fh.read(5)
            rows.append((f, os.path.getsize(fp), magic == b"%PDF-"))
        results["pdfs"] = [{"name": f, "bytes": b, "valid": v} for f, b, v in rows]

        if _RICH and not as_json:
            t = Table(title="Produced PDFs", box=box.ROUNDED, border_style="green")
            t.add_column("PDF", style="cyan")
            t.add_column("Size", justify="right", style="green")
            t.add_column("Valid", justify="center")
            for f, b, v in rows:
                t.add_row(f, f"{b:,} B", "[green]yes[/]" if v else "[red]no[/]")
            _console.print(t)
        elif not as_json:
            _plain("Produced PDFs:")
            for f, b, v in rows:
                _plain(f"  {f:<16} {b:>8,} B  valid={v}")

        all_valid = all(v for _, _, v in rows)
        results["all_valid"] = all_valid

        if as_json:
            print(json.dumps(results, indent=2))
        else:
            if all_valid and converted and pages:
                ok("Demo complete: per-image + merged PDFs all valid.")
            else:
                err("Demo produced unexpected results.")
        return 0 if (all_valid and converted and pages) else 1
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


# ---------------------------------------------------------------------------
# Entry point.
# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="dashboard.py",
        description=f"{APP_NAME} -- {TAGLINE}",
    )
    p.add_argument(
        "--demo",
        action="store_true",
        help="Run a scripted, non-interactive showcase of the real pipeline and exit.",
    )
    p.add_argument(
        "--json",
        action="store_true",
        help="With --demo, emit machine-readable JSON results.",
    )
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.demo:
            return run_demo(as_json=args.json)
        # Interactive: if stdin is not a TTY, show one status snapshot and exit
        # cleanly rather than looping on a dead pipe.
        if not sys.stdin.isatty():
            banner()
            status_panel(State())
            info("Non-interactive stdin detected; nothing to do. "
                 "Try: python3 dashboard.py --demo")
            return 0
        return interactive()
    except KeyboardInterrupt:
        info("\nInterrupted. Bye.")
        return 0
    except EOFError:
        return 0


if __name__ == "__main__":
    sys.exit(main())
