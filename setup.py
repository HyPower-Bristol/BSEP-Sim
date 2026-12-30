# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The settings are in pyproject.toml. This puts the example engines of configs/ in the wheel, as bsep_sim/examples,
and the feature list with the validation ranks, as bsep_sim/features.csv."""
import shutil
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py


class Build(build_py):
    def run(self):
        super().run()
        if self.editable_mode:                  # a clone reads configs/ itself
            return
        src, dst = Path(__file__).resolve().parent / "configs", Path(self.build_lib) / "bsep_sim/examples"
        for f in src.rglob("*.yaml"):
            if not f.name.startswith("."):
                to = dst / f.relative_to(src)
                to.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(f, to)
        shutil.copyfile(src.parent / "docs/status/features.csv", Path(self.build_lib) / "bsep_sim/features.csv")


setup(cmdclass={"build_py": Build})
