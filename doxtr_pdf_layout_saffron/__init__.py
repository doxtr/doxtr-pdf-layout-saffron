"""Saffron editorial cookbook Sphinx LuaLaTeX PDF layout engine."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from doxtr_theme_core import (
    DEFAULT_CORE_THEME_SPEC,
    compute_dark_palette,
    deep_update,
    get_active_theme,
    register_layout,
    resolve_theme_palettes,
)

__version__ = "0.4.0"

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


def _build_saffron_pdf_defaults(spec: Any = None) -> dict[str, Any]:
    effective_spec = spec if spec is not None else DEFAULT_CORE_THEME_SPEC
    fonts = getattr(effective_spec, "fonts", None) or DEFAULT_CORE_THEME_SPEC.fonts
    main_font = getattr(fonts, "main_font", None) or "Crimson Text"
    sans = getattr(fonts, "sans_font", None) or "Lato"
    mono = getattr(fonts, "mono_font", None) or "IBM Plex Mono"
    heading_fonts = getattr(fonts, "heading_fonts", {}) or {}
    h_font = heading_fonts.get("chapter") or main_font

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
            "light": {"show_release": True, "wcag_level": 4.5},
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
            "size": r"\fontsize{30pt}{36pt}\selectfont",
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
            "page_number_font": mono,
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


def _build_saffron_preamble_latex(config: Any, *, confdir: Path | None = None) -> str:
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

    part_bg_file = _resolve_part_bg_file(config, is_dark=is_dark, confdir=confdir)
    part_bg_flag = r"\saffronPartBgEnabledtrue" if part_bg_file else r"\saffronPartBgEnabledfalse"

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

\newif\ifsaffronShowLogo
{show_logo_flag}
\newif\ifsaffronPartBgEnabled
{part_bg_flag}
\newcommand{{\saffronPartBgFile}}{{{part_bg_file}}}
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
{mt_babel_block}
\clubpenalty=10000
\widowpenalty=10000
\KOMAoptions{{headheight=20pt}}

%% Custom Saffron Category Part Divider Background (Light & Dark Mode)
\makeatletter
\ifsaffronPartBgEnabled
  \renewcommand*{{\partheadstartvskip}}{{%
    \thispagestyle{{empty}}%
    \null
  }}
  \renewcommand*{{\partlineswithprefixformat}}[3]{{%
    \begin{{tikzpicture}}[remember picture, overlay]
      \node[inner sep=0pt, anchor=center] at (current page.center) {{%
        \includegraphics[width=\paperwidth,height=\paperheight]{{\saffronPartBgFile}}%
      }};
      %% Editorial parchment/espresso reading plate centered on physical page
      \fill[saffronPage, opacity=0.88, rounded corners=6pt]
        ([xshift=-74mm,yshift=-36mm]current page.center) rectangle
        ([xshift=74mm,yshift=36mm]current page.center);
      \draw[saffronBorder, line width=0.85pt, rounded corners=6pt]
        ([xshift=-74mm,yshift=-36mm]current page.center) rectangle
        ([xshift=74mm,yshift=36mm]current page.center);
      \draw[saffronAccent, line width=0.45pt, rounded corners=4.5pt]
        ([xshift=-71mm,yshift=-33mm]current page.center) rectangle
        ([xshift=71mm,yshift=33mm]current page.center);
      \draw[saffronPrimary, line width=1.2pt]
        ([xshift=-18mm,yshift=23mm]current page.center) -- ([xshift=18mm,yshift=23mm]current page.center);
      \draw[saffronPrimary, line width=0.8pt]
        ([xshift=-18mm,yshift=-23mm]current page.center) -- ([xshift=18mm,yshift=-23mm]current page.center);
      \fill[saffronAccent] (current page.center) ++(0,-23mm) circle (1.8pt);
      %% Dead-center Part kicker + Category Title inside the reading plate
      \node[anchor=center, align=center, text width=128mm, inner sep=0pt] at (current page.center) {{%
        #2\par\vspace{{9pt}}#3%
      }};
    \end{{tikzpicture}}%
  }}
  \renewcommand*{{\partheadmidvskip}}{{}}
  \renewcommand*{{\partheadendvskip}}{{\vfill\null\clearpage}}
\fi
\makeatother

%% Editorial Cookbook Recipe Card Environment
\newenvironment{{saffronRecipeCard}}[2]{{%
  \par\vspace{{0.8em}}%
  \noindent\begin{{tcolorbox}}[enhanced, breakable, sharp corners=south,
    arc=4pt, colback=saffronPage, colframe=saffronBorder,
    coltext=saffronText, boxrule=0.6pt, toprule=2.8pt,
    borderline north={{2.8pt}}{{0pt}}{{saffronPrimary}},
    left=11pt, right=11pt, top=10pt, bottom=10pt]%
  \ifx&#2&\else{{\sffamily\footnotesize\bfseries\color{{saffronPrimary}}\MakeUppercase{{#2}}\par}}\vspace{{2pt}}\fi
  {{\LARGE\bfseries\color{{saffronText}}#1\par}}\vspace{{4pt}}%
}}{{%
  \end{{tcolorbox}}\par\vspace{{1.1em}}%
}}

\newcommand{{\saffronRecipeLocalizedName}}[1]{{{{\large\itshape\color{{saffronPrimary}}#1\par}}\vspace{{3pt}}}}
\newcommand{{\saffronRecipeSubtitle}}[1]{{{{\large\itshape\color{{saffronMuted}}#1\par}}\vspace{{4pt}}}}
\newcommand{{\saffronRecipeSummary}}[1]{{{{\color{{saffronText}}#1\par}}\vspace{{6pt}}}}

\newcommand{{\saffronMetaItem}}[2]{{%
  \mbox{{\sffamily\footnotesize\textbf{{\color{{saffronMuted}}\MakeUppercase{{#1}}:}}\hspace{{0.25em}}\texttt{{\color{{saffronText}}#2}}}}\hspace{{1.1em}}%
}}
\newcommand{{\saffronRecipeMeta}}[1]{{%
  \par\noindent\begin{{tcolorbox}}[enhanced, arc=3pt, colback=saffronSurface, colframe=saffronBorder,
    boxrule=0.4pt, left=8pt, right=8pt, top=5pt, bottom=5pt, before skip=4pt, after skip=6pt]
    #1
  \end{{tcolorbox}}%
}}

\newcommand{{\saffronBadge}}[1]{{%
  \tikz[baseline=(b.base)]\node[rounded corners=2.5pt, draw=saffronSecondary, line width=0.4pt,
    fill=saffronSurfaceAlt, text=saffronSecondary, inner xsep=4pt, inner ysep=1.5pt,
    font=\sffamily\scriptsize\bfseries](b){{#1}};\hspace{{0.3em}}%
}}
\newcommand{{\saffronRecipeBadges}}[1]{{\par\noindent #1\par\vspace{{6pt}}}}

\newenvironment{{saffronIngredientsBox}}[1]{{%
  \par\vspace{{0.4em}}%
  \begin{{tcolorbox}}[enhanced, breakable, arc=3pt, colback=saffronSurface,
    colframe=saffronBorder, coltext=saffronText, boxrule=0.5pt,
    leftrule=2.5pt, borderline west={{2.5pt}}{{0pt}}{{saffronSecondary}},
    left=9pt, right=9pt, top=7pt, bottom=7pt,
    title={{#1}}, colbacktitle=saffronSurfaceAlt, coltitle=saffronText,
    fonttitle=\sffamily\bfseries\small]%
}}{{%
  \end{{tcolorbox}}\par\vspace{{0.6em}}%
}}

\newcommand{{\saffronIngredientGroup}}[1]{{%
  \par\vspace{{0.45em}}{{\sffamily\footnotesize\bfseries\color{{saffronSecondary}}\MakeUppercase{{#1}}\par}}\vspace{{0.2em}}%
}}
\newcommand{{\saffronIngredientRow}}[3]{{%
  \noindent\begin{{minipage}}[t]{{0.22\linewidth}}\raggedleft\strut{{\sffamily\small\bfseries\color{{saffronPrimary}}#1}}\end{{minipage}}\hspace{{0.8em}}%
  \begin{{minipage}}[t]{{0.73\linewidth}}\raggedright\strut\color{{saffronText}}\textbf{{#2}}\ifx&#3&\else\ \textit{{\color{{saffronMuted}}\textemdash{{}} #3}}\fi\end{{minipage}}\par\vspace{{0.28em}}%
}}

\newenvironment{{saffronSteps}}[1]{{%
  \par\vspace{{0.5em}}%
  {{\sffamily\small\bfseries\color{{saffronPrimary}}\MakeUppercase{{#1}}\par}}%
  {{\color{{saffronBorder}}\rule{{\linewidth}}{{0.6pt}}\par}}\vspace{{0.5em}}%
}}{{%
  \par\vspace{{0.4em}}%
}}

\newcommand{{\saffronStep}}[2]{{%
  \noindent\begin{{minipage}}[t]{{0.06\linewidth}}%
    \vspace{{0pt}}\tikz[baseline=(n.base)]\node[circle, fill=saffronPrimary, text=saffronOnPrimary,
      inner sep=0pt, minimum size=15pt, font=\sffamily\scriptsize\bfseries](n){{#1}};%
  \end{{minipage}}\hfill%
  \begin{{minipage}}[t]{{0.92\linewidth}}%
    \vspace{{0pt}}\color{{saffronText}}#2\par%
  \end{{minipage}}\par\vspace{{0.55em}}%
}}

\newcommand{{\saffronEquipmentList}}[2]{{%
  \par\vspace{{0.35em}}\noindent{{\sffamily\footnotesize\bfseries\color{{saffronMuted}}\MakeUppercase{{#1}}:\ }}\small\color{{saffronText}}#2\par\vspace{{0.35em}}%
}}

\newcommand{{\saffronNutritionStrip}}[2]{{%
  \par\vspace{{0.4em}}%
  \begin{{tcolorbox}}[enhanced, arc=3pt, colback=saffronSurface, colframe=saffronBorder,
    boxrule=0.4pt, left=8pt, right=8pt, top=5pt, bottom=5pt]
    {{\sffamily\scriptsize\bfseries\color{{saffronMuted}}\MakeUppercase{{#1}}\par}}\vspace{{2pt}}
    {{\sffamily\footnotesize\color{{saffronText}}#2}}
  \end{{tcolorbox}}\par
}}

\newcommand{{\saffronNutritionMixed}}[4]{{%
  \par\vspace{{0.45em}}%
  \begin{{tcolorbox}}[enhanced, arc=3pt, colback=saffronSurface, colframe=saffronBorder,
    boxrule=0.5pt, leftrule=2.5pt, borderline west={{2.5pt}}{{0pt}}{{saffronPrimary}},
    left=9pt, right=9pt, top=6pt, bottom=6pt]
    {{\sffamily\scriptsize\bfseries\color{{saffronMuted}}\MakeUppercase{{#1}}\ifx&#2&\else\ \textemdash{{}}\ \textmd{{\textit{{#2}}}}\fi\par}}\vspace{{3pt}}
    {{\sffamily\footnotesize\textbf{{\color{{saffronPrimary}}\saffronPerHundredLabel}}\ \color{{saffronText}}#4\par}}%
    \ifx&#3&\else\vspace{{2pt}}{{\sffamily\scriptsize\color{{saffronMuted}}#3\par}}\fi
  \end{{tcolorbox}}\par
}}

\newcommand{{\saffronSchemaRef}}[1]{{%
  \par\vspace{{0.5em}}\noindent{{\sffamily\scriptsize\itshape\color{{saffronMuted}}\saffronSchemaLabel\ \href{{#1}}{{\textcolor{{saffronPrimary}}{{schema.org/Recipe}}}}}}\par
}}

\newenvironment{{saffronNote}}[1]{{%
  \par\vspace{{0.45em}}%
  \begin{{tcolorbox}}[enhanced, breakable, arc=3pt, colback=saffronSurface,
    colframe=saffronBorder, coltext=saffronText, boxrule=0.4pt,
    leftrule=2.5pt, borderline west={{2.5pt}}{{0pt}}{{saffronAccent}},
    left=9pt, right=9pt, top=6pt, bottom=6pt]%
  {{\sffamily\footnotesize\bfseries\color{{saffronAccent}}\MakeUppercase{{#1}}\par}}\vspace{{2pt}}%
}}{{%
  \end{{tcolorbox}}\par\vspace{{0.4em}}%
}}

\newcommand{{\saffronTimer}}[1]{{%
  \tikz[baseline=(t.base)]\node[rounded corners=2.5pt, draw=saffronSecondary, line width=0.4pt,
    fill=saffronSurfaceAlt, text=saffronSecondary, inner xsep=3.5pt, inner ysep=1.2pt,
    font=\sffamily\scriptsize\bfseries](t){{#1}};%
}}

%% Running Cookbook Headers & Footers
\clearpairofpagestyles
\KOMAoptions{{headsepline=0.4pt, footsepline=0pt}}
\setkomafont{{pageheadfoot}}{{\sffamily\fontsize{{8.5pt}}{{10pt}}\selectfont\color{{saffronMuted}}}}
\setkomafont{{pagenumber}}{{\sffamily\fontsize{{8.5pt}}{{10pt}}\selectfont\bfseries\color{{saffronPrimary}}}}
\automark[section]{{chapter}}
\lehead{{{short_title_tex}}}
\rohead{{\leftmark}}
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
        _build_saffron_pdf_defaults(active), existing_defaults
    )

    excl = list(getattr(config, "doxtr_image_exclude_patterns", None) or [])
    for pat in ("saffron_logo_*.png", "*_dark.png", "saffron_part_bg_*", "openrecipe-logo-*"):
        if pat not in excl:
            excl.append(pat)
    config.doxtr_image_exclude_patterns = excl


def _on_config_inited_saffron_pdf_preamble(app: Any, config: Any) -> None:
    style_paths = list(getattr(config, "doxtr_theme_style_paths", []) or [])
    if str(LATEX_STYLES_DIR) not in style_paths:
        return
    latex_elements = dict(getattr(config, "latex_elements", None) or {})
    preamble = str(latex_elements.get("preamble", "") or "")
    if not preamble or "DOXTR PDF LAYOUT SAFFRON" in preamble:
        return
    confdir_raw = getattr(app, "confdir", None)
    saffron_pre = _build_saffron_preamble_latex(config, confdir=Path(str(confdir_raw)) if confdir_raw else None)
    latex_elements["preamble"] = f"{preamble}\n{saffron_pre}"
    config.latex_elements = latex_elements


def setup(app: Any) -> dict[str, Any]:
    """Sphinx extension entry point for ``doxtr_pdf_layout_saffron``."""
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
