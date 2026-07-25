# PDF Editor

> Batch image -> PDF converter, one page at a time (or all merged into one).

A small, dependency-light tool built on [Pillow](https://python-pillow.org/).
It scans a folder for images and turns them into PDFs -- either one PDF per
image, or a single merged multi-page PDF -- driven by a branded CLI dashboard.

Supported input formats: `.png`, `.jpg`, `.jpeg`, `.bmp`, `.tiff`.

## The idea

Images in, PDFs out. The core logic lives in `img_to_pdf.py` (pure functions,
no UI). A polished `dashboard.py` wraps those functions with a `rich`-powered
menu so the same capabilities are usable interactively, scriptably (`--demo`),
or as a plain library.

```mermaid
flowchart LR
    subgraph IN["Input folder"]
        A1["red.png"]
        A2["blue.jpg"]
        A3["green.bmp"]
        A4["notes.txt<br/>(ignored)"]
    end

    DASH["dashboard.py<br/>branded CLI menu / --demo"]
    CORE["img_to_pdf.py<br/>find_images()<br/>convert_individual()<br/>convert_merged()"]

    subgraph OUT["Output folder"]
        B1["red.pdf"]
        B2["blue.pdf"]
        B3["green.pdf"]
        B4["combined.pdf<br/>(merged, multi-page)"]
    end

    A1 --> CORE
    A2 --> CORE
    A3 --> CORE
    A4 -. skipped .-> CORE
    DASH -- drives --> CORE
    CORE -- one PDF per image --> B1
    CORE -- one PDF per image --> B2
    CORE -- one PDF per image --> B3
    CORE -- "--merge" --> B4
```

The dashboard (`dashboard.py`) is the front door: it collects the input/output
folders and the chosen action, then calls the pure functions in `img_to_pdf.py`,
which do the actual scanning and PDF writing. `img_to_pdf.py` is also usable
directly as a CLI or imported as a library.

## Features

- Scan a folder for supported images (optionally recursive), ignoring non-image files.
- Convert each image to its own single-page PDF.
- Merge all images into one multi-page PDF.
- Set input/output folders interactively or via `PDF_INPUT` / `PDF_OUTPUT` env vars.
- Show the output location and list the PDFs produced so far.
- Corrupt/unreadable images are logged and skipped -- one bad file never aborts the batch.
- Configurable output DPI (`--resolution`).
- Branded CLI dashboard with a `rich` UI and a clean plain-ANSI fallback.

## Quickstart

```bash
pip install -r requirements.txt

python3 dashboard.py          # interactive menu
python3 dashboard.py --demo   # self-contained showcase, exits 0
```

The `--demo` runs the real pipeline against generated sample images, prints a
summary, and cleans up after itself:

```
╔══════════════════════════════════════════════════════════════════╗
║    PDF Editor                                                      ║
║    Batch image -> PDF, one page at a time (or all in one).        ║
╚══════════════════════════════════════════════════════════════════╝
Running self-contained demo (real conversion pipeline)...
OK Generated 3 sample image(s) in /tmp/pdf_editor_demo_xxxx/images
OK convert-each: 3 PDF(s) written, 0 failed.
OK merge: combined.pdf with 3 page(s), 0 failed.
           Produced PDFs
╭──────────────┬──────────┬───────╮
│ PDF          │     Size │ Valid │
├──────────────┼──────────┼───────┤
│ blue.pdf     │  7,119 B │  yes  │
│ combined.pdf │ 20,213 B │  yes  │
│ green.pdf    │  6,819 B │  yes  │
│ red.pdf      │  7,045 B │  yes  │
╰──────────────┴──────────┴───────╯
OK Demo complete: per-image + merged PDFs all valid.
```

Add `--json` for machine-readable demo output.

<!-- Screenshots: drop images into docs/screenshots/ and uncomment.
![PDF Editor dashboard](docs/screenshots/dashboard.png)
![Demo run](docs/screenshots/demo.png)
-->

## Usage

### Dashboard menu (`dashboard.py`)

```
1) Set input / output folders
2) List images
3) Convert each image to its own PDF
4) Merge all images into one PDF
5) Show output location / PDFs
q) Quit
```

Piping a closed/empty stdin (`python3 dashboard.py < /dev/null`) prints one
status snapshot and exits cleanly -- it never blocks or loops.

### Command line (`img_to_pdf.py`)

```bash
# One PDF per image (defaults: input = current dir, output = ./output)
python3 img_to_pdf.py --input ./images --output ./pdfs

# Search subfolders too
python3 img_to_pdf.py --input ./images --output ./pdfs --recursive

# Merge everything into a single multi-page PDF
python3 img_to_pdf.py --input ./images --output ./out --merge combined.pdf
```

| Flag | Description | Default |
|------|-------------|---------|
| `--input`, `-i` | Folder containing images | `$PDF_INPUT` or current dir |
| `--output`, `-o` | Folder for output PDFs | `$PDF_OUTPUT` or `./output` |
| `--merge`, `-m` | Combine all images into one PDF (optional filename) | off |
| `--recursive`, `-r` | Recurse into subfolders | off |
| `--resolution` | PDF resolution in DPI | `100` |

### Library API

```python
import img_to_pdf

# per-image PDFs -> (converted, skipped, failed)
converted, skipped, failed = img_to_pdf.run("./images", "./out")

# merged PDF
pages, skipped, failed = img_to_pdf.run("./images", "./out", merge="all.pdf")

# lower-level helpers
images = img_to_pdf.find_images("./images", recursive=True)
img_to_pdf.convert_individual(images, "./out")
img_to_pdf.convert_merged(images, "./out/combined.pdf")
```

## Docker

A `Dockerfile` is included (based on `python:3.12-slim`). The default command
runs the self-contained `--demo`:

```bash
# Build the image
docker build -t pdf-editor .

# Run the self-contained demo (default CMD)
docker run --rm pdf-editor

# Convert your own images: mount folders and override the command
docker run --rm \
  -v "$PWD/in:/data/input" \
  -v "$PWD/out:/data/output" \
  pdf-editor img_to_pdf.py --input /data/input --output /data/output --merge out.pdf
```

The image `ENTRYPOINT` is `python`, so arguments after the image name are passed
straight to the interpreter.

## Testing

```bash
python3 -m pytest -q
```

Currently **15 passing** (converter logic + dashboard `--demo` / EOF-safety contract).

## Project layout

```
PDF Editor/
├── dashboard.py         # canonical launcher: branded menu + --demo
├── img_to_pdf.py        # core conversion functions + CLI
├── test_img_to_pdf.py   # converter tests
├── test_dashboard.py    # dashboard contract tests
├── Dockerfile           # python:3.12-slim image
├── pyproject.toml       # packaging + pytest config
├── requirements.txt
├── LICENSE              # MIT
├── docs/screenshots/    # place UI screenshots here (see README slot)
└── README.md
```

## Requirements / optional dependencies

- **Pillow** (required) -- image loading and PDF writing.
- **rich** (optional) -- enables the polished dashboard UI. If it is not
  installed, `dashboard.py` automatically falls back to plain ANSI output;
  every feature still works.
