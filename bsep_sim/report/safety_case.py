# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Safety case page (V09, docs/models/safety-case.md): the design checks of one engine sorted by what is still open, for a review by people.

It works nothing out. Every row is a row of the design-checks table (report.document.checks), so a limit, a value and a verdict are the ones of
the report. The page gives no approval: failed and open rows come first, nothing is drawn in a pass colour, a status that is not known here
counts as NOT CHECKED, and the subjects that the program has no check for are listed every time."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

FAILED, OPEN, REVIEW, ASSUMED, NO_LIMIT, INSIDE = "FAILED", "NOT CHECKED", "REVIEW", "ASSUMED", "NO LIMIT", "INSIDE LIMIT IN THE MODEL"
STATES = {FAILED: "Failed", OPEN: "Not checked", REVIEW: "Need a decision by a person", ASSUMED: "Rest on an assumption", NO_LIMIT: "Have no limit to compare with",
          INSIDE: "Inside their limit in the model"}
# status of the design-checks table -> state here. Anything else is OPEN
STATE = {"FAIL": FAILED, "NOT CHECKED": OPEN, "NOT RUN": OPEN, "NO DATA": OPEN, "REVIEW": REVIEW, "ASSUMED": ASSUMED, "RELIES ON LAYER": ASSUMED, "RELIES ON RESIDUAL": ASSUMED,
         "INFO": NO_LIMIT, "PASS": INSIDE}
STATEMENT = ("This page gives no approval to build, pressurise or fire anything. It lists what BSEP-Sim checked on this design, what failed and what is not checked, "
             "for a review by people who know the hardware. It holds no comparison with a test of this engine.")

# subject -> the start of the names of its checks in the design-checks table, and what it means when the design has none of them
SUBJECTS = (
    ("The hot wall melts or burns through", ("Hot-wall", "Wall outside the cooling jacket", "Coating", "Coolant flow", "Silica layer", "Heat load", "Coolant CHF", "Coolant side", "Cooling relies", "Transient"), "the design has no cooling circuit to check"),
    ("The chamber bursts, collapses or cracks", ("Wall ", "Proof", "Burst", "Liner buckling", "MEOP", "Injector plate", "Flange", "Header wall", "Creep", "Start-up wall yield"), "the design has no structures block"),
    ("The combustion oscillates", ("Chug",), "the injector was not sized, so there is no chugging check"),
    ("The nozzle flow separates", ("Nozzle flow",), "there is no nozzle result"),
    ("The feed system does not hold the design point", ("Fuel ", "Oxidiser ", "Injector"), "the design has no feed block"),
    ("The part is outside a limit of its design file", (), "the design file states no limits for the part"),       # the rows of the section Design limits
    ("The program itself is wrong", ("Verification registry", "Hand calculations"), "the registry was not read"),
)
# what the design-checks table has no row for, always listed
OUTSIDE = (
    ("Ignition, hard start and flame-out", "the igniter page sizes a torch, and a hard start or a flame-out is not modelled"),
    ("High-frequency combustion oscillation", "the screen of the Injector page is not part of the design checks"),
    ("Nozzle side loads and vibration", "bsep sideload gives the side load of a start, which is not part of the design checks"),
    ("A wall without a cooling jacket", "the design checks read the wall over the cooling channels, and bsep uncooled, which heats a bare wall, is not part of them"),
    ("Joints, seals, bolts, welds and leaks", "the design checks cover the cooled wall alone"),
    ("Tanks, lines, valves, regulators and relief devices", "the design checks hold only the pressure left at the engine inlet"),
    ("Oxidiser compatibility and cleanliness", "there is no model of ignition of materials or contamination"),
    ("The part as made: porosity, cracks, trapped powder, real dimensions", "the checks use the drawing and published material data"),
    ("Valve sequence, purge, abort and loss of control", "the start-up and shutdown profiles are inputs, and a fault in them is not modelled"),
    ("Blast, fragments, noise, fire and gases that harm people", "bsep hazard gives distances, which are not part of the design checks and need the site's own authority"),
    ("Procedures, training and the people on site", "a program cannot check this"),
)


@dataclass
class SafetyCase:
    cfg: object
    res: object
    rows: list                                # dict(subject, check, result, criterion, status, state, section)
    registry: list = field(default_factory=list)      # entries that are not verified: dict(id, title, status, headline)
    hand: list = field(default_factory=list)          # hand calculations that do not line up or were left out: [what, why]
    config_path: str | None = None
    created: str = ""

    def counts(self):
        c = Counter(r["state"] for r in self.rows)
        return {s: c.get(s, 0) for s in STATES}

    def headline(self):
        """One line with the open points first. It never says that the design is good."""
        c = self.counts()
        return (f"{c[FAILED]} failed, {c[OPEN]} not checked, {c[REVIEW] + c[ASSUMED]} need a decision or rest on an assumption. "
                f"{len(OUTSIDE)} more subjects have no check in the program." + self.program() + self.left_out())

    def left_out(self):
        n = [r["check"] for r in self.rows if r["status"] == "NOT RUN"]
        return f" This run left out {len(n)} checks that the program can do: {'; '.join(n)}." if n else ""

    def program(self):
        """The open entries of the verification registry, in words."""
        c = Counter(r["status"] for r in self.registry)
        return " Of the checks of the program itself, " + ", ".join(f"{c[k]} {w}" for k, w in (("FAILED", "failed"), ("BLOCKED", "blocked"), ("PENDING", "pending")) if c[k]) + "." if c else ""

    def of(self, state):
        return [r for r in self.rows if r["state"] == state]


def subject(check, section=""):
    if section == "Design limits":
        return SUBJECTS[5][0]
    return next((s for s, names, _ in SUBJECTS if check.startswith(names)), "Other")


def _row(check, result, criterion, status, section):
    return dict(subject=subject(check, section), check=str(check), result=str(result), criterion=str(criterion), status=str(status), state=STATE.get(status, OPEN), section=str(section))


def _hand(res):
    """The row of the hand calculations, and the ones to look at."""
    from bsep_sim.validation import handcalc as hc
    name = "Hand calculations"
    try:
        checks = hc.engine_checks(res)
    except Exception as e:  # noqa: BLE001  the page still stands without them and says so
        return _row(name, "-", f"they stopped: {type(e).__name__}: {e}", "NOT CHECKED", "Verification"), []
    c = Counter(x.status for x in checks)
    skipped = list(getattr(res, "handcalc_skipped", []))
    look = [[x.quantity, f"{x.status}: {x.note}" if x.note else x.status] for x in checks if x.status != "lines up"] + [[s, "left out"] for s in skipped]
    status = "REVIEW" if c.get("does not line up") else "NOT CHECKED" if not checks or skipped else "PASS"
    return _row(name, ", ".join(f"{v} {k}" for k, v in c.items()) or "-", "every hand calculation lines up with the simulation" + (f"; {len(skipped)} left out" if skipped else ""), status, "Verification"), look


def gaps(d, rows):
    """[(check, reason, section)] for the checks that the design-checks table leaves out without a row. A check with no row would look like one that nobody needs."""
    cfg, res, names, out = d.cfg, d.res, [r["check"] for r in rows], []

    def miss(start, name, why, section):
        if not any(n.startswith(start) for n in names):
            out.append((name, why, section))
    if cfg.cooling is not None:
        b = d.band
        miss("Cooling relies", "Cooling relies on the model's over-prediction", d.band_note or ("; ".join(b.flags) if b is not None else "") or "the residual band was not run", "Residual band")
    if cfg.structures is not None and res.regen is not None and res.summary.get("structures_ok") == 1.0:
        life = res.summary.get("min_life", float("nan"))
        note = next((f.split(": ", 1)[-1] for f in res.flags if "life not assessed" in f), "the wall screen gives no life")
        miss("Wall LCF life", "Wall LCF life", f"the screen gives {life:.3g} cycles, and structures.required_cycles states no number to compare with" if life == life else note, "Structures")
    if cfg.feed is not None:
        for start, key in (("Fuel flow limit", "mdot_fuel_max"), ("Oxidiser flow limit", "mdot_ox_max")):
            miss(start, start, f"feed.{key} is not given", "Feed")
    return out


def from_report(d) -> SafetyCase:
    """d: collect.ReportData. Every row of the design-checks table once, a row for each subject the design has no check for, and the hand calculations."""
    from bsep_sim.report.document import checks
    rows = [_row(*r) for r in checks(d)]
    sf = d.cfg.structures and d.cfg.structures.required_sf_yield
    for r in rows:
        if r["check"] == "Wall yield, steady" and r["state"] == INSIDE and sf is not None and sf < 1:          # met, and the wall still yields in every fire
            r.update(state=REVIEW, criterion=r["criterion"] + "; a required factor below 1 accepts that the wall yields in every fire")
    rows += [_row(name, "-", why, "NOT RUN" if why == "not run for this report" else "NOT CHECKED", section) for name, why, section in gaps(d, rows)]
    hand, look = _hand(d.res)
    rows.append(hand)
    have = {r["subject"] for r in rows}
    rows += [dict(subject=s, check=f"No check: {s[0].lower()}{s[1:]}", result="-", criterion=why, status="NOT CHECKED", state=OPEN, section="-") for s, _, why in SUBJECTS if s not in have]
    reg = [{k: r[k] for k in ("id", "title", "status", "headline")} for r in d.registry if r["status"] in ("FAILED", "PENDING", "BLOCKED")]
    order = {s: i for i, (s, *_) in enumerate(SUBJECTS)}
    rows.sort(key=lambda r: (list(STATES).index(r["state"]), order.get(r["subject"], 99)))
    return SafetyCase(d.cfg, d.res, rows, reg, look, d.config_path, datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))


def build(cfg, config_path=None, quick=False, workers=None, progress=None) -> SafetyCase:
    """quick: without the transient and the residual band. Their rows then read NOT CHECKED."""
    from bsep_sim.report.collect import build as collect
    return from_report(collect(cfg, config_path=config_path, band=not quick, transient=not quick, workers=workers, progress=progress))


def notes(res):
    """Every flag of the analysis, the most serious first. A flag that the report counts as information can still ask for hardware, such as a relief valve."""
    from bsep_sim.report.document import severity
    return sorted(res.flags, key=lambda f: ("bad", "warn", "info").index(severity(f)))


def layout(s):
    from bsep_sim.report.document import Doc
    doc = Doc()
    doc.p(STATEMENT)
    doc.p(s.headline())
    n = 0
    for state, title in STATES.items():
        rows = s.of(state)
        doc.h(f"{title} ({len(rows)})", f"state-{n}")
        n += 1
        if state == OPEN:
            doc.p("An open row is no result, good or bad. The reason is in the third column.")
        if state == INSIDE:
            doc.p("The model gives a value inside the limit. That is a statement about the model.")
        if not rows:
            doc.p("None.")
            continue
        doc.table(["subject", "check", "required, or why it is open", "result", "state", "status in the report"],
                  [[r["subject"], r["check"], r["criterion"], r["result"], r["state"], f"{r['status']} ({r['section']})"] for r in rows], status_col=4, cls="small")
        if state == OPEN:
            doc.h3("Subjects without a check in the program")
            doc.p("This list is the program's own and is not complete. Add what your hazard review finds.")
            doc.table(["subject", "why", "state"], [[a, why, OPEN] for a, why in OUTSIDE], status_col=2, cls="small")
    doc.h("Checks of the program that are open", "program")
    if s.registry:
        doc.table(["id", "title", "status", "headline"], [[r["id"], r["title"], r["status"], r["headline"]] for r in s.registry], status_col=2, cls="small")
    else:
        doc.p("No entry of the verification registry is failed, pending or blocked." if any(r["check"] == "Verification registry" and r["status"] == "PASS" for r in s.rows) else
              "The registry was not read, so nothing is known about its entries.")
    if s.hand:
        doc.table(["hand calculation", "what to look at"], s.hand, cls="small")
    doc.h("Warnings and notes of the analysis", "warnings")
    doc.flags(notes(s.res)) if s.res.flags else doc.p("None.")
    m = s.res.manifest
    doc.h("What this page was made from", "record")
    doc.table(["item", "value"], [["config", s.config_path or "(in memory)"], ["config hash (SHA-256)", m["config_sha256"]], ["BSEP-Sim version", m["code"]["version"]],
                                  ["code revision", m["git"] + (" with local changes to code or data" if m["code"]["changed"] else "")], ["data tables hash (SHA-256)", m["data"]["sha256"]], ["made", s.created]], cls="small")
    return doc


TITLE = "safety case page"
FOOTER = "This page gives no approval. It is made again from the design each time, so a printed copy is only valid for the config hash above."


def write(s, out_dir, formats=("html", "md", "pdf")) -> dict:
    """safety_case.html, .md and .pdf in out_dir. Returns {kind: path}."""
    from bsep_sim.engine import io
    from bsep_sim.report import document as dc
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    io.clear(out, [f"safety_case.{x}" for x in ("html", "md", "pdf")])
    doc, paths = layout(s), {}
    if "html" in formats:
        paths["html"] = out / "safety_case.html"
        paths["html"].write_text(dc.to_html(doc, s, TITLE, FOOTER), encoding="utf-8")
    if "md" in formats:
        paths["md"] = out / "safety_case.md"
        paths["md"].write_text(dc.to_markdown(doc, s, TITLE), encoding="utf-8")
    if "pdf" in formats:
        from bsep_sim.report.pdf import report_pdf
        paths["pdf"] = report_pdf(doc, s, out / "safety_case.pdf", dc.severity, dc.STATUS_CLASS, dc.REG_CLASS, TITLE, "This page gives no approval.")
    return paths


def to_dict(s) -> dict:
    return dict(name=s.cfg.name, created=s.created, statement=STATEMENT, headline=s.headline(), counts=s.counts(), titles=STATES, rows=s.rows, outside=[dict(subject=a, why=w) for a, w in OUTSIDE],
                registry=s.registry, hand=s.hand, notes=notes(s.res))
