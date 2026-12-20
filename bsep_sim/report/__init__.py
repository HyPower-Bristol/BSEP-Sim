# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Design report: one command (`bsep report`) from an engine config to an HTML and Markdown report with the CSVs and
figures behind every number. bsep_sim.report.build runs the analysis; .document lays it out; .render writes it."""
from bsep_sim.report.collect import ReportData, build  # noqa: F401
