"""Tests for the image-to-PDF converter and dashboard smoke import."""
import importlib
import os

import pytest
from PIL import Image

import img_to_pdf


def _make_image(path, color=(255, 0, 0), size=(32, 24), mode="RGB"):
    Image.new(mode, size, color).save(path)


@pytest.fixture
def image_dir(tmp_path):
    d = tmp_path / "images"
    d.mkdir()
    _make_image(str(d / "a.png"))
    _make_image(str(d / "b.jpg"), color=(0, 255, 0))
    _make_image(str(d / "c.bmp"), color=(0, 0, 255))
    # a non-image file that should be ignored
    (d / "notes.txt").write_text("ignore me")
    return d


def test_find_images_ignores_non_images(image_dir):
    images = img_to_pdf.find_images(str(image_dir))
    assert len(images) == 3
    assert all(p.lower().endswith(img_to_pdf.SUPPORTED_FORMATS) for p in images)


def test_find_images_missing_folder_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        img_to_pdf.find_images(str(tmp_path / "nope"))


def test_find_images_recursive(tmp_path):
    top = tmp_path / "top"
    sub = top / "sub"
    sub.mkdir(parents=True)
    _make_image(str(top / "x.png"))
    _make_image(str(sub / "y.png"))
    assert len(img_to_pdf.find_images(str(top), recursive=False)) == 1
    assert len(img_to_pdf.find_images(str(top), recursive=True)) == 2


def test_convert_individual(image_dir, tmp_path):
    out = tmp_path / "out"
    images = img_to_pdf.find_images(str(image_dir))
    converted, failed = img_to_pdf.convert_individual(images, str(out))
    assert converted == 3
    assert failed == 0
    pdfs = [f for f in os.listdir(out) if f.endswith(".pdf")]
    assert sorted(pdfs) == ["a.pdf", "b.pdf", "c.pdf"]
    for f in pdfs:
        assert (out / f).stat().st_size > 0


def test_convert_merged(image_dir, tmp_path):
    out_pdf = tmp_path / "out" / "combined.pdf"
    images = img_to_pdf.find_images(str(image_dir))
    converted, failed = img_to_pdf.convert_merged(images, str(out_pdf))
    assert converted == 3
    assert failed == 0
    assert out_pdf.stat().st_size > 0
    # verify it's a real PDF file (Pillow can write but not read PDFs)
    with open(str(out_pdf), "rb") as fh:
        assert fh.read(5) == b"%PDF-"


def test_bad_image_does_not_abort_batch(image_dir, tmp_path):
    # a file with an image extension but garbage content
    bad = image_dir / "broken.png"
    bad.write_text("not really a png")
    out = tmp_path / "out"
    images = img_to_pdf.find_images(str(image_dir))
    converted, failed = img_to_pdf.convert_individual(images, str(out))
    assert converted == 3
    assert failed == 1


def test_run_merge_relative_name_lands_in_output(image_dir, tmp_path):
    out = tmp_path / "out"
    converted, skipped, failed = img_to_pdf.run(
        str(image_dir), str(out), merge="all.pdf"
    )
    assert converted == 3
    assert failed == 0
    assert (out / "all.pdf").exists()


def test_run_no_images(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    assert img_to_pdf.run(str(empty), str(tmp_path / "out")) == (0, 0, 0)


def test_main_cli(image_dir, tmp_path):
    out = tmp_path / "cliout"
    rc = img_to_pdf.main(["--input", str(image_dir), "--output", str(out)])
    assert rc == 0
    assert len([f for f in os.listdir(out) if f.endswith(".pdf")]) == 3


def test_main_missing_input_exits(tmp_path):
    with pytest.raises(SystemExit):
        img_to_pdf.main(["--input", str(tmp_path / "missing")])


def test_dashboard_imports():
    mod = importlib.import_module("dashboard")
    assert hasattr(mod, "run_demo")
    assert hasattr(mod, "main")
