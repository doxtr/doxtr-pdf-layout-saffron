"""Tests for ``doxtr_pdf_layout_saffron`` templates, isolation, and real LuaLaTeX compilation."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image
from sphinx.application import Sphinx

import doxtr_pdf_layout_saffron as pdf_saffron
from doxtr_theme_core import get_layout


def test_pdf_layout_saffron_registered() -> None:
    reg = get_layout("pdf", "saffron")
    assert reg is not None
    assert reg.extension_name == "doxtr_pdf_layout_saffron"
    for rel in (
        "title_page/default.tex_t",
        "admonition/default.tex_t",
        "table/default.tex_t",
        "figure/default.tex_t",
        "sidebar/default.tex_t",
        "code/default.tex_t",
        "topic/default.tex_t",
    ):
        assert (pdf_saffron.LATEX_STYLES_DIR / rel).is_file()


def _build_pdf(root: Path, *, dark_mode: bool, extra_ext: list[str] | None = None) -> Path:
    mode = "dark" if dark_mode else "light"
    src = root / f"src_{mode}"
    out = root / f"latex_{mode}"
    src.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (480, 300), (195, 110, 58)).save(src / "risotto.png")

    exts = extra_ext or ["doxtr_theme_saffron"]
    (src / "conf.py").write_text(
        f"""
project = "Saffron Test Cookbook"
author = "Test Chef"
release = "0.1.0"
extensions = {exts!r}
doxtr_dark_mode = {dark_mode}
""",
        encoding="utf-8",
    )
    (src / "index.rst").write_text(
        """
Saffron Test Cookbook
=====================

.. recipe-index::
   :title: Index of Recipes

.. toctree::
   :maxdepth: 2

   risotto
""",
        encoding="utf-8",
    )
    (src / "risotto.rst").write_text(
        """
Risotto alla Milanese
=====================

.. recipe:: Risotto alla Milanese
   :id: risotto-milanese
   :subtitle: Golden Carnaroli rice infused with saffron threads
   :summary: Creamy Milanese classic finished with cold butter and aged Parmigiano.
   :servings: 4 portions
   :prep: 10 min
   :cook: 25 min
   :total: 35 min
   :difficulty: Easy
   :course: Mains
   :cuisine: Italian
   :diet: gluten-free
   :temp: 180 °C
   :image: risotto.png

   .. ingredients::
      320 g | Carnaroli rice
      1,2 l | warm chicken or vegetable stock
      0,5 g | saffron threads | steeped in warm stock
      80 g | Parmigiano-Reggiano, grated
      Salt, to taste

   .. steps::
      Toast rice with shallots for :timer:`2 min`.

      Add stock one ladle at a time over :timer:`18 min` until al dente.

   .. nutrition::
      :per: per portion
      :serving-weight: 360 g

      Calories | 440 kcal
      Protein | 12 g

   .. recipe-note::
      :type: pairing
      Serve with crisp Lugana white wine.
""",
        encoding="utf-8",
    )
    Sphinx(src, src, out, root / f"dt_{mode}", buildername="latex").build(force_all=True)
    return out


def test_pdf_light_and_dark_compile_and_page2_bg(tmp_path: Path) -> None:
    if not shutil.which("lualatex") or not shutil.which("make"):
        pytest.skip("lualatex/make not installed")
    pytest.importorskip("doxtr_theme_saffron")

    for dark in (False, True):
        out = _build_pdf(tmp_path, dark_mode=dark)
        proc = subprocess.run(
            ["make", "-C", str(out), "all-pdf", "LATEXOPTS=-interaction=nonstopmode"],
            capture_output=True,
            text=True,
            check=False,
        )
        pdfs = list(out.glob("*.pdf"))
        assert pdfs, f"LuaLaTeX failed ({dark}): {proc.stdout[-1500:]}\n{proc.stderr[-1000:]}"
        pdf_path = pdfs[0]
        assert pdf_path.read_bytes().startswith(b"%PDF-")

        if shutil.which("pdftotext"):
            txt_proc = subprocess.run(["pdftotext", str(pdf_path), "-"], capture_output=True, text=True, check=True)
            assert "Per 100 g (mixed):" in txt_proc.stdout
            assert "122 kcal" in txt_proc.stdout

        if shutil.which("pdftoppm"):
            prefix = tmp_path / f"pg_{'dark' if dark else 'light'}"
            subprocess.run(["pdftoppm", "-png", "-r", "72", "-f", "1", "-l", "4", str(pdf_path), str(prefix)], check=True)
            pages = sorted(tmp_path.glob(f"pg_{'dark' if dark else 'light'}-*.png"))
            assert len(pages) >= 2
            # Verify dark mode page 2+ stays dark (never reverts to white!)
            if dark:
                img = Image.open(pages[-1]).convert("RGB")
                r, g, b = img.getpixel((10, 10))
                assert (r + g + b) / 3 < 70, f"Dark PDF page reverted light: RGB={(r, g, b)}"


def test_pdf_category_parts_light_dark_and_maltese(tmp_path: Path) -> None:
    if not shutil.which("lualatex") or not shutil.which("make"):
        pytest.skip("lualatex/make not installed")
    pytest.importorskip("doxtr_theme_saffron")

    assert (pdf_saffron.ASSETS_DIR / "saffron_part_bg_light.jpg").is_file()
    assert (pdf_saffron.ASSETS_DIR / "saffron_part_bg_dark.jpg").is_file()

    def _build_parts(mode: str, dark_mode: bool, lang: str) -> Path:
        src = tmp_path / f"parts_src_{mode}"
        out = tmp_path / f"parts_out_{mode}"
        (src / "bread-baking").mkdir(parents=True, exist_ok=True)
        (src / "breakfast").mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (480, 300), (175, 118, 72)).save(src / "hobz.jpg")

        cat_bread = "Ħobż u Ħami" if lang == "mt" else "Bread & Baking"
        cat_bf = "Kolazzjon" if lang == "mt" else "Breakfast & Brunch"
        (src / "conf.py").write_text(
            f"""
project = "OpenRecipe Test"
author = "Test Baker"
release = "0.4.0"
language = {lang!r}
extensions = ["doxtr_theme_saffron"]
doxtr_dark_mode = {dark_mode}
latex_toplevel_sectioning = "part"
latex_elements = {{"extraclassoptions": "openany,oneside"}}
""",
            encoding="utf-8",
        )
        (src / "index.rst").write_text(
            """
OpenRecipe Test
===============

.. toctree::
   :maxdepth: 2

   bread-baking/index
   breakfast/index
""",
            encoding="utf-8",
        )
        (src / "bread-baking" / "index.rst").write_text(
            f"{cat_bread}\n{'=' * len(cat_bread)}\n\n.. toctree::\n   hobz\n",
            encoding="utf-8",
        )
        (src / "bread-baking" / "hobz.rst").write_text(
            """
Ħobż tal-Malti
==============

.. recipe:: Ħobż tal-Malti
   :id: hobz-tal-malti
   :servings: 2 loaves
   :total: 120 min
   :course: Bread & Baking
   :image: ../hobz.jpg

   .. ingredients::
      500 g | bread flour
      350 ml | water
      10 g | sea salt

   .. steps::
      Shape and bake until crusty for :timer:`40 min`.
""",
            encoding="utf-8",
        )
        (src / "breakfast" / "index.rst").write_text(
            f"{cat_bf}\n{'=' * len(cat_bf)}\n\nSimple morning dishes.\n",
            encoding="utf-8",
        )
        Sphinx(src, src, out, tmp_path / f"parts_dt_{mode}", buildername="latex").build(force_all=True)
        return out

    for mode, dark, lang, expected_bg, expected_part_txt in (
        ("light", False, "en", "saffron_part_bg_light.jpg", "Bread & Baking"),
        ("dark", True, "en", "saffron_part_bg_dark.jpg", "Bread & Baking"),
        ("mt_dark", True, "mt", "saffron_part_bg_dark.jpg", "Ħobż u Ħami"),
    ):
        out = _build_parts(mode, dark, lang)
        assert (out / expected_bg).is_file(), f"Missing {expected_bg} in {out}"
        tex_txt = next(out.glob("*.tex")).read_text(encoding="utf-8")
        assert expected_bg in tex_txt
        assert r"\part{" in tex_txt

        proc = subprocess.run(
            ["make", "-C", str(out), "all-pdf", "LATEXOPTS=-interaction=nonstopmode"],
            capture_output=True,
            text=True,
            check=False,
        )
        pdfs = list(out.glob("*.pdf"))
        assert pdfs, f"LuaLaTeX failed ({mode}): {proc.stdout[-1500:]}\n{proc.stderr[-1000:]}"
        pdf_path = pdfs[0]

        if shutil.which("pdftotext"):
            txt = subprocess.run(["pdftotext", str(pdf_path), "-"], capture_output=True, text=True, check=True).stdout
            assert expected_part_txt in txt, f"Missing '{expected_part_txt}' in PDF text ({mode})"
            assert "Ħobż tal-Malti" in txt
            if lang == "mt":
                assert "Taqsima" in txt
                assert "Werrej" in txt

        if shutil.which("pdftoppm"):
            prefix = tmp_path / f"part_pg_{mode}"
            subprocess.run(["pdftoppm", "-png", "-r", "96", "-f", "1", "-l", "5", str(pdf_path), str(prefix)], check=True)
            pages = sorted(tmp_path.glob(f"part_pg_{mode}-*.png"))
            assert len(pages) >= 3
            # Find the Part divider page via pdftotext per page or check corner variance across rendered pages
            found_artwork = False
            for pg_path in pages:
                im = Image.open(pg_path).convert("RGB")
                pw, ph = im.size
                # Sample top-left botanical corner patch
                cropped = im.crop((int(pw * 0.04), int(ph * 0.04), int(pw * 0.25), int(ph * 0.20)))
                patch = list(cropped.get_flattened_data() if hasattr(cropped, "get_flattened_data") else cropped.getdata())
                lum = [0.299 * r + 0.587 * g + 0.114 * b for r, g, b in patch]
                spread = max(lum) - min(lum)
                if spread > 55:
                    found_artwork = True
                    # Confirm dark vs light background tone in the open center-edge margin
                    cr, cg, cb = im.getpixel((int(pw * 0.5), int(ph * 0.22)))
                    avg_mid = (cr + cg + cb) / 3.0
                    if dark:
                        assert avg_mid < 70, f"Dark part page center too bright ({mode}): RGB={(cr, cg, cb)}"
                    else:
                        assert avg_mid > 200, f"Light part page center too dark ({mode}): RGB={(cr, cg, cb)}"
                    break
            assert found_artwork, f"No custom botanical artwork found on Part divider page ({mode})"
