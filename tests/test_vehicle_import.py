# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""OpenRocket and RASAero import (docs/models/vehicle-import.md). The files are written here by hand, with masses and stations worked out by
hand beside them. tools/validate_vehicle_import.py compares real OpenRocket files with OpenRocket's own results."""
import base64
import csv
import gzip
import io
import math
import zipfile
from pathlib import Path

import numpy as np
import pytest
import yaml

from bsep_sim.flight import config as fc, vehicle_import as vi

ROOT = Path(__file__).resolve().parents[1]
BASE = yaml.safe_load((ROOT / "configs/flight_example.yaml").read_text(encoding="utf-8"))

ORK = """<?xml version='1.0' encoding='utf-8'?>
<openrocket version="1.10" creator="test"><rocket><name>Hand rocket</name>
<motorconfiguration configid="A" default="true"/><motorconfiguration configid="B"/>
<subcomponents><stage><name>Top</name><subcomponents>
 <nosecone><finish>smooth</finish><material type="bulk" density="1000.0">x</material><length>0.3</length><thickness>filled</thickness>
  <shape>conical</shape><aftradius>0.05</aftradius></nosecone>
 <bodytube><finish>smooth</finish><material type="bulk" density="2000.0">x</material><length>1.0</length><thickness>0.002</thickness><radius>auto 0.05</radius>
  <subcomponents>
   <trapezoidfinset><instancecount>4</instancecount><axialoffset method="bottom">-0.05</axialoffset><material type="bulk" density="1500.0">x</material>
    <thickness>0.004</thickness><crosssection>square</crosssection><cant>0.0</cant><rootchord>0.2</rootchord><tipchord>0.1</tipchord><sweeplength>0.08</sweeplength><height>0.1</height></trapezoidfinset>
   <masscomponent><axialoffset method="middle">0.1</axialoffset><packedlength>0.2</packedlength><packedradius>0.03</packedradius><mass>1.5</mass></masscomponent>
   <parachute><name>Main</name><axialoffset method="top">0.1</axialoffset><packedlength>0.1</packedlength><packedradius>0.03</packedradius><cd>0.75</cd>
    <material type="surface" density="0.06">x</material><deployevent>ejection</deployevent><deployaltitude>200.0</deployaltitude><deploydelay>0.0</deploydelay>
    <deploymentconfiguration configid="A"><deployevent>altitude</deployevent><deployaltitude>150.0</deployaltitude><deploydelay>1.0</deploydelay></deploymentconfiguration>
    <diameter>2.0</diameter><linecount>8</linecount><linelength>2.0</linelength><linematerial type="line" density="0.002">x</linematerial></parachute>
  </subcomponents></bodytube></subcomponents></stage>
 <stage><name>Bottom</name><separationevent>burnout</separationevent><separationdelay>0.7</separationdelay><subcomponents>
  <transition><material type="bulk" density="2000.0">x</material><length>0.1</length><thickness>0.002</thickness><shape>conical</shape><foreradius>auto 0.05</foreradius><aftradius>0.06</aftradius></transition>
  <bodytube><overridemass>3.0</overridemass><overridesubcomponentsmass>true</overridesubcomponentsmass><overridecg>0.25</overridecg><overridesubcomponentscg>true</overridesubcomponentscg>
   <material type="bulk" density="2000.0">x</material><length>0.8</length><thickness>0.002</thickness><radius>0.06</radius>
   <subcomponents><freeformfinset><fincount>3</fincount><position type="bottom">0.0</position><material type="bulk" density="1500.0">x</material><thickness>0.004</thickness><crosssection>airfoil</crosssection>
     <finpoints><point x="0.0" y="0.0"/><point x="0.08" y="0.1"/><point x="0.18" y="0.1"/><point x="0.2" y="0.0"/></finpoints></freeformfinset>
    <innertube><axialoffset method="bottom">0.0</axialoffset><material type="bulk" density="1000.0">x</material><length>0.3</length><outerradius>0.03</outerradius><thickness>0.001</thickness>
     <motormount><motor configid="A"><designation>K500</designation></motor></motormount></innertube></subcomponents></bodytube>
 </subcomponents></stage></subcomponents></rocket></openrocket>"""

CDX = """<RASAeroDocument><FileVersion>2</FileVersion><RocketDesign>
<NoseCone><PartType>NoseCone</PartType><Length>20</Length><Diameter>6</Diameter><Shape>Von Karman Ogive</Shape><BluntRadius>0</BluntRadius><Location>0</Location></NoseCone>
<BodyTube><PartType>BodyTube</PartType><Length>100</Length><Diameter>6</Diameter><LaunchLugDiameter>0</LaunchLugDiameter><RailGuideDiameter>0.5</RailGuideDiameter><Location>20</Location>
 <Fin><Count>4</Count><Chord>12</Chord><Span>6</Span><SweepDistance>8</SweepDistance><TipChord>4</TipChord><Thickness>0.25</Thickness><LERadius>0</LERadius><Location>13</Location><AirfoilSection>Hexagonal</AirfoilSection></Fin></BodyTube>
<BoatTail><Length>4</Length><Diameter>6</Diameter><RearDiameter>4.5</RearDiameter><Location>120</Location></BoatTail>
<Surface>Smooth Paint</Surface></RocketDesign>
<LaunchSite><Altitude>4600</Altitude><RodAngle>4</RodAngle><RodLength>17</RodLength><WindSpeed>10</WindSpeed></LaunchSite>
<Recovery><Altitude1>1000</Altitude1><DeviceType1>Parachute</DeviceType1><Event1>True</Event1><Size1>24</Size1><EventType1>Apogee</EventType1><CD1>1.5</CD1>
<Altitude2>1000</Altitude2><DeviceType2>Parachute</DeviceType2><Event2>True</Event2><Size2>120</Size2><EventType2>Altitude</EventType2><CD2>2.2</CD2></Recovery>
<SimulationList><Simulation><SustainerEngine>X</SustainerEngine><SustainerLaunchWt>100</SustainerLaunchWt><SustainerCG>75</SustainerCG></Simulation></SimulationList></RASAeroDocument>"""


@pytest.fixture(scope="module")
def imp():
    return vi.loads(ORK.encode(), "hand.ork")


def test_top_stage_masses_by_hand(imp):
    """Cone: 1000 x pi 0.05^2 0.3 / 3 = 0.7854 kg at 0.225 m. Tube: 2000 x pi (0.05^2 - 0.048^2) x 1 = 1.2315 kg at 0.8 m.
    Fins: 4 x 0.015 m2 x 0.004 x 1500 = 0.36 kg, leading edge at 0.3 + 1 - 0.05 - 0.2 = 1.05 m. Parachute: pi x 0.06 + 16 x 0.002 = 0.2205 kg."""
    m, x, *_ = imp.dry(0)
    parts = [(0.785398, 0.225), (1.231504, 0.8), (0.36, 1.05 + (0.08 * 0.4 + 0.2 ** 2 + 0.1 ** 2 + 0.02) / 0.9), (1.5, 0.3 + 0.5 + 0.1), (0.220496, 0.45)]
    assert m == pytest.approx(sum(a for a, _ in parts), rel=1e-4)
    assert x == pytest.approx(sum(a * b for a, b in parts) / sum(a for a, _ in parts), rel=1e-4)


def test_geometry_and_events(imp):
    assert imp.nose == dict(nose_shape="cone", nose_length=0.3, radius=0.05, nose_parameter=None) and imp.roughness == pytest.approx(20e-6)
    f = imp.stages[0].fins[0]
    assert f["x_te"] == pytest.approx(1.25) and (f["root_chord"], f["tip_chord"], f["semispan"], f["sweep_x"]) == (0.2, 0.1, 0.1, 0.08)
    assert imp.stages[0].recovery == [dict(name="Main", diameter=2.0, cd=0.75, event="altitude", altitude=150.0, delay=1.0)]     # default configuration
    assert imp.stages[1].separation_delay == 0.7 and imp.stages[1].x_aft == pytest.approx(2.2)
    assert any("K500" in n for n in imp.notes)


def test_override_covers_the_parts_inside(imp):
    """The lower tube with its fins and motor tube is set to 3 kg at 0.25 m from its front, 1.4 m from the nose. The cone ahead keeps its mass:
    2000 x pi x (2 x 0.055 - t') t' x 0.1 with t' = 0.002 x sqrt(1.01) = 0.1375 kg."""
    m, x, *_ = imp.dry(1)
    t = 0.002 * math.sqrt(1 + 0.1 ** 2)
    cone = 2000 * math.pi * (2 * 0.055 - t) * t * 0.1
    assert m == pytest.approx(3.0 + cone, rel=1e-3)
    assert (m * x - 3.0 * 1.65) / cone == pytest.approx(1.35, abs=0.005)


def test_equal_trapezoid_of_a_free_outline():
    """A trapezoid entered as points comes back as itself, and an ellipse keeps its area pi c s / 4 and its centroid at half chord."""
    assert vi.fin_planform([(0, 0), (0.08, 0.1), (0.18, 0.1), (0.2, 0)]) == pytest.approx((0.2, 0.1, 0.1, 0.08))
    th = np.linspace(math.pi, 0, 2001)
    r, t, s, w = vi.fin_planform([(0.1 * (1 + math.cos(a)), 0.15 * math.sin(a)) for a in th])
    assert (r + t) / 2 * s == pytest.approx(math.pi / 4 * 0.2 * 0.15, rel=1e-4)
    assert (w * (r + 2 * t) + r * r + t * t + r * t) / (3 * (r + t)) == pytest.approx(0.1, rel=1e-4)


def test_merge_and_fly(imp):
    d, notes = vi.merge(imp, BASE)
    assert d["boosters"] == [] and any("lower stage" in n for n in notes)
    assert [l["name"] for l in d["dry"]] == ["Top airframe", "engine"]        # the engine lump of the base stays
    c = fc.FlightConfig.model_validate(d)
    assert c.tail == pytest.approx(1.3) and c.engine.nozzle_station == pytest.approx(1.3)
    assert any("outside the body" in f for f in fc.layout_flags(c))           # the example's tanks do not fit this short body
    b = dict(sections=[dict(length=1, radius=1)], dry=[dict(mass=1, x_cg=1)], ox_tank=dict(BASE["ox_tank"], x_outlet=1.7, radius=0.05), fuel_tank=dict(BASE["fuel_tank"], x_outlet=2.1, radius=0.05),
             engine=dict(BASE["engine"], burn_time=2.0), ignition_delay=0.2)
    d, _ = vi.merge(imp, dict(BASE, boosters=[b]))
    c = fc.FlightConfig.model_validate(d)
    rk = fc.build(c)[0]
    assert rk.aero.length == pytest.approx(2.2) and rk.aero.reference_diameter == pytest.approx(0.12) and len(rk.aero.fins) == 2
    assert c.boosters[0].separation_delay == 0.7 and c.boosters[0].ignition_delay == 0.2
    assert c.boosters[0].fins[0].root_te_from_tail == pytest.approx(0.0, abs=1e-12)


def test_rasaero_by_hand():
    """Inches. Fin leading edge 13 in ahead of the tube's aft end at 120 in, root 12 in: trailing edge at 119 in. Body ends at 124 in."""
    r = vi.loads(CDX.encode(), "x.CDX1")
    f = r.stages[0].fins[0]
    assert f["x_te"] == pytest.approx(119 * 0.0254) and f["semispan"] == pytest.approx(0.1524) and f["profile"] == "airfoil"
    assert r.stages[0].x_aft == pytest.approx(124 * 0.0254) and r.nose["nose_shape"] == "haack" and r.roughness == 5e-6
    assert r.launch["site_altitude"] == pytest.approx(1402.08) and r.launch["elevation_deg"] == 86.0 and r.launch["rail_length"] == pytest.approx(5.1816)
    a, b = r.stages[0].recovery
    assert (a["event"], b["event"], b["altitude"]) == ("apogee", "altitude", pytest.approx(304.8)) and b["diameter"] == pytest.approx(3.048)
    assert any("45.36 kg" in n for n in r.notes)
    d, notes = vi.merge(r, BASE)
    c = fc.FlightConfig.model_validate(d)
    assert "dry masses kept from the flight config" in notes and len(c.dry) == 2
    v = fc._airframe(c, 0, 0.0)
    assert v.components[-1].r_aft == pytest.approx(2.25 * 0.0254) and v.fins[0].x_root_le == pytest.approx(107 * 0.0254)
    s = fc.simulate_flight(c.model_copy(update=dict(mode="3dof")), rtol=1e-6)
    assert s.summary["apogee_m"] > 1000 and s.descent.landing["rate"] > 0


def test_turn_over_at_apogee_does_not_stop_a_6dof_flight():
    """This vehicle is barely stable and lags its flight path at apogee. 6-DOF and 3-DOF agree, and a strong wind off the rail still stops it."""
    from bsep_sim.flight.aero import ValidityError
    c = fc.FlightConfig.model_validate(vi.merge(vi.loads(CDX.encode()), BASE)[0])
    a, b = (fc.simulate_flight(c.model_copy(update=dict(mode=m, recovery=[])), rtol=1e-7) for m in ("6dof", "3dof"))
    assert np.degrees(a.diagnostics["alpha"].max()) > 30 and any("near apogee" in f for f in a.flags)
    assert a.summary["apogee_m"] == pytest.approx(b.summary["apogee_m"], rel=0.03)
    c = c.model_copy(update=dict(launch=c.launch.model_copy(update=dict(wind_east=25.0))))
    with pytest.raises(ValidityError, match="angle of attack"):
        fc.simulate_flight(c, rtol=1e-6)


def test_containers_and_refusals():
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("rocket.ork", ORK)
    assert vi.loads(z.getvalue()).name == vi.loads(gzip.compress(ORK.encode())).name == "Hand rocket"
    for data, why in ((b"hello", "not an OpenRocket"), (b"<a/>", "neither"), (b'<!DOCTYPE a [<!ENTITY x "y">]><openrocket/>', "document type"), (b"PK\x03\x04bad", None)):
        with pytest.raises((ValueError, zipfile.BadZipFile), match=why):
            vi.loads(data)
    with pytest.raises(ValueError, match="nose cone"):
        vi.loads(ORK.replace("nosecone", "bulkhead").encode())


def test_server_import():
    from bsep_sim.server import inputs
    from bsep_sim.server.st_vehicle import import_vehicle
    r = import_vehicle(dict(name="hand.ork", data=base64.b64encode(ORK.encode()).decode(), flight=BASE))
    assert r["name"] == "Hand rocket" and r["stages"] == ["Top", "Bottom"] and r["config"]["body"]["radius"] == 0.05
    for bad in (dict(data="%%", flight=BASE), dict(data=base64.b64encode(b"nope").decode(), flight=BASE), dict(flight=BASE), dict(data=base64.b64encode(b"PK\x03\x04bad").decode(), flight=BASE)):
        with pytest.raises(inputs.InputError):
            import_vehicle(dict(name="x", **bad))


def test_cli_vehicle(tmp_path, capsys):
    from bsep_sim import cli
    p, o = tmp_path / "x.CDX1", tmp_path / "o.yaml"
    p.write_text(CDX, encoding="utf-8")
    assert cli.main(["vehicle", str(p), "-o", str(o)]) == 0
    assert "RASAero" in capsys.readouterr().out and yaml.safe_load(o.read_text(encoding="utf-8"))["body"]["nose_shape"] == "haack"
    assert cli.main(["vehicle", str(ROOT / "README.md")]) != 0


def test_openrocket_cross_code_record():
    """The stored comparison with OpenRocket 24.12 (tools/validate_vehicle_import.py): masses to its printed gram, descent rates to 1 %, and
    apogee within the band the documentation states. The one file with steps in its body is listed apart."""
    rows = list(csv.DictReader(open(ROOT / "data/validation/flight_openrocket_cross_code.csv", encoding="utf-8")))
    assert len(rows) >= 20
    for r in rows:
        assert abs(float(r["dry_mass_kg"]) - float(r["dry_mass_or_kg"])) < 1.6e-3
        assert abs(float(r["landing_rate"]) / float(r["landing_rate_or"]) - 1) < 0.01
    good = [float(r["apogee_m"]) / float(r["apogee_or_m"]) - 1 for r in rows if r["apogee_counts"] == "True" and not r["file"].startswith("Dual")]
    assert len(good) >= 10 and max(abs(x) for x in good) < 0.045
