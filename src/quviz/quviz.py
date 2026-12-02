"""Visual DataFrame explorer: `quviz(df)`.

Generates an exploratory HTML summary (tables grouped by data type + inline SVG
mini-histograms) with customizable themes. Theme colors are injected as CSS
variables in the container itself, allowing multiple `quviz()` calls with different
themes to coexist in the same notebook without overwriting styles.
"""

from concurrent.futures import ThreadPoolExecutor
import html
import math
import warnings

import numpy as np
import pandas as pd

try:
  from scipy import stats as _scipy_stats
except ImportError:
  _scipy_stats = None

from .themes import resolve_theme

__all__ = ["quviz"]

# --------------------------------------------------------------------------- #
# Constants
# --------------------------------------------------------------------------- #
_BINS = 15  # mini-histogram bins
_TEXT_MAX_CHARS = 28  # truncates the mode in text columns

# Mini-histogram geometry (SVG viewBox units).
_SPARK_W, _SPARK_H = 350, 90
_SPARK_PX = 40  # displayed height on screen (px)
_TICK_FS = 11  # font size of the axis marks (viewBox units)
_CHAR_W = 0.58 * _TICK_FS  # average character width (used to size margins)

_HEADERS = {
    "bool": ["Variables", "True Count", "True Rate", "Distribution"],
    "num": [
        "Variables",
        "Nulls",
        "Unique",
        "Mean",
        "Standard Deviation",
        "Minimum",
        "25th Percentile",
        "50th Percentile",
        "75th Percentile",
        "Maximum",
        "Normality (p-value)",
        "Distribution",
    ],
    "text": [
        "Variables",
        "Nulls",
        "Unique",
        "Empty ('')",
        "Minimum Length",
        "Maximum Length",
        "Mode",
        "Highest Frequency",
    ],
}

_CSS = """
<style>
.skim-container {
  --mono: "JetBrains Mono", "Fira Code", Consolas, monospace;
  font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  font-size: 13px;
  color: var(--text-primary);
  display: inline-flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 18px;
  padding: 6px;
  -webkit-font-smoothing: antialiased;
}
.skim-main-header {
  background: var(--header-bg);
  color: var(--header-text);
  border: 1px solid var(--header-border);
  border-radius: 12px;
  padding: 14px 20px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  width: 100%;
  box-sizing: border-box;
  box-shadow: var(--header-shadow);
}
.skim-main-header-left,
.skim-main-header-right {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.skim-dataset-badge {
  background-color: var(--badge-bg);
  color: var(--badge-text);
  font-size: 10.5px;
  font-weight: 800;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  padding: 3px 8px;
  border-radius: 6px;
}
.skim-dataset-title {
  font-size: 17px;
  font-weight: 700;
  letter-spacing: -0.01em;
  color: var(--header-text);
  margin: 0;
}
.skim-target-label {
  font-size: 11.5px;
  color: var(--target-label-text);
  font-weight: 600;
}
.skim-header-pill {
  background-color: var(--header-target-bg);
  color: var(--header-target-text);
  border: 1px solid var(--header-target-border);
  font-family: var(--mono);
  font-size: 11.5px;
  font-weight: 800;
  padding: 2px 8px;
  border-radius: 6px;
}
.skim-section-box {
  background: var(--section-bg);
  border: 1px solid var(--section-border);
  border-radius: 12px;
  padding: 16px 20px;
  display: inline-flex;
  flex-direction: column;
  align-items: flex-start;
  width: fit-content;
  max-width: 100%;
  box-shadow: var(--section-shadow);
}
.skim-section-title {
  width: 100%;
  box-sizing: border-box;
  font-size: 11.5px;
  font-weight: 800;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--section-title-text);
  margin-bottom: 12px;
  padding-bottom: 8px;
  border-bottom: 1px solid var(--section-title-border);
  display: flex;
  align-items: center;
  gap: 8px;
}
.skim-section-title::before {
  content: "";
  display: inline-block;
  width: 4px;
  height: 13px;
  background-color: var(--section-accent);
  border-radius: 2px;
}
.skim-top-tables { display: flex; gap: 24px; align-items: flex-start; }
.skim-group-block { margin-bottom: 18px; }
.skim-group-block:last-child { margin-bottom: 0; }
.skim-visual-table {
  display: inline-block;
  width: fit-content;
  border-radius: 8px;
  overflow: hidden;
  border: 1px solid var(--table-border);
  box-shadow: var(--table-shadow);
}
.skim-visual-table table {
  border-collapse: collapse !important;
  border-spacing: 0 !important;
  margin: 0 !important;
  width: auto !important;
  background-color: var(--table-bg);
  color: var(--text-primary);
}
.skim-visual-table th {
  background-color: var(--th-bg);
  color: var(--th-text);
  font-weight: 600;
  font-size: 12px;
  letter-spacing: 0.02em;
  text-align: center;
  padding: 8px 12px;
  border-top: none !important;
  border-left: none !important;
  border-bottom: 1px solid var(--th-border-bottom);
  border-right: 1px solid var(--th-border-right);
  white-space: nowrap;
}
.skim-visual-table td {
  padding: 6px 12px;
  border-top: none !important;
  border-left: none !important;
  border-bottom: 1px solid var(--td-border);
  border-right: 1px solid var(--td-border);
  vertical-align: middle;
  white-space: nowrap;
  transition: background-color 0.15s ease;
}
.skim-visual-table th:last-child,
.skim-visual-table td:last-child { border-right: none !important; }
.skim-visual-table tbody tr:last-child td { border-bottom: none !important; }
.skim-top-tables td:first-child { text-align: left; font-weight: 600; }
.skim-top-tables td:last-child {
  text-align: right;
  font-variant-numeric: tabular-nums;
  font-family: var(--mono);
  font-size: 12px;
  font-weight: 600;
}
.skim-visual-table tr.skim-row-odd { background-color: var(--row-odd-bg); }
.skim-visual-table tr.skim-row-even { background-color: var(--row-even-bg); }
.skim-visual-table tr.skim-row-target { background-color: var(--target-row-bg) !important; }
.skim-visual-table tr.skim-row-target td:first-child {
  box-shadow: inset 4px 0 0 var(--target-accent);
}
.skim-visual-table tr.skim-row-target td { border-bottom: 1px solid var(--target-row-border); }
.skim-visual-table tbody tr:hover td { background-color: var(--row-hover-bg); }
.skim-visual-table tbody tr.skim-row-target:hover td {
  background-color: var(--target-row-hover-bg) !important;
}
.skim-target-wrap {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.skim-target-badge {
  background-color: var(--target-accent);
  color: var(--target-badge-text);
  font-family: var(--mono);
  font-size: 10.5px;
  font-weight: 800;
  padding: 1px 6px;
  border-radius: 5px;
  letter-spacing: 0.03em;
}
.skim-visual-table tr.skim-group-header td {
  background: var(--group-bg);
  color: var(--group-text);
  font-size: 12.5px;
  font-weight: 600;
  padding: 8px 12px;
  border-bottom: 1px solid var(--group-border);
  text-align: left;
}
.skim-group-content { display: flex; align-items: center; gap: 8px; }
.skim-group-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background-color: var(--group-dot);
}
.skim-group-count {
  color: var(--group-count-text);
  font-size: 11.5px;
  font-weight: 500;
  margin-left: 4px;
}
.skim-pill {
  background-color: var(--pill-bg);
  color: var(--pill-text);
  border: 1px solid var(--pill-border);
  padding: 1px 8px;
  border-radius: 9999px;
  font-family: var(--mono);
  font-size: 11.5px;
  font-weight: 700;
}
.skim-var { font-weight: 700; color: var(--var-name-text); }
.skim-num {
  font-variant-numeric: tabular-nums;
  font-family: var(--mono);
  font-size: 12px;
  font-weight: 500;
  color: var(--text-primary);
}
.skim-text { color: var(--text-primary); max-width: 220px; }
.skim-chart { padding: 4px 10px !important; }
.skim-left { text-align: left; }
.skim-right { text-align: right; }
.skim-center { text-align: center; }
.skim-visual-table td.skim-alert {
  background-color: var(--alert-bg) !important;
  color: var(--alert-text) !important;
  font-weight: 800;
  box-shadow: inset 0 0 0 1px var(--alert-border);
}
.skim-visual-table tbody tr:hover td.skim-alert {
  background-color: var(--alert-hover-bg) !important;
}
.skim-spark { display: block; margin: auto; overflow: visible; }
.skim-bar {
  fill: var(--chart-num);
  fill-opacity: 0.95;
  stroke: var(--chart-edge);
  stroke-width: 1.5;
}
.skim-bar-bool { fill: var(--chart-bool); }
.skim-bar-target { fill: var(--chart-target); }
.skim-axis { fill: none; stroke: var(--chart-ink); stroke-width: 1.5; }
.skim-grid {
  fill: none;
  stroke: var(--chart-grid);
  stroke-width: 0.9;
  stroke-dasharray: 4 3;
}
.skim-tick {
  fill: var(--chart-ink);
  font-size: __TICK_FS__px;
  font-variant-numeric: tabular-nums;
}
</style>
""".replace("__TICK_FS__", str(_TICK_FS))


# --------------------------------------------------------------------------- #
# Formatting
# --------------------------------------------------------------------------- #
def _fmt_num(v):
  """Formats a number without scientific notation except for tiny magnitudes."""
  v = float(v)
  if math.isnan(v):
    return "-"
  if math.isinf(v):
    return "∞" if v > 0 else "-∞"
  a = abs(v)
  if a == 0:
    return "0"
  if v.is_integer() or a >= 1e4:
    return f"{v:,.0f}"
  if a >= 100:
    return f"{v:,.1f}"
  if a >= 1:
    return f"{v:,.2f}"
  return f"{v:.3g}"


def _fmt_tick(v):
  """Compact version of `_fmt_num` for axis marks."""
  v = float(v)
  a = abs(v)
  if a >= 1e6:
    return f"{v / 1e6:.3g}M"
  if a >= 1e4:
    return f"{v / 1e3:.3g}k"
  return _fmt_num(v)


# --------------------------------------------------------------------------- #
# SVG mini-histogram
# --------------------------------------------------------------------------- #
def _spark_svg(values, kind, is_target=False):
  """Inline SVG mini-histogram (vector, ~2 KB, no matplotlib).

  Args:
    values: 1-D ndarray without nulls or infinities (0/1 integers if `kind == 'bool'`).
    kind: 'bool' or 'num'.
    is_target: uses the target-variable color.

  Colors are resolved through CSS (`.skim-bar*`, `.skim-axis`, ...), so they
  automatically inherit the theme's `chart_*` tokens.
  """
  if values.size == 0:
    return ""

  if kind == "bool":
    counts = np.bincount(values, minlength=2)[:2]
    edges = np.array([0.0, 0.5, 1.0])
    x_ticks = [(0.25, "0"), (0.75, "1")]
    tips = [f"False: {counts[0]:,}", f"True: {counts[1]:,}"]
    bar_cls = "skim-bar skim-bar-" + ("target" if is_target else "bool")
  else:
    lo, hi = float(values.min()), float(values.max())
    if lo == hi:  # one column value
      counts = np.array([values.size])
      edges = np.array([lo - 0.5, lo + 0.5])
      x_ticks = [(lo, _fmt_tick(lo))]
    else:
      counts, edges = np.histogram(values, bins=_BINS)
      x_ticks = [(t, _fmt_tick(t)) for t in (lo, (lo + hi) / 2, hi)]
    tips = [
        f"{_fmt_num(edges[i])} – {_fmt_num(edges[i + 1])}: {c:,}"
        for i, c in enumerate(counts)
    ]
    bar_cls = "skim-bar" + (" skim-bar-target" if is_target else "")

  ymax = int(counts.max())
  y_ticks = [0, ymax // 2, ymax] if ymax > 1 else [0, ymax]
  y_labels = [_fmt_tick(t) for t in y_ticks]

  # Margins based on label width (prevents clipping of large values).
  left = max(
      18 + _CHAR_W * max(len(s) for s in y_labels),
      _CHAR_W * len(x_ticks[0][1]) / 2 + 2,
  )
  right = max(6, _CHAR_W * len(x_ticks[-1][1]) / 2 + 2)
  x0, x1 = left, _SPARK_W - right
  y0, y1 = 8, _SPARK_H - 19

  span = float(edges[-1] - edges[0])
  pad = 0.05 * span  # 5% padding on each side of the histogram

  def px(v):
    return x0 + (v - edges[0] + pad) / (span + 2 * pad) * (x1 - x0)

  def py(c):
    return y1 - c / (ymax * 1.05) * (y1 - y0)

  bars = []
  for i, c in enumerate(counts):
    if c == 0:
      continue
    xa, xb = px(edges[i]), px(edges[i + 1])
    top = min(py(c), y1 - 2.5)  # minimum visible height
    bars.append(
        f'<rect class="{bar_cls}" x="{xa:.1f}" y="{top:.1f}" '
        f'width="{xb - xa:.1f}" height="{y1 - top:.1f}">'
        f"<title>{tips[i]}</title></rect>"
    )

  grid = "".join(f"M{x0:.1f} {py(t):.1f}H{x1:.1f}" for t in y_ticks if t > 0)
  axis = f"M{x0:.1f} {y0}V{y1}H{x1:.1f}"
  axis += "".join(f"M{px(t):.1f} {y1}v4.9" for t, _ in x_ticks)
  axis += "".join(f"M{x0:.1f} {py(t):.1f}h-4.9" for t in y_ticks)

  texts = [
      f'<text class="skim-tick" x="{px(t):.1f}" y="{y1 + 16.5:.1f}" '
      f'text-anchor="middle">{lbl}</text>'
      for t, lbl in x_ticks
  ]
  texts += [
      f'<text class="skim-tick" x="{x0 - 7.6:.1f}" y="{py(t):.1f}" dy=".35em" '
      f'text-anchor="end">{lbl}</text>'
      for t, lbl in zip(y_ticks, y_labels)
  ]

  width = round(_SPARK_PX * _SPARK_W / _SPARK_H, 1)
  return (
      f'<svg class="skim-spark" xmlns="http://www.w3.org/2000/svg" '
      f'viewBox="0 0 {_SPARK_W} {_SPARK_H}" width="{width}" '
      f'height="{_SPARK_PX}" role="img" aria-label="Histograma">'
      f'<path class="skim-grid" d="{grid}"/>'
      f'{"".join(bars)}<path class="skim-axis" d="{axis}"/>{"".join(texts)}'
      "</svg>"
  )


# --------------------------------------------------------------------------- #
# Cells and statistics by variable type
# --------------------------------------------------------------------------- #
def _td(content, *, align="right", cls="", alert=False, title=None, raw=False):
  """<td> cell. Escapes `content` unless `raw=True` (HTML is already safe)."""
  classes = [f"skim-{align}"]
  if cls:
    classes.append(cls)
  if alert:
    classes.append("skim-alert")
  body = content if raw else html.escape(str(content))
  tip = f' title="{html.escape(str(title))}"' if title else ""
  return f'<td class="{" ".join(classes)}"{tip}>{body}</td>'


def _num(content, **kw):
  return _td(content, cls="skim-num", **kw)


def _kind(s):
  if pd.api.types.is_bool_dtype(s):
    return "bool"
  if pd.api.types.is_numeric_dtype(s):
    return "num"
  return "text"


def _var_cell(col, is_target):
  name = html.escape(str(col))
  if is_target:
    name = (
        f'<div class="skim-target-wrap"><span>{name}</span>'
        '<span class="skim-target-badge">y</span></div>'
    )
  return _td(name, align="left", cls="skim-var", raw=True)


def _cells_bool(s, is_target):
  vals = s.dropna().to_numpy(dtype=np.int8)
  if vals.size == 0:
    return [_num("0", alert=True), _num("-"), _td("", align="center", raw=True)]
  true_count = int(vals.sum())
  constant = true_count in (0, vals.size)
  return [
      _num(f"{true_count:,}", alert=constant),
      _num(f"{vals.mean() * 100:.2f}%"),
      _td(
          _spark_svg(vals, "bool", is_target),
          align="center",
          cls="skim-chart",
          raw=True,
      ),
  ]


def _normality_pvalue(finite):
  """Normality p-value and alert flag if p > 0.05."""
  n = finite.size
  if _scipy_stats is None or n < 3 or float(finite.min()) == float(finite.max()):
    return "-", None, False
  with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    if n <= 5000:
      _, p = _scipy_stats.shapiro(finite)
      test_name = "Shapiro-Wilk"
    else:
      _, p = _scipy_stats.normaltest(finite)
      test_name = "D'Agostino K²"
  p = float(p)
  if math.isnan(p):
    return "-", None, False
  disp = "< 0.001" if p < 0.001 else f"{p:.3f}"
  return disp, f"{test_name}: p = {p:.4g}", p < 0.05


def _cells_num(s, is_target, total_rows):
  arr = s.to_numpy(dtype="float64", na_value=np.nan)
  na_count = int(np.isnan(arr).sum())
  finite = arr[np.isfinite(arr)]
  n_inf = arr.size - na_count - finite.size
  n_unique = s.nunique(dropna=True)

  na_pct = na_count / total_rows * 100 if total_rows else 0
  na_txt = f"{na_count} ({na_pct:.0f}%)"
  if n_inf:
    na_txt += f" · {n_inf} ∞"

  if finite.size:
    mean = finite.mean()
    sd = finite.std(ddof=1) if finite.size > 1 else math.nan
    q = np.percentile(finite, [0, 25, 50, 75, 100])
    p_txt, p_tip, p_alert = _normality_pvalue(finite)
    chart = _spark_svg(finite, "num", is_target)
  else:
    mean = sd = math.nan
    q = [math.nan] * 5
    p_txt, p_tip, p_alert = "-", None, False
    chart = ""

  return [
      _num(na_txt, alert=bool(na_count or n_inf)),
      _num(f"{n_unique:,}", alert=n_unique <= 1),
      _num(_fmt_num(mean)),
      _num(_fmt_num(sd)),
      *(_num(_fmt_num(v)) for v in q),
      _num(p_txt, title=p_tip, alert=p_alert),
      _td(chart, align="center", cls="skim-chart", raw=True),
  ]


def _cells_text(s, total_rows):
  na_count = int(s.isna().sum())
  na_pct = na_count / total_rows * 100 if total_rows else 0

  # Everything is calculated from unique values (value_counts), not from N rows.
  try:
    vc = s.value_counts(dropna=True)
  except TypeError:  # value_counts fails on unhashable types (e.g. lists, dicts)
    vc = s.astype(str).value_counts(dropna=True)
  vc = vc[vc > 0]  # discard categories without observations

  if vc.empty:
    empty_count, min_len, max_len = 0, "-", "-"
    top_disp, top_full, top_freq = "-", None, "-"
  else:
    labels = vc.index.astype(str)
    counts = vc.to_numpy()
    lengths = labels.str.len()
    empty_count = int(counts[np.asarray(labels.str.strip() == "")].sum())
    min_len, max_len = int(lengths.min()), int(lengths.max())
    top_full = labels[0]
    top_disp = (
        top_full[:_TEXT_MAX_CHARS] + "…"
        if len(top_full) > _TEXT_MAX_CHARS
        else top_full
    )
    top_freq = f"{counts[0]:,} ({counts[0] / total_rows * 100:.1f}%)"

  return [
      _num(f"{na_count} ({na_pct:.0f}%)", alert=na_count > 0),
      _num(f"{len(vc):,}", alert=len(vc) <= 1),
      _num(f"{empty_count:,}", alert=empty_count > 0),
      _num(min_len),
      _num(max_len),
      _td(
          top_disp,
          align="left",
          cls="skim-text",
          title=top_full if top_full != top_disp else None,
      ),
      _num(top_freq),
  ]


def _simple_table(headers, rows):
  """Small table (general summary) using the same style as the main tables."""
  head = "".join(f"<th>{html.escape(h)}</th>" for h in headers)
  body = "".join(
      f'<tr class="skim-row-{"odd" if i % 2 == 0 else "even"}">{"".join(r)}</tr>'
      for i, r in enumerate(rows)
  )
  return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


# --------------------------------------------------------------------------- #
# Report construction
# --------------------------------------------------------------------------- #
def _css_vars(theme_cfg):
  """Theme tokens -> inline CSS variables (`header_bg` -> `--header-bg`)."""
  decl = ";".join(f"--{k.replace('_', '-')}:{v}" for k, v in theme_cfg.items())
  return html.escape(decl, quote=True)


def _dataset_name(df, name):
  if name:
    return str(name)
  # `df.name` would return a column named "name": only the attribute is queried.
  for cand in (df.attrs.get("name"), vars(df).get("name")):
    if isinstance(cand, str) and cand:
      return cand
  return "No name specified"


def _normalize_targets(df, target_vars):
  if target_vars is None:
    return set()
  targets = {target_vars} if isinstance(target_vars, str) else set(target_vars)
  missing = sorted(str(t) for t in targets if t not in df.columns)
  if missing:
    warnings.warn(
        f"target_vars is not in the DataFrame: {', '.join(missing)}",
        stacklevel=3,
    )
  return targets


def _group_table(df, dtype_name, positions, targets, total_rows):
  """Table for a group of columns with the same dtype."""
  cols = [(p, df.columns[p]) for p in positions]
  cols.sort(key=lambda pc: pc[1] not in targets)  # targets first (stable)

  kind = _kind(df.iloc[:, cols[0][0]])
  headers = _HEADERS[kind]
  n = len(cols)
  banner = (
      f'<tr class="skim-group-header"><td colspan="{len(headers)}">'
      '<div class="skim-group-content"><span class="skim-group-dot"></span>'
      f'<span>Data type:</span> <span class="skim-pill">'
      f"{html.escape(dtype_name)}</span>"
      f'<span class="skim-group-count">{n} '
      f'{"variable" if n == 1 else "variables"}</span></div></td></tr>'
  )
  thead = (
      f"<thead>{banner}<tr>"
      + "".join(f"<th>{h}</th>" for h in headers)
      + "</tr></thead>"
  )

  rows = []
  for idx, (pos, col) in enumerate(cols):
    s = df.iloc[:, pos]  # positional: supports duplicate column names
    is_target = col in targets
    if kind == "bool":
      cells = _cells_bool(s, is_target)
    elif kind == "num":
      cells = _cells_num(s, is_target, total_rows)
    else:
      cells = _cells_text(s, total_rows)
    row_cls = "skim-row-target" if is_target else (
        "skim-row-odd" if idx % 2 == 0 else "skim-row-even"
    )
    rows.append(
        f'<tr class="{row_cls}">{_var_cell(col, is_target)}{"".join(cells)}</tr>'
    )

  return (
      '<div class="skim-visual-table skim-group-block">'
      f'<table>{thead}<tbody>{"".join(rows)}</tbody></table></div>'
  )


def _build_html(df, name, target_vars, theme):
  """Devuelve `(fragmento_html, documento_html_completo)`."""
  theme_cfg = resolve_theme(theme)
  total_rows, total_cols = df.shape
  targets = _normalize_targets(df, target_vars)
  title = html.escape(_dataset_name(df, name))

  dtype_names = df.dtypes.astype(str)
  dim_html = _simple_table(
      ["Metric", "Total"],
      [
          [_td("Number of rows", align="left"), _td(f"{total_rows:,}")],
          [_td("Number of columns", align="left"), _td(f"{total_cols:,}")],
      ],
  )
  types_html = _simple_table(
      ["Variable type", "Count"],
      [
          [
              _td(f'<span class="skim-pill">{html.escape(t)}</span>',
                  align="left", raw=True),
              _td(c),
          ]
          for t, c in dtype_names.value_counts().items()
      ],
  )

  groups = {}
  for pos, dt in enumerate(dtype_names):
    groups.setdefault(dt, []).append(pos)
  tables = "".join(
      _group_table(df, dt, groups[dt], targets, total_rows)
      for dt in sorted(groups)
  )

  header_right = ""
  if targets:
    pills = "".join(
        f'<span class="skim-header-pill">{html.escape(str(c))}</span>'
        for c in df.columns
        if c in targets
    )
    header_right = (
        '<div class="skim-main-header-right">'
        f'<span class="skim-target-label">Target variables (y):</span>{pills}'
        "</div>"
    )

  fragment = f"""{_CSS}
<div class="skim-container" style="{_css_vars(theme_cfg)}">
  <div class="skim-main-header">
    <div class="skim-main-header-left">
      <span class="skim-dataset-badge">Dataset</span>
      <h2 class="skim-dataset-title">{title}</h2>
    </div>
    {header_right}
  </div>
  <div class="skim-section-box">
    <div class="skim-section-title">General Summary</div>
    <div class="skim-top-tables">
      <div class="skim-visual-table">{dim_html}</div>
      <div class="skim-visual-table">{types_html}</div>
    </div>
  </div>
  <div class="skim-section-box">
    <div class="skim-section-title">Analysis by Variable Type</div>
    {tables}
  </div>
</div>"""

  document = f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <title>Exploratory Summary - {title}</title>
</head>
<body style="margin: 0; padding: 16px; background: transparent;">
{fragment}
</body>
</html>"""
  return fragment, document


# --------------------------------------------------------------------------- #
# Export
# --------------------------------------------------------------------------- #
def _export_html_to_png(full_html, output_png, scale=2):
  """Renders the HTML in a separate thread (avoids Jupyter's asyncio loop)."""

  def _worker():
    try:
      from playwright.sync_api import sync_playwright
    except ImportError as e:
      raise ImportError(
          "To export to PNG, you need to install playwright:\n"
          "  pip install playwright && playwright install chromium"
      ) from e

    with sync_playwright() as p:
      browser = p.chromium.launch()
      try:
        page = browser.new_page(device_scale_factor=scale)
        page.set_content(full_html, wait_until="load")
        page.locator(".skim-container").screenshot(
            path=output_png, omit_background=True
        )
      finally:
        browser.close()

  with ThreadPoolExecutor(max_workers=1) as executor:
    executor.submit(_worker).result()

  print(f"High-quality PNG saved to: {output_png} (scale {scale}x)")


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #
def quviz(
    df,
    name=None,
    target_vars=None,
    theme="default",
    show=True,
    save_html=None,
    save_png=None,
    png_scale=2,
):
  """Generates an exploratory summary with customizable themes.

  Highlights the target variables (y) specified in `target_vars`.

  Args:
    df: pd.DataFrame to analyze.
    name: str, optional. Dataset title shown in the header.
    target_vars: list[str] or str, optional. Target variables (y) to distinguish
      visually (e.g. ['EVENTO', 'TIEMPO']).
    theme: str or dict, default "default". Theme name ('default', 'sand',
      'nature') or custom theme dictionary (see `themes.create_theme`).
    show: bool, default True. Displays the result in the notebook.
    save_html: str, optional. Path where the HTML file will be saved.
    save_png: str, optional. Path where the PNG image will be saved (requires
      playwright).
    png_scale: int/float, default 2. Resolution factor for the PNG.
  """
  fragment, document = _build_html(df, name, target_vars, theme)

  if save_html:
    with open(save_html, "w", encoding="utf-8") as f:
      f.write(document)
    print(f"HTML saved to: {save_html}")

  if save_png:
    _export_html_to_png(document, save_png, scale=png_scale)

  if show:
    try:
      from IPython.display import HTML, display
    except ImportError:
      warnings.warn("IPython is unavailable: use save_html= or save_png=.")
    else:
      display(HTML(fragment))