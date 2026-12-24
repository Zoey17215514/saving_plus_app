"""Server-side SVG charts (no JavaScript or chart library needed)."""

import calendar
import math

from markupsafe import Markup, escape

from ..config import CHART_COLORS
from ..utils import abbreviate


def donut_svg(rows, center_title="", center_value="", size=200, thickness=26):
    """Ring chart. rows = [(label, value)]."""
    r = (size - thickness) / 2 - 2
    c = size / 2
    circ = 2 * math.pi * r
    total = sum(v for _, v in rows)
    parts = [f'<svg viewBox="0 0 {size} {size}" class="donut" role="img" '
             f'aria-label="Spending by category">',
             f'<circle cx="{c}" cy="{c}" r="{r}" fill="none" class="donut-track" '
             f'stroke-width="{thickness}"/>']
    if total > 0:
        offset = 0.0
        for i, (_, value) in enumerate(rows):
            length = value / total * circ
            parts.append(
                f'<circle cx="{c}" cy="{c}" r="{r}" fill="none" stroke="{CHART_COLORS[i % 10]}" '
                f'stroke-width="{thickness}" stroke-dasharray="{length:.2f} {circ - length:.2f}" '
                f'stroke-dashoffset="{-offset:.2f}" transform="rotate(-90 {c} {c})"/>')
            offset += length
    parts.append(f'<text x="{c}" y="{c - 6}" text-anchor="middle" class="svg-muted" '
                 f'font-size="12">{escape(center_title)}</text>')
    parts.append(f'<text x="{c}" y="{c + 16}" text-anchor="middle" class="svg-text" '
                 f'font-size="17" font-weight="700">{escape(center_value)}</text></svg>')
    return Markup("".join(parts))


def trend_svg(rows, height=230):
    """Income vs expense bars. rows = [(month_key, year, month, income, expense)]."""
    width, top, bottom, side = 620, 34, 28, 12
    base = height - bottom
    peak = max([max(r[3], r[4]) for r in rows] + [1])
    group = (width - 2 * side) / len(rows)
    bar = min(group * 0.28, 34)
    show_values = len(rows) <= 8
    out = [f'<svg viewBox="0 0 {width} {height}" class="trend" role="img" '
           f'aria-label="Income and expense by month">',
           '<circle cx="14" cy="12" r="4.5" class="fill-income"/>'
           '<text x="24" y="16" class="svg-muted" font-size="12">Income</text>'
           '<circle cx="84" cy="12" r="4.5" class="fill-expense"/>'
           '<text x="94" y="16" class="svg-muted" font-size="12">Expense</text>',
           f'<line x1="{side}" y1="{base}" x2="{width - side}" y2="{base}" class="svg-axis" '
           f'stroke-width="2"/>']
    for i, (_, _, month, inc, exp) in enumerate(rows):
        cx = side + group * (i + 0.5)
        for j, (value, css) in enumerate(((inc, "fill-income"), (exp, "fill-expense"))):
            x0 = cx - bar - 2 if j == 0 else cx + 2
            if value > 0:
                h = max((base - top) * value / peak, 2)
                out.append(f'<rect x="{x0:.1f}" y="{base - h:.1f}" width="{bar:.1f}" height="{h:.1f}" '
                           f'rx="3" class="{css}"/>')
                if show_values:
                    out.append(f'<text x="{x0 + bar / 2:.1f}" y="{base - h - 5:.1f}" '
                               f'text-anchor="middle" class="svg-muted" font-size="11">'
                               f'{abbreviate(value)}</text>')
        out.append(f'<text x="{cx:.1f}" y="{height - 8}" text-anchor="middle" class="svg-muted" '
                   f'font-size="12">{calendar.month_abbr[month]}</text>')
    out.append("</svg>")
    return Markup("".join(out))
