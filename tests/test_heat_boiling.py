# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import pandas as pd
import pytest

from bsep_sim.heat import boiling


@pytest.mark.needs_data
def test_meyer_reproduces_own_table_in_sample():
    d = pd.read_csv("data/extracted/coolant/19980017166_tableIII_ethanol_CHF.csv", comment="#")
    pred = []
    for _, r in d.iterrows():
        q = boiling.chf_from_vdt(r.pressure_psia, r.V_dTsub_F_fts)
        pred.append(q / boiling.BTU_IN2_S / r.CHF_BTU_in2_s - 1)
    pred = pd.Series(pred)
    # source statement: "nearly all" within +/-20 % (in-sample); locked observed values
    assert (pred.abs() <= 0.20).mean() == pytest.approx(0.921, abs=0.001)
    assert len(pred) == 38


def test_meyer_guards():
    with pytest.raises(ValueError):
        boiling.chf_meyer1998(80e5, 10.0, 520.0, 400.0)     # 1160 psia: above data (and above IPA pc)
    with pytest.raises(ValueError):
        boiling.chf_meyer1998(20e5, 10.0, 400.0, 410.0)
