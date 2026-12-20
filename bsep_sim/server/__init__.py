# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Local live-calculation server for the BSEP-Sim front end (docs/models/live-server.md).

Everything is computed from the inputs sent with each request; nothing is looked up from earlier runs.
Start with `bsep serve`. Binds 127.0.0.1 only.
"""
