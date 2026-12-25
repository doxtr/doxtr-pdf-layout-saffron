"""Saffron editorial cookbook Sphinx LuaLaTeX PDF layout engine."""

from __future__ import annotations

from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from typing import Any
import unicodedata

from doxtr_theme_core import (
    DEFAULT_CORE_THEME_SPEC,
    add_config_value_if_missing,
    compute_dark_palette,
    deep_update,
    get_active_theme,
    register_layout,
    resolve_theme_palettes,
)

__version__ = "0.5.1"

PACKAGE_DIR = Path(__file__).resolve().parent
LATEX_STYLES_DIR = PACKAGE_DIR / "latex_styles"
ASSETS_DIR = PACKAGE_DIR / "assets"

try:
    from doxtr_theme_saffron.i18n import normalize_lang as _normalize_lang, t as _i18n_t
except Exception:  # pragma: no cover - standalone fallback without doxtr-theme-saffron
    def _normalize_lang(raw: str | None, *, fallback: str = "en") -> str:
        code = str(raw or "").strip().lower().replace("_", "-").split("-", 1)[0]
        return code if code in {"en", "de", "fr", "it", "es", "mt"} else fallback

    def _i18n_t(lang: str | None, key: str, default: str | None = None, **kwargs: Any) -> str:
        fallbacks = {
            "recipe.per_100g_mixed": "Per 100 g (mixed)",
            "recipe.standard": "Recipe standard",
            "pdf.edition": "Edition",
        }
        return str(default or fallbacks.get(key, key))

register_layout(
    "pdf",
    "saffron",
    "doxtr_pdf_layout_saffron",
    priority=100,
)


def _escape_latex(text: str) -> str:
    replacements = {
        "\\": r"\textbackslash{}",
        "{": r"\{",
        "}": r"\}",
        "$": r"\$",
        "&": r"\&",
        "#": r"\#",
        "^": r"\textasciicircum{}",
        "_": r"\_",
        "~": r"\textasciitilde{}",
        "%": r"\%",
    }
    return "".join(replacements.get(ch, ch) for ch in str(text or ""))


def _hex_to_rgb_str(hex_color: str, fallback: str = "#A83B1A") -> str:
    clean = str(hex_color or fallback).strip().lstrip("#")
    if len(clean) == 3:
        clean = "".join(ch * 2 for ch in clean)
    if len(clean) != 6:
        clean = fallback.lstrip("#")
    r = int(clean[0:2], 16) / 255.0
    g = int(clean[2:4], 16) / 255.0
    b = int(clean[4:6], 16) / 255.0
    return f"{r:.4f}, {g:.4f}, {b:.4f}"


def _saffron_admon_variant(token: str) -> dict[str, str]:
    return {
        "title_background_color": f"dd:{token}",
        "title_icon_box_background_color": f"dd:{token}",
        "title_font_color": f"dd:{token}:contrast:fg:page",
        "title_icon_color": "dd:this:title_icon_box_background_color:contrast:fg:page",
        "content_background_color": "dd:surface",
        "content_background_color_nested": "dd:surface_alt",
        "content_font_color": "dd:text",
    }


def _saffron_need_variant(token: str) -> dict[str, str]:
    return {
        "title_background_color": f"dd:{token}",
        "title_font_color": f"dd:{token}:contrast:fg:page",
        "title_color": f"dd:{token}:contrast:fg:page",
        "title_icon_color": f"dd:{token}:contrast:fg:page",
        "segmentation_color": f"dd:{token}",
        "metadata_background_color": "dd:surface",
        "metadata_key_color": f"dd:{token}",
        "metadata_font_color": "dd:text_muted",
    }


_STATIC_NOTO_SANS_FILES = (
    "NotoSans-Regular.ttf",
    "NotoSans-Bold.ttf",
    "NotoSans-Italic.ttf",
    "NotoSans-BoldItalic.ttf",
)
_STATIC_NOTO_SANS_DIRS = (
    Path("/usr/share/texlive/texmf-dist/fonts/truetype/google/noto"),
    Path("/usr/share/fonts/truetype/noto"),
)


def _find_static_noto_sans_dir() -> Path | None:
    """Return directory holding all 4 static Noto Sans TTF faces, if installed."""
    for cand in _STATIC_NOTO_SANS_DIRS:
        if cand.is_dir() and all((cand / fname).is_file() for fname in _STATIC_NOTO_SANS_FILES):
            return cand
    return None


def _resolve_pdf_body_font(spec: Any) -> tuple[str, Path | None]:
    """Prefer static Noto Sans for PDF body/UI text; fall back to brand sans / Lato."""
    noto_dir = _find_static_noto_sans_dir()
    if noto_dir is not None:
        return "Noto Sans", noto_dir
    if shutil.which("fc-list"):
        try:
            proc = subprocess.run(
                ["fc-list", ":family=Noto Sans", "family"],
                capture_output=True,
                text=True,
                check=False,
                timeout=3,
            )
            if proc.returncode == 0 and any(line.strip() for line in proc.stdout.splitlines()):
                return "Noto Sans", None
        except Exception:
            pass
    fonts = getattr(spec, "fonts", None) or DEFAULT_CORE_THEME_SPEC.fonts
    return str(getattr(fonts, "sans_font", None) or "Lato"), None


def _build_saffron_pdf_defaults(spec: Any = None) -> dict[str, Any]:
    effective_spec = spec if spec is not None else DEFAULT_CORE_THEME_SPEC
    fonts = getattr(effective_spec, "fonts", None) or DEFAULT_CORE_THEME_SPEC.fonts
    body_font, _ = _resolve_pdf_body_font(effective_spec)
    main_font = body_font
    sans = body_font
    mono = getattr(fonts, "mono_font", None) or "IBM Plex Mono"
    h_font = body_font

    core_light = DEFAULT_CORE_THEME_SPEC.light.to_semantic_dict()
    core_dark = (
        DEFAULT_CORE_THEME_SPEC.dark.to_semantic_dict()
        if DEFAULT_CORE_THEME_SPEC.dark is not None
        else {}
    )
    spec_light = effective_spec.light.to_semantic_dict() if getattr(effective_spec, "light", None) else {}
    merged_light = {**core_light, **spec_light}
    semantic_defaults: dict[str, Any] = dict(merged_light)
    if effective_spec.name == "core":
        if core_dark:
            semantic_defaults["dark"] = core_dark
    elif getattr(effective_spec, "dark", None) is not None:
        spec_dark = effective_spec.dark.to_semantic_dict()
        semantic_defaults["dark"] = compute_dark_palette(
            merged_light,
            spec_dark,
            strategy=str(getattr(effective_spec, "dark_strategy", "auto") or "auto"),
        )

    return {
        "semantic_palette": semantic_defaults,
        "globals": {
            "light": {
                "show_release": True,
                "wcag_level": 4.5,
                "main_font": body_font,
                "main_font_options": "",
                "sans_font": body_font,
                "sans_font_options": "",
                "main_font_size": "10pt",
            },
            "dark": {"wcag_level": 4.5},
        },
        "title_page": {
            "template": "default",
            "page_color": "dd:page",
            "top_line": False,
            "title_font": h_font,
            "title_size": r"\fontsize{34pt}{40pt}\selectfont",
            "title_color": "dd:this:page_color:contrast:fg:text:aaa",
            "subtitle_font": main_font,
            "subtitle_size": r"\fontsize{15pt}{21pt}\selectfont",
            "subtitle_color": "dd:this:page_color:contrast:fg:text_muted",
            "author_font": sans,
            "author_size": r"\fontsize{12pt}{16pt}\selectfont",
            "author_color": "dd:this:page_color:contrast:fg:primary",
            "date_font": sans,
            "date_size": r"\fontsize{10pt}{14pt}\selectfont",
            "date_color": "dd:this:page_color:contrast:fg:text_muted",
            "release_version_font": mono,
            "release_version_size": r"\fontsize{9pt}{12pt}\selectfont",
            "release_version_color": "dd:this:page_color:contrast:fg:accent",
        },
        "headings": {
            "align": "left",
            "numbers_in_margin": False,
            "chapter": {
                "font": h_font,
                "size": r"\fontsize{24pt}{30pt}\selectfont",
                "color": "dd:text",
                "line_color": "dd:primary",
                "number_font": sans,
                "number_color": "dd:primary",
            },
            "section": {
                "font": h_font,
                "size": r"\fontsize{17pt}{22pt}\selectfont",
                "color": "dd:primary",
                "number_font": sans,
                "number_color": "dd:accent",
            },
            "subsection": {
                "font": h_font,
                "size": r"\fontsize{13.5pt}{18pt}\selectfont",
                "color": "dd:text",
                "number_font": sans,
                "number_color": "dd:secondary",
            },
            "subsubsection": {
                "font": sans,
                "size": r"\fontsize{11pt}{15pt}\selectfont",
                "color": "dd:text_muted",
                "number_font": sans,
                "number_color": "dd:text_muted",
            },
        },
        "parts": {
            "font": h_font,
            "size": r"\fontsize{34pt}{38pt}\selectfont",
            "color": "dd:text",
            "number_font": sans,
            "number_color": "dd:primary",
            "number_part_font": sans,
            "number_part_size": r"\fontsize{11pt}{14pt}\selectfont",
            "number_part_color": "dd:primary",
            "number_number_font": h_font,
            "number_number_size": r"\fontsize{16pt}{20pt}\selectfont",
            "number_number_color": "dd:accent",
        },
        "epigraphs": {
            "font": main_font,
            "color": "dd:text_muted",
            "author_font": sans,
            "author_color": "dd:primary",
        },
        "draft": {"color": "dd:border", "font": mono},
        "admonitions": {
            "generic": _saffron_admon_variant("primary"),
            "note": _saffron_admon_variant("info"),
            "tip": _saffron_admon_variant("success"),
            "hint": _saffron_admon_variant("secondary"),
            "important": _saffron_admon_variant("primary"),
            "warning": _saffron_admon_variant("warning"),
            "caution": _saffron_admon_variant("accent"),
            "danger": _saffron_admon_variant("danger"),
            "error": _saffron_admon_variant("danger"),
            "attention": _saffron_admon_variant("warning"),
            "seealso": _saffron_admon_variant("secondary"),
        },
        "needs": {
            "generic": _saffron_need_variant("primary"),
            "req": _saffron_need_variant("secondary"),
            "spec": _saffron_need_variant("info"),
            "decision": _saffron_need_variant("success"),
            "risk": _saffron_need_variant("danger"),
        },
        "highlights": {
            "title_font": sans,
            "title_font_color": "dd:primary",
            "border_color": "dd:accent",
            "content_font_color": "dd:text",
            "content_background_color": "dd:surface",
        },
        "todo": {
            "title_font": sans,
            "title_font_color": "dd:warning:contrast:fg:page",
            "title_background_color": "dd:warning",
            "content_font_color": "dd:text",
            "content_background_color": "dd:surface",
        },
        "code": {
            "generic": {
                "style": "default",
                "show_mac_dots": False,
                "border_width": "0.5pt",
                "title_font": sans,
                "title_background_color": "dd:surface_alt",
                "title_font_color": "dd:text",
                "icon_color": "dd:primary",
                "content_font": mono,
                "content_font_size": r"\fontsize{8.5pt}{11.5pt}\selectfont",
                "content_background_color": "dd:code_bg",
                "content_font_color": "dd:code_fg",
                "border_color": "dd:border",
            },
        },
        "tables": {
            "generic": {
                "title_style": "classic",
                "caption_position": "top",
                "header_background_color": "dd:surface_alt",
                "header_font_color": "dd:text",
                "header_font": sans,
                "header_font_size": r"\fontsize{9.5pt}{12pt}\selectfont",
                "row_color_odd": "dd:surface",
                "row_color_even": "dd:page",
                "border_color": "dd:border",
                "title_background_color": "dd:primary",
                "title_font_color": "dd:primary:contrast:fg:page",
                "title_font": sans,
                "title_font_size": r"\fontsize{9.5pt}{12pt}\selectfont",
                "title_background_fade_mask_color": "dd:page",
            },
        },
        "figures": {
            "generic": {
                "caption_background_color": "dd:page",
                "caption_font_color": "dd:text_muted",
                "caption_font": main_font,
                "caption_font_size": r"\fontsize{9.5pt}{12.5pt}\selectfont",
                "caption_padding": "2pt",
                "caption_align": "center",
            },
        },
        "sidebar": {
            "border_radius": "4pt",
            "border_width": "0.5pt",
            "border_color": "dd:border",
            "title_font": sans,
            "title_background_color": "dd:primary",
            "title_font_color": "dd:primary:contrast:fg:page",
            "title_icon_color": "dd:primary:contrast:fg:page",
            "subtitle_font": sans,
            "subtitle_font_color": "dd:primary",
            "content_font_color": "dd:text",
            "content_background_color": "dd:surface",
        },
        "topic": {
            "title_position": "top",
            "border_width": "0.5pt",
            "cutaway_depth": "0pt",
            "title_font": h_font,
            "title_background_color": "dd:primary",
            "title_font_color": "dd:primary:contrast:fg:page",
            "title_icon_color": "dd:primary:contrast:fg:page",
            "border_color": "dd:border",
            "bottom_frame_color": "dd:primary",
            "cutaway_fill_color": "dd:page",
            "content_font_color": "dd:text",
            "content_background_color": "dd:surface",
        },
        "contents": {
            "border_width": "0.5pt",
            "cutaway_depth": "0pt",
            "title_font": h_font,
            "title_background_color": "dd:primary",
            "title_font_color": "dd:primary:contrast:fg:page",
            "title_icon_color": "dd:primary:contrast:fg:page",
            "border_color": "dd:border",
            "bottom_frame_color": "dd:primary",
            "cutaway_fill_color": "dd:page",
            "content_font_color": "dd:text",
            "content_background_color": "dd:surface",
        },
        "toc": {
            "title_font": h_font,
            "title_color": "dd:text",
            "chapter_font": sans,
            "chapter_color": "dd:text",
            "section_font": sans,
            "section_color": "dd:text",
            "subsection_font": sans,
            "subsection_color": "dd:text_muted",
            "dot_leader_color": "dd:border",
            "page_number_font": body_font,
            "page_number_color": "dd:primary",
        },
        "links": {
            "inner_color": "dd:link",
            "outer_color": "dd:primary",
        },
    }


def _resolve_logo_file(config: Any, spec: Any, *, is_dark: bool, confdir: Path | None) -> str:
    custom_logo = getattr(config, "latex_logo", None)
    if custom_logo:
        raw_path = Path(str(custom_logo))
        if not raw_path.is_file() and confdir is not None:
            raw_path = confdir / raw_path
        if is_dark and raw_path.is_file():
            stem = raw_path.stem
            for light_suf, dark_suf in (("-light", "-dark"), ("_light", "_dark")):
                if stem.endswith(light_suf):
                    dark_cand = raw_path.with_name(stem[: -len(light_suf)] + dark_suf + raw_path.suffix)
                    if dark_cand.is_file():
                        raw_path = dark_cand
                        break
        if raw_path.is_file():
            if str(raw_path) not in config.latex_additional_files:
                config.latex_additional_files.append(str(raw_path))
            return raw_path.name
    branding = getattr(spec, "branding", None)
    cand = getattr(branding, "logo_dark" if is_dark else "logo_light", "") if branding else ""
    if cand and Path(cand).is_file():
        if cand not in config.latex_additional_files:
            config.latex_additional_files.append(cand)
        return Path(cand).name
    return ""


def _resolve_cover_bg_file(config: Any, *, is_dark: bool, confdir: Path | None) -> str:
    enabled = bool(getattr(config, "doxtr_theme_saffron_cover_bg_enabled", True))
    if not enabled:
        return ""
    override_attr = "doxtr_theme_saffron_cover_bg_dark" if is_dark else "doxtr_theme_saffron_cover_bg_light"
    override_raw = str(getattr(config, override_attr, "") or "").strip()
    cand_path: Path | None = None
    if override_raw:
        p = Path(override_raw)
        if not p.is_file() and confdir is not None:
            p = confdir / p
        if p.is_file():
            cand_path = p
    if cand_path is None:
        default_path = ASSETS_DIR / "saffron_cover_bg.jpg"
        if default_path.is_file():
            cand_path = default_path
    if cand_path is None:
        return ""
    abs_str = str(cand_path.resolve())
    if abs_str not in config.latex_additional_files:
        config.latex_additional_files.append(abs_str)
    return cand_path.name


def _resolve_part_bg_file(config: Any, *, is_dark: bool, confdir: Path | None) -> str:
    enabled = bool(getattr(config, "doxtr_theme_saffron_part_bg_enabled", True))
    if not enabled:
        return ""
    override_attr = "doxtr_theme_saffron_part_bg_dark" if is_dark else "doxtr_theme_saffron_part_bg_light"
    override_raw = str(getattr(config, override_attr, "") or "").strip()
    cand_path: Path | None = None
    if override_raw:
        p = Path(override_raw)
        if not p.is_file() and confdir is not None:
            p = confdir / p
        if p.is_file():
            cand_path = p
    if cand_path is None:
        default_name = "saffron_part_bg_dark.jpg" if is_dark else "saffron_part_bg_light.jpg"
        default_path = ASSETS_DIR / default_name
        if default_path.is_file():
            cand_path = default_path
    if cand_path is None:
        return ""
    abs_str = str(cand_path.resolve())
    if abs_str not in config.latex_additional_files:
        config.latex_additional_files.append(abs_str)
    return cand_path.name


_CANONICAL_PART_FALLBACK_ALIASES: dict[str, tuple[str, ...]] = {
    "bread-baking": ("bread-baking", "bread-and-baking", "bread", "baking"),
    "breakfast": ("breakfast", "breakfast-brunch", "breakfast-and-brunch"),
    "mains": ("mains", "main-courses", "main-dishes"),
    "soups-salads": ("soups-salads", "soups-and-salads", "soups", "salads"),
    "sides-starters": ("sides-starters", "sides-and-starters", "starters", "sides"),
    "desserts": ("desserts", "dessert", "sweets"),
    "drinks": ("drinks", "beverages"),
    "pantry-sauces": ("pantry-sauces", "pantry-and-sauces", "pantry", "sauces"),
}


def _fold_part_key(raw: str) -> str:
    txt = str(raw or "").strip()
    if not txt:
        return ""
    try:
        from doxtr_theme_saffron.i18n import fold_text

        folded = fold_text(txt)
    except Exception:
        decomposed = unicodedata.normalize("NFKD", txt.replace("ħ", "h").replace("Ħ", "H").replace("ß", "ss"))
        folded = "".join(ch for ch in decomposed if not unicodedata.combining(ch)).lower()
    return re.sub(r"[^a-z0-9]+", "-", folded).strip("-")


DEFAULT_HERO_DARKEN = 0.55


def normalize_hero_darken(value: Any, *, default: float = DEFAULT_HERO_DARKEN) -> float:
    """Normalize hero darkening setting to a float fraction in ``[0.0, 0.95]``.

    Accepts ``None``/``""`` (default ``0.55``), booleans (``False -> 0.0``,
    ``True -> default``), fractions (``0.55``), percentages (``55``, ``"55%"``),
    and clamps out-of-range values safely.
    """
    if value is None or value == "":
        return max(0.0, min(0.95, float(default)))
    if isinstance(value, bool):
        return max(0.0, min(0.95, float(default))) if value else 0.0
    if isinstance(value, str):
        raw = value.strip()
        if not raw:
            return max(0.0, min(0.95, float(default)))
        if raw.endswith("%"):
            num = float(raw[:-1].strip()) / 100.0
        else:
            num = float(raw)
            if num > 1.0:
                num /= 100.0
    else:
        num = float(value)
        if num > 1.0:
            num /= 100.0
    return max(0.0, min(0.95, num))


def _hero_darken_alpha(t: float, frac: float) -> float:
    """Return black dimming alpha at vertical position ``t in [0.0, 1.0]``.

    Linearly ramps from ``0.0`` (transparent) at the top (``t = 0.0``) to
    ``frac`` at the midpoint (``t = 0.5``), then holds a fixed ``frac`` across
    the entire lower half (``0.5 <= t <= 1.0``).
    """
    if frac <= 0.0:
        return 0.0
    pos = max(0.0, min(1.0, float(t)))
    if pos < 0.5:
        return frac * (pos / 0.5)
    return frac


def _hero_scrim_alpha(t: float) -> float:
    """Return warm espresso bottom readability scrim alpha at ``t in [0.0, 1.0]``."""
    u = min(1.0, max(0.0, float(t) / 0.92))
    return 0.62 * (3.0 * u * u - 2.0 * u * u * u)


def build_hero_overlay_png(
    dst_path: Path | str,
    darken: float | int | str = DEFAULT_HERO_DARKEN,
    *,
    include_scrim: bool = True,
    width: int = 16,
    height: int = 512,
    clamp_darken: bool = True,
) -> Path:
    """Generate a standard RGBA PNG hero gradient + lower-half dim overlay.

    Avoids TikZ ``path fading`` (``/SMask /S /Luminosity`` Form XObjects), which
    Apple Quartz/PDFKit can drop or mis-render.
    """
    from PIL import Image

    frac = (
        normalize_hero_darken(darken)
        if clamp_darken
        else max(0.0, min(1.0, float(darken)))
    )
    scrim_rgb = (18, 13, 10)  # #120D0A warm espresso
    w = max(1, int(width))
    h = max(2, int(height))
    img = Image.new("RGBA", (w, h))
    pixels: list[tuple[int, int, int, int]] = []
    denom = float(h - 1)
    for y in range(h):
        t = y / denom
        a1 = _hero_darken_alpha(t, frac)
        a2 = _hero_scrim_alpha(t) if include_scrim else 0.0
        a_out = a1 + a2 * (1.0 - a1)
        if a_out > 0.0:
            rem = a2 * (1.0 - a1) / a_out
            r = round(scrim_rgb[0] * rem)
            g = round(scrim_rgb[1] * rem)
            b = round(scrim_rgb[2] * rem)
            a = round(255.0 * a_out)
            row_px = (r, g, b, a)
        else:
            row_px = (0, 0, 0, 0)
        pixels.extend([row_px] * w)
    img.putdata(pixels)
    dst = Path(dst_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    img.save(dst, "PNG", optimize=True)
    return dst


def darken_hero_image(
    src_path: Path | str,
    dst_path: Path | str,
    amount: float | int | str = DEFAULT_HERO_DARKEN,
) -> Path:
    """Apply the upper-half gradient and fixed lower-half dim (default 55%) via Pillow."""
    from PIL import Image

    frac = normalize_hero_darken(amount)
    src = Path(src_path)
    dst = Path(dst_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as im:
        has_alpha = im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)
        base_rgba = im.convert("RGBA")
        alpha_orig = base_rgba.getchannel("A") if has_alpha else None
        rgb_rgba = base_rgba.convert("RGB").convert("RGBA")
        if frac > 0.0:
            w, h = rgb_rgba.size
            denom = float(max(1, h - 1))
            overlay = Image.new("RGBA", (w, h))
            px: list[tuple[int, int, int, int]] = []
            for y in range(h):
                a = round(255.0 * _hero_darken_alpha(y / denom, frac))
                px.extend([(0, 0, 0, a)] * w)
            overlay.putdata(px)
            composited = Image.alpha_composite(rgb_rgba, overlay)
        else:
            composited = rgb_rgba
        if alpha_orig is not None:
            out = composited.convert("RGBA")
            out.putalpha(alpha_orig)
        else:
            out = composited.convert("RGB")
        suffix = dst.suffix.lower()
        if suffix in (".jpg", ".jpeg"):
            out.convert("RGB").save(dst, "JPEG", quality=90, optimize=True)
        else:
            out.save(dst)
    return dst


def _resolve_hero_overlay_files(
    config: Any,
    *,
    hero_darken: float,
    work_dir: Path | None,
) -> tuple[str, str, str]:
    """Build per-build hero gradient overlay PNG and register fallback masks."""
    target_dir = work_dir if work_dir is not None else (Path(tempfile.gettempdir()) / "doxtr_saffron_pdf")
    overlay_path = target_dir / "saffron_hero_overlay.png"
    build_hero_overlay_png(overlay_path, darken=hero_darken, include_scrim=True)

    additional = [
        p for p in list(getattr(config, "latex_additional_files", []) or [])
        if Path(str(p)).name != overlay_path.name
    ]
    additional.append(str(overlay_path.resolve()))

    scrim_path = ASSETS_DIR / "saffron_hero_scrim.png"
    mask_path = ASSETS_DIR / "saffron_hero_darken_mask.png"
    for bundled in (scrim_path, mask_path):
        if bundled.is_file():
            abs_str = str(bundled.resolve())
            if abs_str not in additional:
                additional.append(abs_str)
    config.latex_additional_files = additional
    return (
        overlay_path.name,
        scrim_path.name if scrim_path.is_file() else "",
        mask_path.name if mask_path.is_file() else "",
    )


def _resolve_part_bg_map(config: Any, *, is_dark: bool, confdir: Path | None) -> dict[str, str]:
    """Return slug/localized-name -> filename mapping for photorealistic Part dividers."""
    enabled = bool(getattr(config, "doxtr_theme_saffron_part_bg_enabled", True))
    if not enabled:
        return {}
    mapping: dict[str, str] = {}
    parts_dir = ASSETS_DIR / "parts"

    # Build localized alias lists per canonical category slug if saffron i18n data is present
    localized_by_slug: dict[str, set[str]] = {
        slug: set(aliases) for slug, aliases in _CANONICAL_PART_FALLBACK_ALIASES.items()
    }
    try:
        import json
        from doxtr_theme_saffron.schema_recipe import CANONICAL_CATEGORY_TREE

        i18n_dir = Path(__import__("doxtr_theme_saffron").__file__).resolve().parent / "data" / "i18n"
        slug_by_en = {label.lower(): slug for slug, label, _subs in CANONICAL_CATEGORY_TREE}
        for slug, label, _subs in CANONICAL_CATEGORY_TREE:
            k_en = _fold_part_key(label)
            if k_en:
                localized_by_slug.setdefault(slug, set()).add(k_en)
        if i18n_dir.is_dir():
            for jf in sorted(i18n_dir.glob("*.json")):
                courses = (json.loads(jf.read_text(encoding="utf-8")).get("courses") or {})
                for en_k, loc_v in courses.items():
                    slug = slug_by_en.get(str(en_k).strip().lower())
                    if slug:
                        for cand in (en_k, loc_v):
                            fk = _fold_part_key(str(cand))
                            if fk:
                                localized_by_slug.setdefault(slug, set()).add(fk)
    except Exception:
        pass

    if parts_dir.is_dir():
        for slug, aliases in localized_by_slug.items():
            cand = parts_dir / f"saffron_part_{slug}.jpg"
            if not cand.is_file():
                continue
            abs_str = str(cand.resolve())
            if abs_str not in config.latex_additional_files:
                config.latex_additional_files.append(abs_str)
            for key in aliases:
                if key:
                    mapping[key] = cand.name

    user_map = dict(getattr(config, "doxtr_theme_saffron_part_bg_map", None) or {})
    for raw_k, raw_v in user_map.items():
        fk = _fold_part_key(str(raw_k))
        if not fk:
            continue
        if isinstance(raw_v, dict):
            path_raw = str(raw_v.get("dark" if is_dark else "light") or raw_v.get("light") or raw_v.get("dark") or "").strip()
        else:
            path_raw = str(raw_v or "").strip()
        if not path_raw:
            continue
        p = Path(path_raw)
        if not p.is_file() and confdir is not None:
            p = confdir / p
        if p.is_file():
            abs_str = str(p.resolve())
            if abs_str not in config.latex_additional_files:
                config.latex_additional_files.append(abs_str)
            mapping[fk] = p.name
    return mapping


def _build_saffron_preamble_latex(
    config: Any,
    *,
    confdir: Path | None = None,
    work_dir: Path | None = None,
) -> str:
    spec, light_pal, dark_pal, _wcag, _dbg, scheme = resolve_theme_palettes(config)
    is_dark = bool(getattr(config, "doxtr_dark_mode", False)) or scheme == "dark"
    pal = dark_pal if is_dark else light_pal
    lang = _normalize_lang(getattr(config, "language", "en"))

    primary_rgb = _hex_to_rgb_str(pal.get("primary", "#A83B1A"))
    on_primary_rgb = _hex_to_rgb_str(pal.get("on_primary", "#FFFFFF"))
    secondary_rgb = _hex_to_rgb_str(pal.get("secondary", "#365B3B"))
    on_secondary_rgb = _hex_to_rgb_str(pal.get("on_secondary", "#FFFFFF"))
    accent_rgb = _hex_to_rgb_str(pal.get("accent", "#8C5300"))
    surface_rgb = _hex_to_rgb_str(pal.get("surface", "#F4EFE6"))
    surface_alt_rgb = _hex_to_rgb_str(pal.get("surface_alt", "#EAE2D4"))
    border_rgb = _hex_to_rgb_str(pal.get("border", "#D6CBB8"))
    muted_rgb = _hex_to_rgb_str(pal.get("text_muted", "#594C3F"))
    text_rgb = _hex_to_rgb_str(pal.get("text", "#241C15"))
    page_rgb = _hex_to_rgb_str(pal.get("page", "#FCF9F4"))

    meta = dict(getattr(config, "doxtr_theme_saffron_cookbook_meta", None) or {})
    project_title = str(meta.get("title") or getattr(config, "project", "") or "Cookbook")
    subtitle = str(meta.get("subtitle") or "")
    kicker = str(meta.get("kicker") if "kicker" in meta else ("Editorial Cookbook Collection" if meta else ""))
    author = str(meta.get("author") or getattr(config, "author", "") or "")
    edition = str(meta.get("edition") or getattr(config, "release", "") or "")
    date_str = str(meta.get("date") or getattr(config, "today", "") or "")
    short_title_tex = _escape_latex(project_title[:65] + ("…" if len(project_title) > 65 else ""))

    logo_file = ""
    show_logo = bool(getattr(config, "doxtr_theme_saffron_show_logo", True))
    if show_logo:
        logo_file = _resolve_logo_file(config, spec, is_dark=is_dark, confdir=confdir)

    cover_bg_file = _resolve_cover_bg_file(config, is_dark=is_dark, confdir=confdir)
    cover_bg_flag = r"\saffronCoverBgEnabledtrue" if cover_bg_file else r"\saffronCoverBgEnabledfalse"
    part_bg_file = _resolve_part_bg_file(config, is_dark=is_dark, confdir=confdir)
    part_bg_map = _resolve_part_bg_map(config, is_dark=is_dark, confdir=confdir)
    part_bg_flag = (
        r"\saffronPartBgEnabledtrue"
        if (part_bg_file or part_bg_map)
        else r"\saffronPartBgEnabledfalse"
    )
    dark_flag = r"\saffronIsDarkModetrue" if is_dark else r"\saffronIsDarkModefalse"
    part_bg_defs = "\n".join(
        rf"\expandafter\def\csname saffron@partbg@{k}\endcsname{{{v}}}"
        for k, v in sorted(part_bg_map.items())
    )
    hero_darken = normalize_hero_darken(
        getattr(config, "doxtr_theme_saffron_hero_darken", DEFAULT_HERO_DARKEN)
    )
    hero_darken_str = f"{hero_darken:.3f}"
    hero_overlay_file, hero_scrim_file, hero_darken_mask_file = _resolve_hero_overlay_files(
        config,
        hero_darken=hero_darken,
        work_dir=work_dir,
    )

    per_100_label = _escape_latex(f"{_i18n_t(lang, 'recipe.per_100g_mixed', default='Per 100 g (mixed)')}:")
    schema_label_raw = _i18n_t(lang, "recipe.standard", default="Standard")
    schema_label = _escape_latex("Recipe standard:" if lang == "en" else f"{schema_label_raw}:")
    edition_label = _escape_latex(_i18n_t(lang, "pdf.edition", default="Edition"))

    mt_babel_block = ""
    if lang == "mt":
        mt_babel_block = r"""
%% Maltese sectioning labels (Sphinx ExtBabel falls back to English for 'mt')
\makeatletter
\newcommand{\saffronApplyMalteseLabels}{%
  \renewcommand{\partname}{Taqsima}%
  \renewcommand{\chaptername}{Kapitlu}%
  \renewcommand{\contentsname}{Werrej}%
  \renewcommand{\figurename}{Figura}%
  \renewcommand{\tablename}{Tabella}%
  \renewcommand{\indexname}{Indi\v{c}i}%
}
\@ifundefined{captionsenglish}{}{\addto\captionsenglish{\saffronApplyMalteseLabels}}
\@ifundefined{addto}{}{\@ifundefined{extrasenglish}{}{\addto\extrasenglish{\saffronApplyMalteseLabels}}}
\AtBeginDocument{\saffronApplyMalteseLabels}
\@ifundefined{AfterEndPreamble}{}{\AfterEndPreamble{\saffronApplyMalteseLabels}}
\makeatother
"""

    show_logo_flag = r"\saffronShowLogotrue" if logo_file else r"\saffronShowLogofalse"
    logo_footer_cmd = (
        rf"{{\includegraphics[height=1.25em]{{{logo_file}}}}}" if logo_file else ""
    )

    return rf"""
%% ============================================================
%% DOXTR PDF LAYOUT SAFFRON — Editorial Cookbook Preamble
%% ============================================================
\definecolor{{saffronPrimary}}{{rgb}}{{{primary_rgb}}}
\definecolor{{saffronOnPrimary}}{{rgb}}{{{on_primary_rgb}}}
\definecolor{{saffronSecondary}}{{rgb}}{{{secondary_rgb}}}
\definecolor{{saffronOnSecondary}}{{rgb}}{{{on_secondary_rgb}}}
\definecolor{{saffronAccent}}{{rgb}}{{{accent_rgb}}}
\definecolor{{saffronSurface}}{{rgb}}{{{surface_rgb}}}
\definecolor{{saffronSurfaceAlt}}{{rgb}}{{{surface_alt_rgb}}}
\definecolor{{saffronBorder}}{{rgb}}{{{border_rgb}}}
\definecolor{{saffronMuted}}{{rgb}}{{{muted_rgb}}}
\definecolor{{saffronText}}{{rgb}}{{{text_rgb}}}
\definecolor{{saffronPage}}{{rgb}}{{{page_rgb}}}
%% Classical printed cookbook hero scrim palette (high-contrast in light & dark mode)
\definecolor{{saffronHeroScrim}}{{HTML}}{{120D0A}}
\definecolor{{saffronHeroText}}{{HTML}}{{FCF9F4}}
\definecolor{{saffronHeroSub}}{{HTML}}{{EFE7DA}}
\definecolor{{saffronHeroGold}}{{HTML}}{{F2BE54}}

\usepackage{{paracol}}
%% Matching-style HarfBuzz fallbacks for glyphs missing from display fonts (e.g. Maltese ĊċĠġĦħŻż)
\directlua{{
  if luaotfload and luaotfload.add_fallback then
    luaotfload.add_fallback("saffronTitleFallback", {{
      "Love Ya Like A Sister:mode=harf;",
      "Noto Sans:mode=harf;"
    }})
    luaotfload.add_fallback("saffronSubFallback", {{
      "Caveat:mode=harf;",
      "Noto Sans:mode=harf;"
    }})
    luaotfload.add_fallback("saffronMarkerFallback", {{
      "Caveat Brush:mode=harf;",
      "Noto Sans:mode=harf;"
    }})
  end
}}
%% Display fonts (Regular-only where applicable; graceful fallbacks if absent)
\IfFontExistsTF{{Fredericka the Great}}{{%
  \newfontfamily\saffronTitleFont{{Fredericka the Great}}[Renderer=HarfBuzz, RawFeature={{fallback=saffronTitleFallback}}]%
}}{{\IfFontExistsTF{{Love Ya Like A Sister}}{{%
  \newfontfamily\saffronTitleFont{{Love Ya Like A Sister}}[Renderer=HarfBuzz, RawFeature={{fallback=saffronTitleFallback}}]%
}}{{\IfFontExistsTF{{Cabin Sketch}}{{%
  \newfontfamily\saffronTitleFont{{Cabin Sketch}}[Renderer=HarfBuzz]%
}}{{\IfFontExistsTF{{Ribeye Marrow}}{{%
  \newfontfamily\saffronTitleFont{{Ribeye Marrow}}[Renderer=HarfBuzz]%
}}{{%
  \newcommand{{\saffronTitleFont}}{{\rmfamily\bfseries}}%
}}}}}}}}
\IfFontExistsTF{{Solitreo}}{{%
  \newfontfamily\saffronSubtitleFont{{Solitreo}}[Renderer=HarfBuzz, RawFeature={{fallback=saffronSubFallback}}]%
}}{{\IfFontExistsTF{{Caveat}}{{%
  \newfontfamily\saffronSubtitleFont{{Caveat}}[Renderer=HarfBuzz, RawFeature={{fallback=saffronSubFallback}}]%
}}{{\IfFontExistsTF{{Kalam}}{{%
  \newfontfamily\saffronSubtitleFont{{Kalam}}[Renderer=HarfBuzz]%
}}{{%
  \newcommand{{\saffronSubtitleFont}}{{\itshape}}%
}}}}}}
\IfFontExistsTF{{Permanent Marker}}{{%
  \newfontfamily\saffronMarkerFont{{Permanent Marker}}[Renderer=HarfBuzz, RawFeature={{fallback=saffronMarkerFallback}}]%
}}{{\IfFontExistsTF{{Caveat Brush}}{{%
  \newfontfamily\saffronMarkerFont{{Caveat Brush}}[Renderer=HarfBuzz, RawFeature={{fallback=saffronMarkerFallback}}]%
}}{{\IfFontExistsTF{{Sedgwick Ave}}{{%
  \newfontfamily\saffronMarkerFont{{Sedgwick Ave}}[Renderer=HarfBuzz]%
}}{{%
  \newcommand{{\saffronMarkerFont}}{{\sffamily\bfseries}}%
}}}}}}

\newif\ifsaffronShowLogo
{show_logo_flag}
\newif\ifsaffronCoverBgEnabled
{cover_bg_flag}
\newif\ifsaffronPartBgEnabled
{part_bg_flag}
\newif\ifsaffronPartPhotoMode
\saffronPartPhotoModefalse
\newif\ifsaffronIsDarkMode
{dark_flag}
\newif\ifsaffronCaptureNextChapter
\saffronCaptureNextChapterfalse
\newif\ifsaffronCaptureNextSection
\saffronCaptureNextSectionfalse
\newif\ifsaffronPageAlreadyOpen
\saffronPageAlreadyOpenfalse
\newif\ifsaffronFirstMeta
\saffronFirstMetatrue
\newsavebox{{\saffronHeroBox}}
\newdimen\saffronLeftM

\newcommand{{\saffronCoverBgFile}}{{{cover_bg_file}}}
\newcommand{{\saffronPartBgFile}}{{{part_bg_file}}}
\gdef\saffronPartBgKey{{}}
\gdef\saffronActivePartBgFile{{}}
\newcommand{{\saffronSetPartBgKey}}[1]{{\gdef\saffronPartBgKey{{#1}}}}
{part_bg_defs}
\newcommand{{\saffronCoverTitle}}{{{_escape_latex(project_title)}}}
\newcommand{{\saffronCoverSubtitle}}{{{_escape_latex(subtitle)}}}
\newcommand{{\saffronCoverKicker}}{{{_escape_latex(kicker)}}}
\newcommand{{\saffronCoverAuthor}}{{{_escape_latex(author)}}}
\newcommand{{\saffronCoverEdition}}{{{_escape_latex(edition)}}}
\newcommand{{\saffronCoverDate}}{{{_escape_latex(date_str)}}}
\newcommand{{\saffronLogoFile}}{{{logo_file}}}
\newcommand{{\saffronPerHundredLabel}}{{{per_100_label}}}
\newcommand{{\saffronSchemaLabel}}{{{schema_label}}}
\newcommand{{\saffronEditionLabel}}{{{edition_label}}}
\gdef\saffronPartSubtitleText{{}}
\gdef\saffronCapturedChapNum{{}}
\gdef\saffronCapturedChapTitle{{}}
\gdef\saffronCapturedSecNum{{}}
\gdef\saffronCapturedSecTitle{{}}
\gdef\saffronHeroImgFile{{}}
\gdef\saffronCardTitle{{}}
\gdef\saffronCardKicker{{}}
\gdef\saffronCardLocName{{}}
\gdef\saffronCardSubtitle{{}}
\newcommand{{\saffronSetPartSubtitle}}[1]{{\gdef\saffronPartSubtitleText{{#1}}}}
\newcommand{{\saffronPrepareRecipeChapter}}{{\global\saffronCaptureNextChaptertrue}}
\newcommand{{\saffronPrepareRecipeSection}}{{\global\saffronCaptureNextSectiontrue}}
{mt_babel_block}
\clubpenalty=10000
\widowpenalty=10000
\KOMAoptions{{headheight=20pt}}

%% Custom Saffron Category Part Divider Background (Light & Dark Mode)
\makeatletter
\renewcommand{{\ddpartfontcmd}}{{\saffronTitleFont\mdseries}}
\ifsaffronPartBgEnabled
  \renewcommand*{{\partheadstartvskip}}{{%
    \thispagestyle{{empty}}%
    \renewcommand{{\ddpartfontcmd}}{{\saffronTitleFont\mdseries}}%
    \null
  }}
  \renewcommand*{{\partlineswithprefixformat}}[3]{{%
    \renewcommand{{\ddpartfontcmd}}{{\saffronTitleFont\mdseries}}%
    \gdef\saffronCapturedChapNum{{}}%
    \gdef\saffronCapturedChapTitle{{}}%
    \saffronPartPhotoModefalse
    \gdef\saffronActivePartBgFile{{}}%
    \ifx\saffronPartBgKey\empty\else
      \ifcsname saffron@partbg@\saffronPartBgKey\endcsname
        \xdef\saffronActivePartBgFile{{\csname saffron@partbg@\saffronPartBgKey\endcsname}}%
        \saffronPartPhotoModetrue
      \fi
    \fi
    \ifx\saffronActivePartBgFile\empty
      \xdef\saffronActivePartBgFile{{\saffronPartBgFile}}%
    \fi
    \begin{{tikzpicture}}[remember picture, overlay]
      \ifx\saffronActivePartBgFile\empty\else
        \sbox{{\saffronHeroBox}}{{\includegraphics{{\saffronActivePartBgFile}}}}%
        \edef\saffron@partopts{{\directlua{{
          local bw = tex.box.saffronHeroBox.width
          local bh = tex.box.saffronHeroBox.height
          local tw = tex.dimen.paperwidth
          local th = tex.dimen.paperheight
          if bw > 0 and bh > 0 and (bw / bh) > (tw / th) then
            tex.print("height=" .. tostring(th) .. "sp")
          else
            tex.print("width=" .. tostring(tw) .. "sp")
          end
        }}}}%
        \begin{{scope}}
          \clip (current page.south west) rectangle (current page.north east);
          \node[inner sep=0pt, anchor=center] at (current page.center) {{%
            \expandafter\includegraphics\expandafter[\saffron@partopts]{{\saffronActivePartBgFile}}%
          }};
        \end{{scope}}
      \fi
      \ifsaffronPartPhotoMode
        \ifsaffronIsDarkMode
          \fill[saffronHeroScrim, opacity=0.40]
            (current page.south west) rectangle (current page.north east);
        \else
          \fill[saffronPage, opacity=0.06]
            (current page.south west) rectangle (current page.north east);
        \fi
        %% Editorial parchment/espresso reading plate centered over photo
        \fill[saffronPage, opacity=0.92, rounded corners=6pt]
          ([xshift=-76mm,yshift=-40mm]current page.center) rectangle
          ([xshift=76mm,yshift=40mm]current page.center);
      \else
        %% Editorial parchment/espresso reading plate centered over botanical divider
        \fill[saffronPage, opacity=0.89, rounded corners=6pt]
          ([xshift=-76mm,yshift=-40mm]current page.center) rectangle
          ([xshift=76mm,yshift=40mm]current page.center);
      \fi
      \draw[saffronBorder, line width=0.85pt, rounded corners=6pt]
        ([xshift=-76mm,yshift=-40mm]current page.center) rectangle
        ([xshift=76mm,yshift=40mm]current page.center);
      \draw[saffronAccent, line width=0.45pt, rounded corners=4.5pt]
        ([xshift=-73mm,yshift=-37mm]current page.center) rectangle
        ([xshift=73mm,yshift=37mm]current page.center);
      \draw[saffronPrimary, line width=1.2pt]
        ([xshift=-18mm,yshift=28mm]current page.center) -- ([xshift=18mm,yshift=28mm]current page.center);
      \draw[saffronPrimary, line width=0.8pt]
        ([xshift=-18mm,yshift=-28mm]current page.center) -- ([xshift=18mm,yshift=-28mm]current page.center);
      \fill[saffronAccent] (current page.center) ++(0,-28mm) circle (1.8pt);
      %% Dead-center Part kicker + Category Title + optional subtitle inside reading plate
      \node[anchor=center, align=center, text width=132mm, inner sep=0pt] at (current page.center) {{%
        #2\par\vspace{{9pt}}#3%
        \ifx\saffronPartSubtitleText\empty\else
          \par\vspace{{10pt}}{{\saffronSubtitleFont\fontsize{{14pt}}{{17.5pt}}\selectfont\color{{saffronMuted}}\saffronPartSubtitleText\par}}%
        \fi
      }};
    \end{{tikzpicture}}%
    \gdef\saffronPartBgKey{{}}%
    \gdef\saffronPartSubtitleText{{}}%
  }}
  \renewcommand*{{\partheadmidvskip}}{{}}
  \renewcommand*{{\partheadendvskip}}{{\vfill\null\clearpage}}
\fi

%% Capture recipe chapter/section headings into the full-bleed hero overlay
\newcommand{{\saffron@anchor}}{{%
  \@ifundefined{{hyper@anchorstart}}{{}}{{%
    \ifvmode
      \nointerlineskip\vbox to 0pt{{\vss\hbox{{\hyper@anchorstart{{\@currentHref}}\hyper@anchorend}}}}%
    \else
      \@ifundefined{{Hy@raisedlink}}{{}}{{\Hy@raisedlink{{\hyper@anchorstart{{\@currentHref}}\hyper@anchorend}}}}%
    \fi
  }}%
}}
\AtBeginDocument{{%
  \let\saffron@orig@chapter\chapter
  \renewcommand{{\chapter}}{{\@ifstar{{\saffron@chap@star}}{{\saffron@chap@nostar}}}}%
  \newcommand{{\saffron@chap@star}}[1]{{\global\saffronCaptureNextChapterfalse\global\saffronCaptureNextSectionfalse\gdef\saffronCapturedChapNum{{}}\gdef\saffronCapturedChapTitle{{}}\saffron@orig@chapter*{{#1}}}}%
  \newcommand{{\saffron@chap@nostar}}{{\@ifnextchar[{{\saffron@chap@opt}}{{\saffron@chap@noopt}}}}%
  \newcommand{{\saffron@chap@noopt}}[1]{{\saffron@chap@opt[#1]{{#1}}}}%
  \def\saffron@chap@opt[#1]#2{{%
    \ifsaffronCaptureNextChapter
      \global\saffronCaptureNextChapterfalse
      \clearpage
      \thispagestyle{{plain}}%
      \global\saffronPageAlreadyOpentrue
      \refstepcounter{{chapter}}%
      \saffron@anchor
      \addcontentsline{{toc}}{{chapter}}{{\protect\numberline{{\thechapter}}#1}}%
      \chaptermark{{#1}}%
      \xdef\saffronCapturedChapNum{{\thechapter}}%
      \gdef\saffronCapturedChapTitle{{#2}}%
    \else
      \ifsaffronCaptureNextSection
        \global\saffronCaptureNextSectionfalse
        \clearpage
        \thispagestyle{{plain}}%
        \global\saffronPageAlreadyOpentrue
        \refstepcounter{{chapter}}%
        \saffron@anchor
        \addcontentsline{{toc}}{{chapter}}{{\protect\numberline{{\thechapter}}#1}}%
        \chaptermark{{#1}}%
        \gdef\saffronCapturedChapNum{{}}%
        \gdef\saffronCapturedChapTitle{{}}%
        \xdef\saffronCapturedSecNum{{\thechapter}}%
        \gdef\saffronCapturedSecTitle{{#2}}%
      \else
        \global\saffronPageAlreadyOpenfalse
        \gdef\saffronCapturedChapNum{{}}%
        \gdef\saffronCapturedChapTitle{{}}%
        \saffron@orig@chapter[#1]{{#2}}%
      \fi
    \fi
  }}%
  \let\saffron@orig@section\section
  \renewcommand{{\section}}{{\@ifstar{{\saffron@sec@star}}{{\saffron@sec@nostar}}}}%
  \newcommand{{\saffron@sec@star}}[1]{{\global\saffronCaptureNextSectionfalse\saffron@orig@section*{{#1}}}}%
  \newcommand{{\saffron@sec@nostar}}{{\@ifnextchar[{{\saffron@sec@opt}}{{\saffron@sec@noopt}}}}%
  \newcommand{{\saffron@sec@noopt}}[1]{{\saffron@sec@opt[#1]{{#1}}}}%
  \def\saffron@sec@opt[#1]#2{{%
    \ifsaffronCaptureNextSection
      \global\saffronCaptureNextSectionfalse
      \ifsaffronPageAlreadyOpen
        \global\saffronPageAlreadyOpenfalse
        \thispagestyle{{plain}}%
      \else
        \clearpage
        \thispagestyle{{plain}}%
      \fi
      \refstepcounter{{section}}%
      \saffron@anchor
      \addcontentsline{{toc}}{{section}}{{\protect\numberline{{\thesection}}#1}}%
      \sectionmark{{#1}}%
      \xdef\saffronCapturedSecNum{{\thesection}}%
      \gdef\saffronCapturedSecTitle{{#2}}%
    \else
      \saffron@orig@section[#1]{{#2}}%
    \fi
  }}%
}}

%% ============================================================
%% Classical Printed Cookbook Recipe Card Layout
%% ============================================================
\newenvironment{{saffronRecipeCard}}[2]{{%
  \gdef\saffronCardTitle{{#1}}%
  \gdef\saffronCardKicker{{#2}}%
  \gdef\saffronHeroImgFile{{}}%
  \gdef\saffronCardLocName{{}}%
  \gdef\saffronCardSubtitle{{}}%
  \color{{saffronText}}%
}}{{%
  \par\vspace{{0.8em}}%
}}

\newcommand{{\saffronHeroDarken}}{{{hero_darken_str}}}
\newcommand{{\saffronHeroDarkenBaked}}{{{hero_darken_str}}}
\newcommand{{\saffronHeroOverlayFile}}{{{hero_overlay_file}}}
\newcommand{{\saffronHeroScrimFile}}{{{hero_scrim_file}}}
\newcommand{{\saffronHeroDarkenMaskFile}}{{{hero_darken_mask_file}}}
\newcommand{{\saffronSetHeroDarken}}[1]{{\renewcommand{{\saffronHeroDarken}}{{#1}}}}
\newcommand{{\saffronRecipeHeroImage}}[1]{{\gdef\saffronHeroImgFile{{#1}}}}
\newcommand{{\saffronRecipeLocalizedName}}[1]{{\gdef\saffronCardLocName{{#1}}}}
\newcommand{{\saffronRecipeSubtitle}}[1]{{\gdef\saffronCardSubtitle{{#1}}}}

\newcommand{{\saffronRenderRecipeHero}}{{%
  \ifx\saffronCapturedSecTitle\empty\clearpage\fi
  \thispagestyle{{plain}}%
  \Ifthispageodd{{\saffronLeftM=\dimexpr 1in+\hoffset+\oddsidemargin\relax}}{{\saffronLeftM=\dimexpr 1in+\hoffset+\evensidemargin\relax}}%
  \ifx\saffronHeroImgFile\empty
    %% Sleek tonal fallback banner when no hero photo is supplied (48mm)
    \begin{{tikzpicture}}[remember picture, overlay]
      \fill[saffronSurfaceAlt]
        (current page.north west) rectangle ([yshift=-48mm]current page.north east);
      \fill[saffronSurface, opacity=0.55]
        ([yshift=-18mm]current page.north west) rectangle ([yshift=-48mm]current page.north east);
      \fill[saffronPrimary]
        ([yshift=-48mm]current page.north west) rectangle ([yshift=-49.1mm]current page.north east);
      \draw[saffronBorder, line width=0.45pt]
        ([yshift=-45.8mm]current page.north west) -- ([yshift=-45.8mm]current page.north east);
      \ifx\saffronCapturedChapTitle\empty\else
        \node[anchor=north west, fill=saffronPage, draw=saffronBorder, line width=0.4pt,
          rounded corners=2pt, inner xsep=7pt, inner ysep=3.2pt, text=saffronPrimary,
          font=\sffamily\fontsize{{6.6pt}}{{8pt}}\selectfont\bfseries]
          at ([xshift=\saffronLeftM, yshift=-10mm]current page.north west)
          {{\MakeUppercase{{\chaptername\ \saffronCapturedChapNum\ \textperiodcentered\ \saffronCapturedChapTitle}}}};
      \fi
      \node[anchor=south west, align=left, text width=\textwidth, inner sep=0pt]
        at ([xshift=\saffronLeftM, yshift=-42.5mm]current page.north west) {{%
          \ifx\saffronCapturedSecNum\empty
            \ifx\saffronCardKicker\empty\else
              {{\sffamily\fontsize{{7.2pt}}{{9.5pt}}\selectfont\bfseries\color{{saffronPrimary}}\MakeUppercase{{\saffronCardKicker}}\par}}\vspace{{2.5pt}}%
            \fi
          \else
            {{\sffamily\fontsize{{7.2pt}}{{9.5pt}}\selectfont\bfseries\color{{saffronAccent}}\saffronCapturedSecNum\hspace{{0.45em}}\textcolor{{saffronBorder}}{{\textbar}}\hspace{{0.45em}}\ifx\saffronCardKicker\empty\else\color{{saffronPrimary}}\MakeUppercase{{\saffronCardKicker}}\fi\par}}\vspace{{2.5pt}}%
          \fi
          {{\saffronTitleFont\fontsize{{26pt}}{{29pt}}\selectfont\color{{saffronText}}\saffronCardTitle\par}}%
          \ifx\saffronCardLocName\empty\else
            \vspace{{1.5pt}}{{\sffamily\fontsize{{9.5pt}}{{12pt}}\selectfont\itshape\color{{saffronPrimary}}\saffronCardLocName\par}}%
          \fi
          \ifx\saffronCardSubtitle\empty\else
            \vspace{{2.5pt}}{{\saffronSubtitleFont\fontsize{{13pt}}{{15pt}}\selectfont\color{{saffronMuted}}\saffronCardSubtitle\par}}%
          \fi
        }};
    \end{{tikzpicture}}%
    \vspace*{{\dimexpr 49.1mm - (1in + \voffset + \topmargin + \headheight + \headsep) - 1.5mm \relax}}%
  \else
    %% Full-bleed top-third cover-cropped hero image (84mm ~= 28.3% of A4) with layered espresso scrim typography
    \sbox{{\saffronHeroBox}}{{\includegraphics{{\saffronHeroImgFile}}}}%
    \edef\saffron@coveropts{{\directlua{{
      local bw = tex.box.saffronHeroBox.width
      local bh = tex.box.saffronHeroBox.height
      local tw = tex.dimen.paperwidth
      local th = tex.sp("84mm")
      if bw > 0 and bh > 0 and (bw / bh) > (tw / th) then
        tex.print("height=84.2mm")
      else
        tex.print("width=" .. tostring(tw) .. "sp")
      end
    }}}}%
    \begin{{tikzpicture}}[remember picture, overlay]
      \begin{{scope}}
        \clip (current page.north west) rectangle ([yshift=-84mm]current page.north east);
        \node[inner sep=0pt, anchor=center] at ([yshift=-42mm]current page.north) {{%
          \expandafter\includegraphics\expandafter[\saffron@coveropts]{{\saffronHeroImgFile}}%
        }};
      \end{{scope}}
      %% Apple-PDFKit-safe RGBA PNG overlay: transparent top -> configured midpoint dim -> fixed lower-half dim + espresso scrim
      \ifx\saffronHeroDarken\saffronHeroDarkenBaked
        \node[inner sep=0pt, anchor=north west] at (current page.north west) {{%
          \includegraphics[width=\paperwidth, height=84mm, keepaspectratio=false]{{\saffronHeroOverlayFile}}%
        }};
      \else
        \node[inner sep=0pt, anchor=north west] at (current page.north west) {{%
          \includegraphics[width=\paperwidth, height=84mm, keepaspectratio=false]{{\saffronHeroScrimFile}}%
        }};
        \ifdim\saffronHeroDarken pt>0pt
          \node[inner sep=0pt, anchor=north west, opacity=\saffronHeroDarken] at (current page.north west) {{%
            \includegraphics[width=\paperwidth, height=84mm, keepaspectratio=false]{{\saffronHeroDarkenMaskFile}}%
          }};
        \fi
      \fi
      %% Subtle warm bottom rule & crisp inset hairline
      \fill[saffronPrimary]
        ([yshift=-84mm]current page.north west) rectangle ([yshift=-85.2mm]current page.north east);
      \draw[saffronHeroText, opacity=0.32, line width=0.4pt]
        ([xshift=\saffronLeftM, yshift=-81mm]current page.north west) -- ([xshift=\saffronLeftM+\textwidth, yshift=-81mm]current page.north west);
      %% Optional localized chapter ribbon at top-left
      \ifx\saffronCapturedChapTitle\empty\else
        \node[anchor=north west, fill=saffronHeroScrim, fill opacity=0.66, text opacity=1,
          draw=saffronHeroGold, draw opacity=0.55, line width=0.4pt,
          rounded corners=2pt, inner xsep=7.5pt, inner ysep=3.2pt, text=saffronHeroText,
          font=\sffamily\fontsize{{6.6pt}}{{8pt}}\selectfont\bfseries]
          at ([xshift=\saffronLeftM, yshift=-9.5mm]current page.north west)
          {{\MakeUppercase{{\chaptername\ \saffronCapturedChapNum\ \textperiodcentered\ \saffronCapturedChapTitle}}}};
      \fi
      %% Bottom-left layered section number, kicker, bold serif title, localized name & subtitle
      \node[anchor=south west, align=left, text width=\textwidth, inner sep=0pt]
        at ([xshift=\saffronLeftM, yshift=-77.5mm]current page.north west) {{%
          \ifx\saffronCapturedSecNum\empty
            \ifx\saffronCardKicker\empty\else
              {{\sffamily\fontsize{{7.2pt}}{{9.5pt}}\selectfont\bfseries\color{{saffronHeroSub}}\MakeUppercase{{\saffronCardKicker}}\par}}\vspace{{2.5pt}}%
            \fi
          \else
            {{\sffamily\fontsize{{7.4pt}}{{9.5pt}}\selectfont\bfseries\color{{saffronHeroGold}}\saffronCapturedSecNum\hspace{{0.48em}}\textcolor{{saffronHeroSub}}{{\textperiodcentered}}\hspace{{0.48em}}\ifx\saffronCardKicker\empty\else\color{{saffronHeroSub}}\MakeUppercase{{\saffronCardKicker}}\fi\par}}\vspace{{2.6pt}}%
          \fi
          {{\saffronTitleFont\fontsize{{28pt}}{{31pt}}\selectfont\color{{saffronHeroText}}\saffronCardTitle\par}}%
          \ifx\saffronCardLocName\empty\else
            \vspace{{1.5pt}}{{\sffamily\fontsize{{9.8pt}}{{12pt}}\selectfont\itshape\color{{saffronHeroGold}}\saffronCardLocName\par}}%
          \fi
          \ifx\saffronCardSubtitle\empty\else
            \vspace{{2.4pt}}{{\saffronSubtitleFont\fontsize{{13.5pt}}{{15.5pt}}\selectfont\color{{saffronHeroSub}}\saffronCardSubtitle\par}}%
          \fi
        }};
    \end{{tikzpicture}}%
    \vspace*{{\dimexpr 85.2mm - (1in + \voffset + \topmargin + \headheight + \headsep) - 2.4mm \relax}}%
  \fi
  \par\noindent
  \gdef\saffronCapturedSecNum{{}}%
  \gdef\saffronCapturedSecTitle{{}}%
  \gdef\saffronHeroImgFile{{}}%
  \gdef\saffronCardLocName{{}}%
  \gdef\saffronCardSubtitle{{}}%
}}
\makeatother

%% Hairline Metadata Bar (separated by crisp thin vertical rules)
\newcommand{{\saffronMetaItem}}[2]{{%
  \ifsaffronFirstMeta\global\saffronFirstMetafalse\else\hspace{{0.48em}}\textcolor{{saffronBorder}}{{\rule[-0.25ex]{{0.45pt}}{{1.1em}}}}\hspace{{0.48em}}\fi
  \mbox{{\sffamily\fontsize{{6.2pt}}{{8.4pt}}\selectfont\bfseries\color{{saffronMuted}}\MakeUppercase{{#1}}\hspace{{0.28em}}%
  \fontsize{{7.4pt}}{{9pt}}\selectfont\bfseries\color{{saffronText}}#2}}%
}}
\newcommand{{\saffronRecipeMeta}}[1]{{%
  \global\saffronFirstMetatrue
  \begin{{tcolorbox}}[enhanced, sharp corners, colback=saffronSurface, colframe=saffronBorder,
    boxrule=0pt, toprule=0.55pt, bottomrule=0.55pt,
    left=6pt, right=6pt, top=4.2pt, bottom=4.2pt, before skip=0pt, after skip=5.5pt]
    \raggedright #1
  \end{{tcolorbox}}%
}}

\newcommand{{\saffronBadge}}[1]{{%
  \tikz[baseline=(b.base)]\node[rounded corners=2pt, draw=saffronSecondary, line width=0.4pt,
    fill=saffronSurface, text=saffronSecondary, inner xsep=4.5pt, inner ysep=1.5pt,
    font=\sffamily\fontsize{{6.5pt}}{{8pt}}\selectfont\bfseries](b){{\MakeUppercase{{#1}}}};\hspace{{0.3em}}%
}}
\newcommand{{\saffronRecipeBadges}}[1]{{\par\noindent #1\par\vspace{{5pt}}}}

%% Editorial Headnote + Diamond Ornament Divider
\newcommand{{\saffronRecipeSummary}}[1]{{%
  \par\noindent{{\fontsize{{9.2pt}}{{13.2pt}}\selectfont\color{{saffronText}}#1\par}}%
  \vspace{{3pt}}%
  \noindent\makebox[\linewidth][c]{{%
    {{\color{{saffronBorder}}\rule[0.35ex]{{22mm}}{{0.45pt}}}}\hspace{{3.5mm}}%
    \raisebox{{0.05ex}}{{\color{{saffronAccent}}\scriptsize$\diamond$}}%
    \hspace{{3.5mm}}{{\color{{saffronBorder}}\rule[0.35ex]{{22mm}}{{0.45pt}}}}%
  }}\par\vspace{{3pt}}%
}}

%% Two-Column Side-by-Side Cookbook Spread (34% Ingredients | 66% Instructions)
\newenvironment{{saffronRecipeSpread}}{{%
  \par\vspace{{2pt}}%
  \columnratio{{0.34}}%
  \setlength{{\columnsep}}{{7.5mm}}%
  \setlength{{\columnseprule}}{{0.45pt}}%
  \colseprulecolor{{saffronBorder}}%
  \footnotelayout{{m}}%
  \begin{{paracol}}{{2}}%
}}{{%
  \end{{paracol}}%
  \par\vspace{{3pt}}%
  \ifdim\pagegoal>\textheight\pagegoal=\textheight\fi
}}
\newcommand{{\saffronSpreadSwitch}}{{\switchcolumn}}

%% Column Heading Rule Helper (Permanent Marker Title Case + crisp terracotta bar aligned onto hairline)
\newcommand{{\saffronColumnHeading}}[1]{{%
  \par\noindent{{\saffronMarkerFont\fontsize{{12.5pt}}{{14.5pt}}\selectfont\color{{saffronPrimary}}#1\par}}%
  \nointerlineskip\vspace{{2.6pt}}%
  \noindent\makebox[0pt][l]{{\color{{saffronPrimary}}\rule{{14mm}}{{1.3pt}}}}{{\color{{saffronBorder}}\rule{{\linewidth}}{{0.45pt}}}}\par\vspace{{5pt}}%
}}

\newenvironment{{saffronIngredientsBox}}[1]{{%
  \saffronColumnHeading{{#1}}%
  \raggedright
  \fontsize{{8.3pt}}{{11.8pt}}\selectfont
}}{{%
  \par\vspace{{3pt}}%
}}

\newcommand{{\saffronIngredientGroup}}[1]{{%
  \par\vspace{{3pt}}\noindent{{\sffamily\fontsize{{7pt}}{{9pt}}\selectfont\bfseries\color{{saffronSecondary}}\MakeUppercase{{#1}}\par}}%
  \vspace{{1pt}}\noindent{{\color{{saffronBorder}}\rule{{\linewidth}}{{0.3pt}}\par}}\vspace{{1.8pt}}%
}}
\newcommand{{\saffronIngredientRow}}[3]{{%
  \par\noindent\hangindent=1.05em\hangafter=1%
  \ifx&#1&\else{{\sffamily\fontsize{{8pt}}{{11.2pt}}\selectfont\bfseries\color{{saffronPrimary}}#1}}\hspace{{0.35em}}\fi%
  {{\color{{saffronText}}#2}}%
  \ifx&#3&\else\ {{\itshape\color{{saffronMuted}}\textemdash{{}}\ #3}}\fi%
  \par\vspace{{1.1pt}}%
}}

\newcommand{{\saffronEquipmentList}}[2]{{%
  \par\vspace{{6pt}}%
  \noindent\begin{{minipage}}{{\linewidth}}%
  {{\sffamily\fontsize{{7.2pt}}{{9.2pt}}\selectfont\bfseries\color{{saffronMuted}}\MakeUppercase{{#1}}\par}}%
  \vspace{{1.6pt}}\noindent{{\color{{saffronBorder}}\rule{{\linewidth}}{{0.35pt}}\par}}\vspace{{2.5pt}}%
  \noindent{{\raggedright\fontsize{{7.9pt}}{{11.4pt}}\selectfont\color{{saffronMuted}}#2\par}}%
  \end{{minipage}}\par\vspace{{2pt}}%
}}

\newenvironment{{saffronSteps}}[1]{{%
  \saffronColumnHeading{{#1}}%
}}{{%
  \par\vspace{{2pt}}%
}}

\newcommand{{\saffronStep}}[2]{{%
  \begin{{list}}{{}}{{%
    \setlength{{\leftmargin}}{{20pt}}%
    \setlength{{\labelwidth}}{{15pt}}%
    \setlength{{\labelsep}}{{5pt}}%
    \setlength{{\topsep}}{{0pt}}%
    \setlength{{\partopsep}}{{0pt}}%
    \setlength{{\parsep}}{{0pt}}%
    \setlength{{\itemsep}}{{0pt}}%
  }}%
  \item[\hfill\raisebox{{-0.1ex}}{{\fontsize{{11pt}}{{12.5pt}}\selectfont\bfseries\color{{saffronPrimary}}#1}}]%
  {{\fontsize{{9.0pt}}{{13.2pt}}\selectfont\color{{saffronText}}#2\par}}%
  \end{{list}}\vspace{{3.6pt}}%
}}

%% Full-Width Footer Zone (Notes, Extra Gallery, Nutrition, Colophon)
\newenvironment{{saffronNote}}[1]{{%
  \par\needspace{{15mm}}\ifdim\pagegoal>\textheight\global\vsize=\textheight\pagegoal=\textheight\fi
  \begin{{tcolorbox}}[enhanced, sharp corners, colback=saffronSurface,
    colframe=saffronBorder, coltext=saffronText, boxrule=0pt,
    leftrule=2.2pt, borderline west={{2.2pt}}{{0pt}}{{saffronAccent}},
    left=10pt, right=10pt, top=4pt, bottom=4pt,
    before skip=3pt, after skip=3pt]%
  {{\sffamily\fontsize{{7pt}}{{9pt}}\selectfont\bfseries\color{{saffronAccent}}\MakeUppercase{{#1}}\par}}\vspace{{1pt}}%
  \fontsize{{8.4pt}}{{12pt}}\selectfont
}}{{%
  \end{{tcolorbox}}\par
}}

\newenvironment{{saffronGallery}}{{%
  \par\vspace{{4pt}}\begin{{center}}%
}}{{%
  \end{{center}}\par\vspace{{3pt}}%
}}

\newcommand{{\saffronNutritionStrip}}[2]{{%
  \par\needspace{{15mm}}\ifdim\pagegoal>\textheight\global\vsize=\textheight\pagegoal=\textheight\fi
  \begin{{tcolorbox}}[enhanced, sharp corners, colback=saffronSurface, colframe=saffronBorder,
    boxrule=0pt, toprule=0.4pt, bottomrule=0.4pt,
    left=9pt, right=9pt, top=4pt, bottom=4pt,
    before skip=3pt, after skip=2pt]
    {{\sffamily\fontsize{{6.8pt}}{{9pt}}\selectfont\bfseries\color{{saffronMuted}}\MakeUppercase{{#1}}\par}}\vspace{{1.5pt}}
    {{\sffamily\fontsize{{7.7pt}}{{10.8pt}}\selectfont\color{{saffronText}}#2}}
  \end{{tcolorbox}}\par
}}

\newcommand{{\saffronNutritionMixed}}[4]{{%
  \par\needspace{{18mm}}\ifdim\pagegoal>\textheight\global\vsize=\textheight\pagegoal=\textheight\fi
  \begin{{tcolorbox}}[enhanced, sharp corners, colback=saffronSurface, colframe=saffronBorder,
    boxrule=0pt, leftrule=2.2pt, toprule=0.4pt, bottomrule=0.4pt,
    borderline west={{2.2pt}}{{0pt}}{{saffronPrimary}},
    left=9pt, right=9pt, top=4.5pt, bottom=4.5pt,
    before skip=3pt, after skip=2pt]
    {{\sffamily\fontsize{{6.8pt}}{{8.8pt}}\selectfont\bfseries\color{{saffronMuted}}\MakeUppercase{{#1}}\ifx&#2&\else\ \textemdash{{}}\ \textmd{{\textit{{#2}}}}\fi\par}}\vspace{{2pt}}
    {{\sffamily\fontsize{{7.8pt}}{{10.8pt}}\selectfont\textbf{{\color{{saffronPrimary}}\saffronPerHundredLabel}}\ \color{{saffronText}}#4\par}}%
    \ifx&#3&\else\vspace{{1.5pt}}{{\sffamily\fontsize{{7.2pt}}{{10.2pt}}\selectfont\color{{saffronMuted}}#3\par}}\fi
  \end{{tcolorbox}}\par
}}

\newcommand{{\saffronSchemaRef}}[1]{{%
  \par\nopagebreak[4]\vspace{{2.5pt}}\noindent{{\sffamily\fontsize{{6.9pt}}{{9pt}}\selectfont\itshape\color{{saffronMuted}}\saffronSchemaLabel\ \href{{#1}}{{\textcolor{{saffronPrimary}}{{schema.org/Recipe}}}}}}\par
}}

\newcommand{{\saffronTimer}}[1]{{%
  \tikz[baseline=(t.base)]\node[rounded corners=2pt, draw=saffronSecondary, line width=0.35pt,
    fill=saffronSurface, text=saffronSecondary, inner xsep=3.2pt, inner ysep=1pt,
    font=\sffamily\fontsize{{7.3pt}}{{8.8pt}}\selectfont\bfseries](t){{#1}};%
}}

%% Running Cookbook Headers & Footers (Recipe Page 1 stays clean via \thispagestyle{{plain}})
\clearpairofpagestyles
\KOMAoptions{{headsepline=0.4pt, footsepline=0pt}}
\setkomafont{{pageheadfoot}}{{\sffamily\fontsize{{8pt}}{{10pt}}\selectfont\color{{saffronMuted}}}}
\setkomafont{{pagenumber}}{{\sffamily\fontsize{{8.2pt}}{{10pt}}\selectfont\bfseries\color{{saffronPrimary}}}}
\automark[section]{{chapter}}
\lehead{{\leftmark}}
\lohead{{\leftmark}}
\rehead{{\rightmark}}
\rohead{{\rightmark}}
\ifoot[{logo_footer_cmd}]{{{logo_footer_cmd}}}
\ofoot[\pagemark]{{\pagemark}}
\pagestyle{{scrheadings}}
"""


def _on_config_inited_saffron_pdf(app: Any, config: Any) -> None:
    active = get_active_theme(config)
    existing_paths = list(getattr(config, "doxtr_theme_style_paths", []) or [])
    saffron_path = str(LATEX_STYLES_DIR)
    if saffron_path not in existing_paths:
        config.doxtr_theme_style_paths = [saffron_path, *existing_paths]

    existing_defaults = dict(getattr(config, "doxtr_theme_defaults", {}) or {})
    config.doxtr_theme_defaults = deep_update(
        existing_defaults, _build_saffron_pdf_defaults(active)
    )

    excl = list(getattr(config, "doxtr_image_exclude_patterns", None) or [])
    for pat in ("saffron_logo_*.png", "*_dark.png", "saffron_cover_*", "saffron_part_*", "saffron_hero_*", "openrecipe-logo-*"):
        if pat not in excl:
            excl.append(pat)
    config.doxtr_image_exclude_patterns = excl


def _on_config_inited_saffron_pdf_preamble(app: Any, config: Any) -> None:
    style_paths = list(getattr(config, "doxtr_theme_style_paths", []) or [])
    if str(LATEX_STYLES_DIR) not in style_paths:
        return
    latex_elements = dict(getattr(config, "latex_elements", None) or {})
    noto_dir = _find_static_noto_sans_dir()
    fontpkg = str(latex_elements.get("fontpkg", "") or "")
    if noto_dir is not None and r"\defaultfontfeatures[Noto Sans]" not in fontpkg and r"\usepackage{fontspec}" in fontpkg:
        noto_feat = (
            f"\\defaultfontfeatures[Noto Sans]{{Path={noto_dir.as_posix()}/, Extension=.ttf, "
            "UprightFont=NotoSans-Regular, BoldFont=NotoSans-Bold, "
            "ItalicFont=NotoSans-Italic, BoldItalicFont=NotoSans-BoldItalic}"
        )
        latex_elements["fontpkg"] = fontpkg.replace(
            r"\usepackage{fontspec}",
            f"\\usepackage{{fontspec}}\n{noto_feat}",
            1,
        )
    preamble = str(latex_elements.get("preamble", "") or "")
    if not preamble or "DOXTR PDF LAYOUT SAFFRON" in preamble:
        config.latex_elements = latex_elements
        return
    confdir_raw = getattr(app, "confdir", None)
    doctreedir_raw = getattr(app, "doctreedir", None)
    saffron_pre = _build_saffron_preamble_latex(
        config,
        confdir=Path(str(confdir_raw)) if confdir_raw else None,
        work_dir=Path(str(doctreedir_raw)) if doctreedir_raw else None,
    )
    latex_elements["preamble"] = f"{preamble}\n{saffron_pre}"
    config.latex_elements = latex_elements


def setup(app: Any) -> dict[str, Any]:
    """Sphinx extension entry point for ``doxtr_pdf_layout_saffron``."""
    add_config_value_if_missing(app, "doxtr_theme_saffron_hero_darken", DEFAULT_HERO_DARKEN, "env")
    add_config_value_if_missing(app, "doxtr_theme_saffron_cover_bg_enabled", True, "env")
    add_config_value_if_missing(app, "doxtr_theme_saffron_cover_bg_light", "", "env")
    add_config_value_if_missing(app, "doxtr_theme_saffron_cover_bg_dark", "", "env")
    app.setup_extension("doxtr_theme_core")
    register_layout("pdf", "saffron", "doxtr_pdf_layout_saffron", priority=100)
    app.setup_extension("doxtr_pdf_layout_core")
    app.connect("config-inited", _on_config_inited_saffron_pdf, priority=850)
    app.connect("config-inited", _on_config_inited_saffron_pdf_preamble, priority=950)

    return {
        "version": __version__,
        "parallel_read_safe": True,
        "parallel_write_safe": True,
    }
