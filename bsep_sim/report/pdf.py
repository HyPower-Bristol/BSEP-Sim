# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""PDF of the design report, drawn with matplotlib's PDF backend (the only PDF writer in the venv; no HTML engine is installed).

The report's own blocks (headings, paragraphs, tables, flags, figures, the config) are laid out on A4 pages in the order
`document.layout` produced them, so the text, the units and the silica caveats are those of the HTML report. Text and tables are vector
(TrueType embedded, selectable); the report figures are placed as 300 dpi raster images of the same matplotlib figures."""
from __future__ import annotations

import io
from datetime import datetime, timezone

import matplotlib

matplotlib.use("Agg")
import matplotlib.image as mimg  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_agg import FigureCanvasAgg  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.font_manager import FontProperties  # noqa: E402

from bsep_sim.plain import plain  # noqa: E402

INK, MUTED, RULE = "#1f2328", "#59636e", "#d0d7de"
COLOR = {"ok": "#1a7f37", "bad": "#b3261e", "warn": "#9a6700", "info": "#59636e"}
FAMILY = ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"]
A4 = (8.27, 11.69)
FIG_DPI = 300


class Measure:
    """Text width in inches by the Agg renderer, cached."""

    def __init__(self):
        fig = Figure(figsize=A4, dpi=72)
        self.r = FigureCanvasAgg(fig).get_renderer()
        self.cache = {}

    def width(self, s, size, weight="normal", family=None):
        k = (s, size, weight, family)
        if k not in self.cache:
            fp = FontProperties(family=family or FAMILY, size=size, weight=weight)
            self.cache[k] = max(self.r.get_text_width_height_descent(ln, fp, False)[0] for ln in s.split("\n")) / 72.0
        return self.cache[k]

    def wrap(self, text, width, size, weight="normal", family=None):
        out = []
        for para in str(text).split("\n"):
            line = ""
            for w in para.split(" "):
                cand = w if not line else line + " " + w
                if line and self.width(cand, size, weight, family) > width:
                    out.append(line)
                    line = w
                else:
                    line = cand
            out.append(line)
        return out


def status_color(v, status_map):
    v = str(v).replace("\u00a0", " ")
    return COLOR[status_map.get(v, status_map.get(v.split(" ")[0], "info"))]


class Pages:
    """A4 pages as figures with one axes in inch coordinates (origin top left); `cursor` is y in inches from the top."""

    def __init__(self, title, footer, margin=0.7, landscape=False):
        self.size = A4[::-1] if landscape else A4
        self.m, self.title, self.footer = margin, title, footer
        self.W = self.size[0] - 2 * margin
        self.top, self.bottom = margin, self.size[1] - margin - 0.1
        self.pages, self.meas = [], Measure()
        self.new()

    def new(self):
        fig = Figure(figsize=self.size)
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, self.size[0])
        ax.set_ylim(self.size[1], 0)
        ax.axis("off")
        self.fig, self.ax, self.y = fig, ax, self.top
        self.pages.append(fig)

    def room(self, h):
        if self.y + h > self.bottom:
            self.new()

    def text(self, x, y, s, size=8, weight="normal", color=INK, family=None, ha="left", va="top", **kw):
        return self.ax.text(x, y, s, fontsize=size, fontweight=weight, color=color, family=family or FAMILY, ha=ha, va=va, **kw)

    def rule(self, y, color=RULE, lw=0.5, x0=None, x1=None):
        self.ax.plot([self.m if x0 is None else x0, self.m + self.W if x1 is None else x1], [y, y], color=color, lw=lw, solid_capstyle="butt")

    def paragraph(self, s, size=8, color=INK, weight="normal", gap=0.07, width=None, family=None, x=None):
        lh = size * 1.32 / 72
        lines = self.meas.wrap(s, width or self.W, size, weight, family)
        i = 0
        while i < len(lines):
            fit = max(1, int((self.bottom - self.y) / lh))
            if fit < min(2, len(lines) - i):
                self.new()
                continue
            chunk = lines[i:i + fit]
            self.text(self.m if x is None else x, self.y, "\n".join(chunk), size, weight, color, family, linespacing=1.32)
            self.y += lh * len(chunk)
            i += len(chunk)
            if i < len(lines):
                self.new()
        self.y += gap

    def heading(self, s, size, rule=False):
        lh = size * 1.3 / 72
        self.room(lh + 0.75)
        self.y += 0.14 if size >= 11 else 0.08
        if rule:
            self.rule(self.y - 0.05, INK, 0.6)
            self.y += 0.04
        self.text(self.m, self.y, s, size, "bold")
        self.y += lh + 0.07

    def image(self, png, caption, size=7):
        img = mimg.imread(io.BytesIO(png))
        h, w = img.shape[:2]
        wi = min(self.W, w / FIG_DPI)
        hi = wi * h / w
        cap = self.meas.wrap(caption, self.W, size)
        need = hi + len(cap) * size * 1.32 / 72 + 0.15
        self.room(need)
        self.ax.imshow(img, extent=(self.m, self.m + wi, self.y + hi, self.y), interpolation="none", aspect="auto", zorder=1)
        self.ax.set_xlim(0, self.size[0])
        self.ax.set_ylim(self.size[1], 0)
        self.y += hi + 0.04
        self.paragraph(caption, size, MUTED, gap=0.12)

    def table(self, cols, rows, status_col=None, status_map=None, num_cols=(), size=6.6, frac=1.0, pad=0.045, mark=None):
        """mark(column, text): the class of a cell that has to stand out (COLOR), printed bold, or None."""
        m = self.meas
        avail = self.W * frac
        lh = size * 1.3 / 72
        n = len(cols)
        cell = lambda v: str(v)  # noqa: E731
        sc = {status_col} if isinstance(status_col, int) else set(status_col or ())
        cls = lambda i, v: mark(i, cell(v)) if mark else None  # noqa: E731
        wt = lambda i, v="": "bold" if i in sc or cls(i, v) else "normal"  # noqa: E731
        nat = [max([m.width(cols[i], size, "bold")] + [m.width(cell(r[i]), size, wt(i, r[i])) for r in rows]) + 2 * pad + 0.04 for i in range(n)]
        mn = [max([m.width(w, size, wt(i, r[i])) for r in rows for w in cell(r[i]).split(" ")] + [min(m.width(cols[i], size, "bold"), 0.9)]) + 2 * pad + 0.04 for i in range(n)]
        if sum(nat) <= avail:
            w = [x * avail / sum(nat) for x in nat]
        else:
            spare = max(avail - sum(mn), 0.0)
            extra = [a - b for a, b in zip(nat, mn)]
            tot = sum(extra) or 1.0
            w = [b + spare * e / tot for b, e in zip(mn, extra)]
        xs = [self.m + sum(w[:i]) for i in range(n)]

        def header():
            hl = [m.wrap(c, w[i] - 2 * pad, size, "bold") for i, c in enumerate(cols)]
            h = max(len(x) for x in hl) * lh + 2 * pad
            self.room(h + 3 * lh)
            for i, c in enumerate(hl):
                self.text(xs[i] + pad if i not in num_cols else xs[i] + w[i] - pad, self.y + pad, "\n".join(c), size, "bold", MUTED,
                          ha="left" if i not in num_cols else "right", linespacing=1.3)
            self.y += h
            self.rule(self.y, INK, 0.7)
        header()
        for r in rows:
            cl = [m.wrap(cell(v), w[i] - 2 * pad, size, wt(i, v)) for i, v in enumerate(r)]
            h = max(len(x) for x in cl) * lh + 2 * pad
            if self.y + h > self.bottom:
                self.new()
                header()
            for i, c in enumerate(cl):
                col = COLOR[cls(i, r[i])] if cls(i, r[i]) else status_color(r[i], status_map or {}) if i in sc else INK
                self.text(xs[i] + pad if i not in num_cols else xs[i] + w[i] - pad, self.y + pad, "\n".join(c), size, wt(i, r[i]), col,
                          ha="left" if i not in num_cols else "right", linespacing=1.3)
            self.y += h
            self.rule(self.y, RULE, 0.4)
        self.y += 0.12

    def save(self, path, meta=None):
        n = len(self.pages)
        with plt.rc_context({"pdf.fonttype": 42}), PdfPages(path, metadata=meta or {}) as pdf:
            for i, fig in enumerate(self.pages, 1):
                ax = fig.axes[0]
                ax.plot([self.m, self.m + self.W], [self.size[1] - self.m + 0.02] * 2, color=RULE, lw=0.5)
                ax.text(self.m, self.size[1] - self.m + 0.07, self.footer, fontsize=6.5, color=MUTED, va="top", family=FAMILY)
                ax.text(self.m + self.W, self.size[1] - self.m + 0.07, f"page {i} of {n}", fontsize=6.5, color=MUTED, va="top", ha="right", family=FAMILY)
                pdf.savefig(fig)
                plt.close(fig)
        return path


def report_pdf(doc, d, path, severity, status_class, reg_class, title="design report", note="UNVALIDATED for this engine unless the verification table says otherwise."):
    """Render a document.Doc of design report `d` (collect.ReportData, or anything with cfg, res and config_path) to `path`."""
    from bsep_sim.report.document import _config_name
    when = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    o = d.cfg.operating
    pg = Pages(d.cfg.name, f"{d.cfg.name}: BSEP-Sim {title}, {when}. {note}")
    pg.text(pg.m, pg.y, f"BSEP-SIM {title.upper()}", 7, "normal", MUTED)
    pg.y += 0.2
    pg.text(pg.m, pg.y, d.cfg.name, 17, "bold")
    pg.y += 0.33
    pg.paragraph(f"{o.oxidizer}/{o.fuel}, Pc {o.pc / 1e5:.0f} bar, O/F {o.of:g}, {d.res.summary['thrust_sl']:.0f} N sea level, liner {d.cfg.liner}. "
                 f"Generated {when} from {_config_name(d)}.", 7.5, MUTED, gap=0.1)
    pg.rule(pg.y, INK, 1.0)
    pg.y += 0.05
    smap = {**{k: v for k, v in status_class.items()}, **{k: v for k, v in reg_class.items()}}
    for b in doc.blocks:
        k = b[0]
        if k == "h2":
            pg.heading(b[1], 11.5, rule=True)
        elif k == "h3":
            pg.heading(b[1], 8.5)
        elif k == "p":
            pg.paragraph(b[1])
        elif k == "table":
            _, cols, rows, sc, cls, nc = b
            pg.table(cols, rows, sc, smap, nc or (), size=6.2 if cls == "small" else 6.8, frac=0.62 if cls == "kv" else 1.0)
        elif k == "fig":
            fig = getattr(b[2], "fig", None)
            if fig is not None:
                buf = io.BytesIO()
                fig.savefig(buf, format="png", dpi=FIG_DPI, bbox_inches="tight", pad_inches=0.05)
                pg.image(buf.getvalue(), b[3])
            else:
                pg.paragraph(f"[figure {b[1]} not available in this render] {b[3]}", 7, MUTED)
        elif k == "flags":
            for f in b[1]:
                sev = severity(f)
                lines = pg.meas.wrap(plain(f), pg.W - 0.18, 7)
                h = len(lines) * 7 * 1.32 / 72 + 0.05
                pg.room(h)
                pg.ax.plot([pg.m + 0.03] * 2, [pg.y, pg.y + h - 0.03], color={"bad": COLOR["bad"], "warn": "#d4a72c", "info": RULE}[sev], lw=2, solid_capstyle="butt")
                pg.text(pg.m + 0.15, pg.y, "\n".join(lines), 7, linespacing=1.32)
                pg.y += h + 0.03
            pg.y += 0.06
        elif k == "pre":
            for ln in b[1].rstrip().split("\n"):
                pg.room(0.12)
                pg.text(pg.m, pg.y, ln[:150], 5.6, family=["Menlo", "DejaVu Sans Mono"])
                pg.y += 5.6 * 1.3 / 72
            pg.y += 0.1
    return pg.save(path, {"Title": f"{d.cfg.name}: BSEP-Sim {title}", "Creator": "BSEP-Sim"})
