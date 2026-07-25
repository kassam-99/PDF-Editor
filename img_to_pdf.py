"""Batch image-to-PDF converter.

Converts supported image files (png/jpg/jpeg/bmp/tiff) into PDFs using Pillow.

By default every image becomes its own single-page PDF. With --merge, all
images are combined into a single multi-page PDF.

Usage:
    python3 img_to_pdf.py --input ./images --output ./pdfs
    python3 img_to_pdf.py --input ./images --output ./out --merge combined.pdf
    python3 img_to_pdf.py --input ./images --output ./pdfs --recursive
"""
from PIL import Image
import argparse
import logging
import os

logger = logging.getLogger("img_to_pdf")

# Supported image formats
SUPPORTED_FORMATS = (".png", ".jpg", ".jpeg", ".bmp", ".tiff")


def find_images(input_folder, recursive=False):
    """Return a sorted list of image file paths under ``input_folder``.

    Raises FileNotFoundError if the folder does not exist.
    """
    if not os.path.isdir(input_folder):
        raise FileNotFoundError(f"Input folder not found: {input_folder}")

    images = []
    if recursive:
        for root, _dirs, files in os.walk(input_folder):
            for name in files:
                if name.lower().endswith(SUPPORTED_FORMATS):
                    images.append(os.path.join(root, name))
    else:
        for name in os.listdir(input_folder):
            if name.lower().endswith(SUPPORTED_FORMATS):
                path = os.path.join(input_folder, name)
                if os.path.isfile(path):
                    images.append(path)
    return sorted(images)


def _load_rgb(img_path):
    """Open an image and return it in RGB mode (required for PDF output)."""
    img = Image.open(img_path)
    if img.mode != "RGB":
        img = img.convert("RGB")
    return img


def convert_individual(images, output_folder, resolution=100.0):
    """Convert each image to its own single-page PDF.

    Returns (converted, failed) counts. One bad file does not abort the batch.
    """
    os.makedirs(output_folder, exist_ok=True)
    converted = 0
    failed = 0
    for img_path in images:
        img_file = os.path.basename(img_path)
        pdf_name = os.path.splitext(img_file)[0] + ".pdf"
        pdf_path = os.path.join(output_folder, pdf_name)
        try:
            img = _load_rgb(img_path)
            img.save(pdf_path, "PDF", resolution=resolution)
            logger.info("Converted %s -> %s", img_file, pdf_name)
            converted += 1
        except Exception as exc:  # noqa: BLE001 - keep batch going
            logger.error("Failed to convert %s: %s", img_file, exc)
            failed += 1
    return converted, failed


def convert_merged(images, output_pdf, resolution=100.0):
    """Combine all images into a single multi-page PDF at ``output_pdf``.

    Returns (converted, failed) counts.
    """
    parent = os.path.dirname(os.path.abspath(output_pdf))
    os.makedirs(parent, exist_ok=True)

    pages = []
    failed = 0
    for img_path in images:
        try:
            pages.append(_load_rgb(img_path))
        except Exception as exc:  # noqa: BLE001
            logger.error("Failed to load %s: %s", os.path.basename(img_path), exc)
            failed += 1

    if not pages:
        logger.warning("No images could be loaded; nothing written.")
        return 0, failed

    first, rest = pages[0], pages[1:]
    first.save(
        output_pdf,
        "PDF",
        resolution=resolution,
        save_all=True,
        append_images=rest,
    )
    logger.info("Wrote merged PDF with %d page(s) -> %s", len(pages), output_pdf)
    return len(pages), failed


def run(input_folder, output_folder, merge=None, recursive=False, resolution=100.0):
    """High-level entry point. Returns (converted, skipped, failed).

    ``skipped`` counts non-image files ignored in the input folder.
    """
    images = find_images(input_folder, recursive=recursive)
    if not images:
        logger.warning("No supported images found in %s", input_folder)
        return 0, 0, 0

    if merge:
        output_pdf = merge
        if not os.path.isabs(output_pdf) and os.path.dirname(output_pdf) == "":
            output_pdf = os.path.join(output_folder, output_pdf)
        converted, failed = convert_merged(images, output_pdf, resolution=resolution)
    else:
        converted, failed = convert_individual(images, output_folder, resolution=resolution)

    logger.info("Done. converted=%d failed=%d", converted, failed)
    return converted, 0, failed


def build_parser():
    parser = argparse.ArgumentParser(
        description="Batch-convert images to PDF using Pillow."
    )
    parser.add_argument(
        "--input", "-i",
        default=os.environ.get("PDF_INPUT", os.getcwd()),
        help="Folder containing images (default: $PDF_INPUT or current dir).",
    )
    parser.add_argument(
        "--output", "-o",
        default=os.environ.get("PDF_OUTPUT", os.path.join(os.getcwd(), "output")),
        help="Folder for output PDFs (default: $PDF_OUTPUT or ./output).",
    )
    parser.add_argument(
        "--merge", "-m",
        nargs="?",
        const="combined.pdf",
        default=None,
        help="Combine all images into one multi-page PDF (optional filename).",
    )
    parser.add_argument(
        "--recursive", "-r",
        action="store_true",
        help="Search input folder recursively.",
    )
    parser.add_argument(
        "--resolution",
        type=float,
        default=100.0,
        help="PDF resolution in DPI (default: 100).",
    )
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        converted, _skipped, failed = run(
            args.input,
            args.output,
            merge=args.merge,
            recursive=args.recursive,
            resolution=args.resolution,
        )
    except FileNotFoundError as exc:
        raise SystemExit(str(exc))
    print(f"Converted: {converted}, Failed: {failed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
