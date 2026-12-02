"""
Visual theme definitions for the DataFrame explorer (`quviz.py`).

Any user can import `THEMES` or create their own dictionary
(complete or partial using `create_theme`) and pass it to the `theme` parameter of `quviz()`.
"""

from difflib import get_close_matches
import warnings

COMMON_TOKENS = {
    # Unified typography and general text
    "text_primary": "#000000",
    "text_muted": "#475569",
    "header_target_text": "#000000",
    "section_title_text": "#000000",
    "target_badge_text": "#000000",
    "group_text": "#000000",
    "group_count_text": "#475569",
    "pill_text": "#000000",
    "var_name_text": "#000000",
    # Unified long underlines and table/container borders
    "section_border": "#CBD5E1",
    "section_title_border": "#E2E8F0",
    "table_border": "#CBD5E1",
    "td_border": "#E2E8F0",
    # Target variables (y) in a green tone (header, rows, hover, and chart)
    "header_target_bg": "#DCFCE7",
    "header_target_border": "#16A34A",
    "target_row_bg": "#DCFCE7",
    "target_row_border": "#22C55E",
    "target_row_hover_bg": "#86EFAC",
    "target_accent": "#22C55E",
    # Unified alert cells (nulls / constants / empty values)
    "alert_bg": "#FEE2E2",
    "alert_text": "#991B1B",
    "alert_border": "#EF4444",
    "alert_hover_bg": "#FECACA",
    # Unified mini-histograms (Matplotlib)
    "chart_num": "#0284C7",
    "chart_bool": "#0D9488",
    "chart_target": "#16A34A",
    "chart_edge": "#FFFFFF",
    "chart_ink": "#000000",
    "chart_grid": "#CBD5E1",
}

THEME_SAND = {
    **COMMON_TOKENS,
    # Main header
    "header_bg": "#6B5012",
    "header_text": "#FDFDFD",
    "header_border": "#8F6D19",
    "header_shadow": "0 6px 16px -4px rgba(107, 80, 18, 0.25)",
    "badge_bg": "#1B7A68",
    "badge_text": "#FDFDFD",
    "target_label_text": "#FDFDFD",
    # Section containers
    "section_bg": "#FDFDFD",
    "section_shadow": (
        "0 8px 20px -4px rgba(107, 80, 18, 0.09), "
        "0 2px 6px -1px rgba(143, 109, 25, 0.06)"
    ),
    "section_accent": "#1B7A68",
    # Tables and cells
    "table_bg": "#FFFFFF",
    "table_shadow": "0 2px 5px rgba(107, 80, 18, 0.06)",
    "th_bg": "#8F6D19",
    "th_text": "#FDFDFD",
    "th_border_bottom": "#6B5012",
    "th_border_right": "#A88428",
    "row_odd_bg": "#FFFFFF",
    "row_even_bg": "#F8E9BA",
    "row_hover_bg": "#C6DFEA",
    # Data-type grouping banner
    "group_bg": "#F3E7C8",
    "group_border": "#D8C18A",
    "group_dot": "#1B7A68",
    "pill_bg": "#FFFFFF",
    "pill_border": "#8F6D19",
}

THEME_NATURE = {
    **COMMON_TOKENS,
    # Main header
    "header_bg": "#274C56",
    "header_text": "#FDFDFD",
    "header_border": "#3E8E7E",
    "header_shadow": "0 6px 16px -4px rgba(39, 76, 86, 0.25)",
    "badge_bg": "#D96C2C",
    "badge_text": "#FDFDFD",
    "target_label_text": "#FDFDFD",
    # Section containers
    "section_bg": "#FDFDFD",
    "section_shadow": (
        "0 8px 20px -4px rgba(39, 76, 86, 0.09), "
        "0 2px 6px -1px rgba(62, 142, 126, 0.06)"
    ),
    "section_accent": "#D96C2C",
    # Tables and cells
    "table_bg": "#FFFFFF",
    "table_shadow": "0 2px 5px rgba(39, 76, 86, 0.06)",
    "th_bg": "#3E8E7E",
    "th_text": "#FDFDFD",
    "th_border_bottom": "#274C56",
    "th_border_right": "#52A393",
    "row_odd_bg": "#FFFFFF",
    "row_even_bg": "#F6E2B3",
    "row_hover_bg": "#C5E0DA",
    # Data-type grouping banner
    "group_bg": "#DCEAE7",
    "group_border": "#A8C9C3",
    "group_dot": "#D96C2C",
    "pill_bg": "#FFFFFF",
    "pill_border": "#3E8E7E",
}

THEME_DEFAULT = {
    **COMMON_TOKENS,
    # Main header
    "header_bg": "#002B5B",
    "header_text": "#FDFDFD",
    "header_border": "#2D4059",
    "header_shadow": "0 6px 16px -4px rgba(0, 43, 91, 0.25)",
    "badge_bg": "#EA5455",
    "badge_text": "#FDFDFD",
    "target_label_text": "#FDFDFD",
    # Section containers
    "section_bg": "#FDFDFD",
    "section_shadow": (
        "0 8px 20px -4px rgba(0, 43, 91, 0.09), "
        "0 2px 6px -1px rgba(45, 64, 89, 0.06)"
    ),
    "section_accent": "#EA5455",
    # Tables and cells
    "table_bg": "#FFFFFF",
    "table_shadow": "0 2px 5px rgba(0, 43, 91, 0.06)",
    "th_bg": "#2D4059",
    "th_text": "#FDFDFD",
    "th_border_bottom": "#002B5B",
    "th_border_right": "#425875",
    "row_odd_bg": "#FFFFFF",
    "row_even_bg": "#EAE0CC",
    "row_hover_bg": "#D5E0EC",
    # Data-type grouping banner
    "group_bg": "#E3EAF2",
    "group_border": "#B8C7D9",
    "group_dot": "#EA5455",
    "pill_bg": "#FFFFFF",
    "pill_border": "#2D4059",
}

THEMES = {
    "sand": THEME_SAND,
    "nature": THEME_NATURE,
    "default": THEME_DEFAULT,
}


def _warn_unknown_keys(theme):
  """Warns about keys that do not exist in the base theme (typically typos)."""
  unknown = [k for k in theme if k not in THEME_DEFAULT]
  for key in unknown:
    hint = get_close_matches(key, THEME_DEFAULT, n=1)
    extra = f" Did you mean '{hint[0]}'?" if hint else ""
    warnings.warn(f"Unknown theme key '{key}'.{extra}", stacklevel=3)


def list_themes():
  """Returns the names of the available themes."""
  return list(THEMES)


def create_theme(base="default", **overrides):
  """Creates a custom theme from a base theme.

  Overrides only the keys specified in `overrides`.
  """
  _warn_unknown_keys(overrides)
  resolved = resolve_theme(base)
  resolved.update(overrides)
  return resolved


def resolve_theme(theme="default"):
  """Resolves a theme from its name (`str`) or a dictionary (`dict`).

  If the user passes a partial dictionary, it fills in the missing keys
  with the 'default' theme.
  """
  if isinstance(theme, str):
    key = theme.strip().lower()
    if key not in THEMES:
      disponibles = ", ".join(f"'{k}'" for k in THEMES)
      raise ValueError(
          f"Theme '{theme}' not found. Available options: {disponibles} "
          "or pass a custom theme dictionary."
      )
    return dict(THEMES[key])  # copia superficial: todos los valores son str

  if isinstance(theme, dict):
    _warn_unknown_keys(theme)
    return {**THEME_DEFAULT, **theme}

  raise TypeError(
      "The `theme` parameter must be a theme name (str) or a dictionary"
      " (dict)."
  )