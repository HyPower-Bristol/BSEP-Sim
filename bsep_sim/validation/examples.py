# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Worked examples from books and reports, solved again with the functions of this program (docs/models/worked-examples.md).

Each example keeps what the source gives, how to do it by hand, the answer the source prints and the program's own answer. The band beside a
result comes from the digits the source prints, from how well its chart can be read, or is a chosen share of the answer, which the note then says.

    bsep examples                 the list with every result
    bsep examples venturi         one example in full
    python -m bsep_sim.validation.examples docs        writes the tables of the wiki page"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

LB, IN, FT, PSI, R = 0.45359237, 0.0254, 0.3048, 6894.757293168, 5.0 / 9.0
D = math.degrees


@dataclass
class Answer:
    name: str
    text: str                   # the answer as the source prints it
    unit: str
    band: float                 # largest difference, in the unit of the answer
    value: float = float("nan")
    read: bool = False          # read from a chart of the source

    @property
    def printed(self) -> float:
        return float(self.text.replace(",", ""))

    @property
    def shown(self) -> str:
        """The program's answer with one digit more than the source prints."""
        if not math.isfinite(self.value):
            return "-"
        return f"{self.value:,.{len(self.text.partition('.')[2]) + 1}f}" if "." in self.text else f"{self.value:,.0f}"

    @property
    def ok(self) -> bool:
        return bool(math.isfinite(self.value) and abs(self.value - self.printed) <= self.band)


@dataclass
class Example:
    id: str
    topic: str
    title: str
    source: str                 # key in docs/references.bib
    where: str                  # page, table or number in the source
    question: str
    given: list                 # [(name, value with unit)]
    by_hand: str                # one or two sentences
    tex: str                    # the formula for the wiki page
    model: str                  # page of the model, below docs/models
    solve: object               # () -> [Answer]
    note: str = ""
    code: str = ""
    answers: list = field(default_factory=list)

    def run(self) -> "Example":
        self.answers = self.solve()
        return self

    @property
    def ok(self) -> bool:
        return bool(self.answers) and all(a.ok for a in self.answers)


# --- the calculations -------------------------------------------------------------------------------------------------------------------

def _expansion():
    from bsep_sim.heat.bartz import mach_from_area_ratio
    from bsep_sim.nozzle.extension import prandtl_meyer
    M = mach_from_area_ratio(2.637, 1.4, True)
    t = 1.0 / (1.0 + 0.2 * M * M)
    return [Answer("Mach number", "2.50", "", 0.005, M), Answer("p / p₀", "0.05853", "", 5e-5, t ** 3.5), Answer("T / T₀", "0.4444", "", 3e-4, t),
            Answer("Prandtl-Meyer angle", "39.124", "°", 0.02, D(prandtl_meyer(M, 1.4)))]


def _pitot():
    from bsep_sim.nozzle.exhaust import pitot
    return [Answer("p₁ / stagnation pressure behind the shock", "0.1173", "", 5e-5, 1.0 / pitot(2.5, 1.4))]


def _deflector():
    from bsep_sim.nozzle.exhaust import oblique_shock
    s = oblique_shock(3.12, 1.2, math.radians(30.0))
    return [Answer("Mach number behind the shock", "1.87", "", 0.02, s["mach"], True), Answer("static pressure", "50.5", "psia", 1.5, s["p"] * 9.3, True),
            Answer("static temperature", "4,750", "°R", 48.0, s["T"] * 3260.0, True)]


def _optimum():
    from bsep_sim.thermochem import cea
    best = max((cea.performance(1.034214e6, 1.95 + 0.01 * i, 40.0, "chao_rossini_1965") for i in range(17)), key=lambda p: p.isp_vac)
    return [Answer("mixture ratio of the highest vacuum Isp", "2.03", "", 0.005, best.of), Answer("vacuum Isp there", "344.7", "s", 0.5, best.isp_vac),
            Answer("chamber temperature", "3,266", "K", 15.0, best.tc)]


def _rao():
    from bsep_sim.geometry import rao
    return [Answer(f"exit Mach number, nozzle {n}", M, "", 0.006, rao.bell(1.23, 1.5, 0.45, eps, L)["mach_e"]) for n, eps, L, M in (("A", 19.36, 8.19, "3.50"), ("B", 4.973, 2.94, "2.60"))]


def _bartz():
    from bsep_sim.heat import bartz
    cp, h_unit = 0.485 * 4186.8, 1055.05585262 / (IN * IN) * 1.8
    g = 1000.0 * 32.2 / 5660.0 * LB / (IN * IN)                      # p_c g / c*, lb/(in2 s)
    h = bartz.h_gas(24.9 * IN, 11.71 * IN, 4.18e-6 * LB / IN, cp, 0.816, g, 1.0, 1.0, 1.222, 0.0) / bartz.sigma(0.0, 1.0, 1.222)
    return [Answer("coefficient before the correction factor σ", "0.0027", "Btu/(in² s °F)", 0.00005, h / h_unit)]


def _ablative():
    from bsep_sim.heat import uncooled
    return [Answer("char depth", "0.828", "in", 0.004, uncooled.char_depth(410.0, 100 * PSI, 5060.0 * R) / IN)]


def _orifice():
    from bsep_sim.injector import plain_orifice, spray
    out = []
    for name, w, rho, area, d, v in (("LOx", 1941.0, 71.38, "32.4", "0.172", "121"), ("fuel", 827.0, 50.45, "16.4", "0.122", "144")):
        o = plain_orifice.size_orifice(1200 * PSI, 1000 * PSI, rho=rho * LB / FT ** 3, mdot=w * LB, n=1400, cd=0.75)
        out += [Answer(f"{name} area", area, "in²", 0.1, o["area_total"] / IN ** 2), Answer(f"{name} hole", d, "in", 0.0005, o["d_hole"] / IN), Answer(f"{name} jet speed", v, "ft/s", 0.5, o["velocity"] / FT)]
    return out + [Answer("momentum ratio", "1.97", "", 0.01, spray.momentum_ratio(1941 * LB, out[2].value * FT, 827 * LB, out[5].value * FT))]


def _swirl():
    from bsep_sim.injector import coax_swirl as cx
    from bsep_sim.injector.swirl import SwirlGeometry
    i, o = (cx.nozzle_state(SwirlGeometry(**g), 998.0, 5e5, model="inviscid") for g in (dict(R_n=1.75e-3, R_in=2.45e-3, r_in=0.74e-3, n=8), dict(R_n=3.75e-3, R_in=3.25e-3, r_in=0.43e-3, n=4)))
    s = cx.sheets(i, o, recess=4.5e-3)
    a = s["angles_full_deg"]
    return [Answer("outer sheet, full angle", "121.4", "°", 0.2, a["outer_exit"], True), Answer("inner sheet, full angle", "57.9", "°", 0.4, a["inner_exit"], True),
            Answer("recess at which the sheets meet inside", "3.6", "mm", 0.03, s["collision_length_mm"]), Answer("recess number at 4.5 mm", "1.25", "", 0.01, s["recess_number"])]


def _bottle():
    from bsep_sim.feed import gas
    o = gas.bottle_for_net(10.65 * LB, 4500 * PSI, 400 * PSI, 500 * R, 560 * R, 1.67, 4.0e-3, 0.182 * LB, 0.02)
    return [Answer("gas temperature at the end", "191", "°R", 1.9, o["T_end"] / R), Answer("smallest bottle", "4.2", "ft³", 0.05, o["V_min"] / FT ** 3),
            Answer("helium with 2 % reserve", "14.45", "lb", 0.15, o["m"] / LB), Answer("bottle volume", "4.82", "ft³", 0.05, o["V"] / FT ** 3)]


def _venturi():
    from bsep_sim.feed import losses
    m = losses.venturi_flow(3 * IN, 0.92, 22.5 * PSI / (1 - (3 / 6) ** 4), 0.0, 71.38 * LB / FT ** 3)
    return [Answer("LOx flow", "180.2", "lb/s", 0.55, m / LB)]


def _valve():
    from bsep_sim.feed import losses as L
    q = 0.5 * 71.38 * LB / FT ** 3 * (101.6 * FT) ** 2
    return [Answer("pressure drop", "24.6", "psi", 0.12, L.valve_K("butterfly") * q / PSI)]


def _chill():
    from bsep_sim.feed import chill
    d, od, pa = 0.625 * IN, 0.75 * IN, 12.0 * PSI
    q, af = chill.Liquid("N2", 75 * PSI + pa, 77.4, 300.0), math.pi / 4 * d * d
    heat = (73.7 - 1.0) * q.warm * q.rho_gas * af + q.rho * af * q.sub                    # 73.7 is the enthalpy ratio printed for this case
    line = chill.Piece("line", d, 200 * FT, 0.0, 0.0158, heat_m=heat)
    return [Answer("time to cool the line", "84.2", "s", 0.84, chill.front([line], q, 50 * af, pa, 60)["time"])]


def _atmosphere():
    from bsep_sim.flight import atmosphere as a
    z = lambda h: 6356766.0 * h / (6356766.0 - h)                     # geometric altitude of a geopotential one
    return [Answer("pressure at 11 km", "226.32", "mbar", 0.02, a.pressure(z(11e3)) / 100), Answer("pressure at 20 km", "54.748", "mbar", 0.005, a.pressure(z(20e3)) / 100),
            Answer("density at 20 km", "0.088035", "kg/m³", 1e-5, a.density(z(20e3)))]


def _life():
    from bsep_sim.structures import life as L
    curve = L.LogLogCurve([10, 100, 4000, 5e5], [0.18, 0.059, 0.01, 0.001])
    r = L.ligament_life(Sy_max=9000 * PSI, Sy_min=9000 * PSI, E=17e6 * PSI, n=0.467, fatigue_curve=curve, ell=0.0664 * IN, two_H=0.035 * IN, w=0.05 * IN, dp=547 * PSI,
                        alpha=9.5e-6 * 1.8, dT_lig=200 / 1.8, nu=0.3, eps_mismatch=9.5e-6 * 780, always_plastic=True)
    return [Answer("thinning in one fire", "0.0001263", "in", 1.3e-6, r.thinning_per_cycle / IN), Answer("thickness at tearing", "0.02194", "in", 5e-5, r.t_cr / IN),
            Answer("fires to tearing", "103", "", 1.0, r.N_instability)]


def _flutter():
    from bsep_sim.flight import flutter
    return [Answer("X of his Eq. 19", "1,250,000", "psi", 0.0375e6, flutter.martin_X(2.0, 0.04))]


EXAMPLES = [
    Example("expansion", "Nozzle", "Expansion of air to Mach 2.5", "ames1953equations", "Table II, page 635",
            "Air expands without loss through a nozzle whose exit is 2.637 times the throat area. What are the Mach number, pressure, temperature and turning angle at the exit?",
            [("area over throat area", "2.637"), ("ratio of specific heats", "1.4")],
            "Find the supersonic Mach number that belongs to the area ratio, then put it into the isentropic relations.",
            r"\frac{A}{A^*} = \frac{1}{M}\left[\frac{2}{\gamma+1}\left(1+\frac{\gamma-1}{2}M^2\right)\right]^{\frac{\gamma+1}{2(\gamma-1)}}, \qquad \frac{T}{T_0} = \frac{1}{1+0.2\,M^2}, \qquad \frac{p}{p_0} = \left(\frac{T}{T_0}\right)^{3.5}",
            "nozzle-moc", _expansion, code="heat.bartz.mach_from_area_ratio"),
    Example("pitot", "Nozzle", "Pressure at a probe in a supersonic jet", "ames1953equations", "Table II, page 635",
            "A probe that faces air at Mach 2.5 has a shock in front of it. What is the static pressure ahead of the shock over the pressure that the probe reads?",
            [("Mach number", "2.5"), ("ratio of specific heats", "1.4")],
            "The probe reads the stagnation pressure behind a normal shock. Put the Mach number into the Rayleigh relation.",
            r"\frac{p_1}{p_{02}} = \left[\frac{2\gamma M^2-(\gamma-1)}{\gamma+1}\right]^{\frac{1}{\gamma-1}}\left[\frac{\gamma+1}{2}M^2\right]^{-\frac{\gamma}{\gamma-1}}",
            "exhaust-loads", _pitot, code="nozzle.exhaust.pitot"),
    Example("deflector", "Nozzle", "Exhaust of a Saturn C-1 engine on its deflector", "evans1963deflector", "Figs. 8 to 10, marked points",
            "The exhaust leaves at Mach 3.12 and strikes a flame deflector at 30 degrees. What are the Mach number, pressure and temperature behind the shock?",
            [("Mach number", "3.12"), ("angle", "30°"), ("ratio of specific heats", "1.2"), ("exit pressure", "9.3 psia"), ("exit temperature", "3,260 °R")],
            "Solve the relation between turn and shock angle for the weaker shock. The part of the flow square to the shock then obeys the normal-shock relations.",
            r"\tan\theta = 2\cot\beta\,\frac{M^2\sin^2\beta-1}{M^2(\gamma+\cos 2\beta)+2}, \qquad \frac{p_2}{p_1} = 1+\frac{2\gamma}{\gamma+1}\left(M^2\sin^2\beta-1\right)",
            "exhaust-loads", _deflector, "The source marks these points on charts, and the bands of 1 to 3 % are how well they can be read.", "nozzle.exhaust.oblique_shock"),
    Example("mixture", "Combustion", "Best mixture ratio of LOx and IPA", "burkhardt2004evaluation", "Table 8",
            "At which mixture ratio does LOx with isopropyl alcohol give the highest vacuum specific impulse?",
            [("chamber pressure", "10.34 bar"), ("area ratio", "40"), ("enthalpy of formation of IPA", "−317 kJ/mol")],
            "There is no hand calculation for chemical equilibrium. Run the equilibrium code over the mixture ratio and take the highest value.",
            r"I_{sp} = \frac{u_e}{g_0} + \frac{p_e A_e}{\dot m g_0}",
            "thermochem-cea", _optimum, "The source used an earlier version of CEA.", "thermochem.cea.performance"),
    Example("bell", "Nozzle", "Rao's two bell nozzles", "rao1958exhaust", "Nozzles A and B, with their tables",
            "Two nozzles of least length for their thrust are given by area ratio and length. What exit Mach number do they reach at the lip?",
            [("ratio of specific heats", "1.23"), ("throat arcs", "1.5 and 0.45 throat radii"), ("nozzle A", "area ratio 19.36, length 8.19 throat radii"), ("nozzle B", "area ratio 4.973, length 2.94 throat radii")],
            "Follow the characteristics from the throat, and pick the control surface on which Rao's condition holds and the mass flow closes.",
            r"\frac{W\cos(\theta-\alpha)}{\cos\alpha} = \text{const}, \qquad y\,\rho\,W^2\sin^2\theta\tan\alpha = \text{const}",
            "nozzle-moc", _rao, "Rao chose the Mach number and found the shape. Here the shape is given and the Mach number has to come out.", "geometry.rao.bell"),
    Example("bartz", "Cooling", "Heat transfer coefficient at a throat", "huzel1967design", "Sample calculation 4-3, engine A-1",
            "What is the gas-side coefficient at the throat of a LOx and RP-1 engine of 24.9 in throat diameter, before the correction for the wall temperature?",
            [("chamber pressure", "1,000 psia"), ("c*", "5,660 ft/s"), ("throat diameter", "24.9 in"), ("radius of the throat wall", "11.71 in"), ("viscosity", "4.18 × 10⁻⁶ lb/(in s)"), ("heat capacity", "0.485 Btu/(lb °F)"), ("Prandtl number", "0.816")],
            "Work out the four factors of the Bartz equation, which the source prints as 0.01366, 0.046, 4.02 and 1.078, and multiply them.",
            r"h_g = \frac{0.026}{D_t^{0.2}}\left(\frac{\mu^{0.2}c_p}{Pr^{0.6}}\right)\left(\frac{p_c\,g}{c^*}\right)^{0.8}\left(\frac{D_t}{R}\right)^{0.1}\sigma",
            "heat-gas-side", _bartz, "The source prints two figures, so the band is half of the last one.", "heat.bartz.h_gas"),
    Example("ablative", "Cooling", "Char depth of an ablative chamber", "huzel1967design", "Sample calculation 4-6",
            "How deep does the char reach in a silica phenolic wall after 410 s?",
            [("time", "410 s"), ("chamber pressure", "100 psia"), ("gas temperature", "5,060 °R")],
            "The depth grows with the square root of time. Put the constants of the material into the equation of the source.",
            r"a = c\left[\frac{2kt}{R_r R_v C_p \rho}\ln\left(1+\frac{R_r R_v C_p (T_{aw}-T_d)}{L_p}\right)\right]^{0.5}\left(\frac{p}{100}\right)^{0.4}",
            "heat-uncooled", _ablative, "The printed steps give 0.825 in, and the printed answer is 0.828 in.", "heat.uncooled.char_depth"),
    Example("impinging", "Injector", "Holes of a large impinging injector", "huzel1967design", "Sample calculation 4-8, engine A-1",
            "1,400 holes for LOx and 1,400 for fuel share the flow at a pressure drop of 200 psi. How large are they, how fast are the jets and what is their momentum ratio?",
            [("LOx", "1,941 lb/s at 71.38 lb/ft³"), ("fuel", "827 lb/s at 50.45 lb/ft³"), ("pressure drop", "200 psi"), ("discharge coefficient", "0.75")],
            "The flow equation gives the area. Divide it by the number of holes. The speed is flow over density and area.",
            r"A = \frac{\dot m}{C_d\sqrt{2\rho\,\Delta p}}, \qquad V = \frac{\dot m}{\rho A}, \qquad R_m = \frac{\dot m_o V_o}{\dot m_f V_f}",
            "injector-orifice", _orifice, code="injector.plain_orifice.size_orifice"),
    Example("swirl", "Injector", "Sheets of a coaxial swirl element", "yoon2018swirl", "Element 1, lines of Fig. 7a and the recess in the text",
            "Two swirl nozzles sit one inside the other. How wide are the two cones, and how far back must the inner one sit for the sheets to meet inside?",
            [("inner nozzle", "radius 1.75 mm, 8 inlets of 0.74 mm radius at 2.45 mm"), ("outer nozzle", "radius 3.75 mm, 4 inlets of 0.43 mm radius at 3.25 mm"), ("fluid", "water")],
            "The geometry gives the characteristic A of each nozzle, A gives the filled share of the nozzle, and that gives the angle at the exit.",
            r"A = \frac{R_{in}R_n}{n\,r_{in}^2}, \qquad \tan\alpha_e = \frac{\sqrt 2\,A\,\varphi_e}{\sqrt{2-\varphi_e}}, \qquad \varphi_e = \frac{\varphi}{\sqrt{3-2\varphi}}",
            "injector-coax-swirl", _swirl, "The two angles are read from lines in the figure, where half a point of the drawing is 0.18° and 0.42°. The recess values are printed.", "injector.coax_swirl.sheets"),
    Example("bottle", "Feed", "Helium bottle for a tank", "huzel1967design", "Sample calculation 5-2, case b",
            "How much helium must be stored at 4,500 psia to push 10.65 lb of it into the tanks and lines and end at 400 psia?",
            [("helium needed", "10.65 lb, and 0.182 lb left in the lines"), ("pressure", "4,500 to 400 psia"), ("temperature at the start", "500 °R, up to 560 °R"), ("expansion", "without heat from outside, exponent 1.67"), ("reserve", "2 %")],
            "The gas left in the bottle cools as it expands. A mass balance between start and end gives the volume.",
            r"T_2 = T_1\left(\frac{p_2}{p_1}\right)^{\frac{n-1}{n}}, \qquad \frac{p_1V}{RT_1} - \frac{p_2V}{RT_2} = m",
            "feed-system", _bottle, "The source rounds every step, so the bands are chosen as 1 % of the answer.", code="feed.gas.bottle_for_net"),
    Example("venturi", "Feed", "LOx through a venturi", "huzel1967design", "Sample calculation 7-1",
            "A venturi narrows from 6 in to 3 in. It shows 22.5 psi between inlet and throat. How much LOx flows?",
            [("diameters", "6 in and 3 in"), ("pressure difference", "22.5 psi"), ("flow coefficient", "0.92"), ("density", "71.38 lb/ft³")],
            "Bernoulli between inlet and throat, with the speed at the inlet taken from continuity.",
            r"\dot m = C\,A_2\sqrt{\frac{2\rho\,\Delta p}{1-(d_2/d_1)^4}}",
            "feed-system", _venturi, "The band is chosen as 0.3 % of the answer, for the rounded steps of the source.", code="feed.losses.venturi_flow"),
    Example("valve", "Feed", "LOx through a butterfly valve", "huzel1967design", "Sample calculation 7-2",
            "LOx passes an open butterfly valve at 101.6 ft/s. How much pressure is lost?",
            [("speed", "101.6 ft/s"), ("density", "71.38 lb/ft³"), ("loss coefficient", "0.31, fully open")],
            "The loss is a share of the dynamic pressure.", r"\Delta p = K\,\frac{\rho V^2}{2}", "feed-system", _valve, "The band is chosen as 0.5 % of the answer, for the rounded steps of the source.", code="feed.losses.valve_K"),
    Example("chill", "Feed", "Cooling down a nitrogen line", "steward1967cooldown", "The worked example, 200 ft line",
            "Liquid nitrogen at 75 psig enters a warm copper line of 200 ft. After how long does liquid leave the end?",
            [("line", "0.625 in inside, 0.75 in outside, 200 ft"), ("friction factor", "0.0158"), ("driving pressure", "75 psig"), ("wall at the start", "300 K"), ("heat of the wall over heat that warms the gas", "73.7")],
            "A cold front moves along the line. The heat of the wall behind it makes the gas that has to leave ahead of it, and friction limits how fast.",
            r"\frac{dt}{dx} = \frac{m' + \rho_g A}{\dot m_{gas}(x)}, \qquad m' = \frac{Q'_{wall} - \rho_l A\,\Delta h_{sub}}{\Delta h_{warm}}",
            "sequence", _chill, "The ambient pressure is taken as 12 psia for the altitude of the laboratory. The source gives gauge pressures. The band is chosen as 1 % of the answer.", "feed.chill.front"),
    Example("atmosphere", "Vehicle", "Standard atmosphere at 11 and 20 km", "coesa1976standard", "Table I, geopotential altitude",
            "What are the pressure and density of the air at 11 km and 20 km?",
            [("pressure at sea level", "1,013.25 mbar"), ("temperature at sea level", "288.15 K"), ("lapse", "−6.5 K/km up to 11 km, then constant to 20 km")],
            "Integrate the hydrostatic equation through the layer with falling temperature, then through the one with constant temperature.",
            r"\frac{p_{11}}{p_0} = \left(\frac{T_{11}}{T_0}\right)^{\frac{g_0}{R L}}, \qquad \frac{p_{20}}{p_{11}} = \exp\left(-\frac{g_0\,\Delta h}{R\,T_{11}}\right)",
            "flight", _atmosphere, code="flight.atmosphere.pressure"),
    Example("liner", "Structure", "Life of a copper chamber liner", "porowski1981development", "Appendix A, example I",
            "The liner of a copper chamber bulges and thins a little in every fire. After how many fires does it tear?",
            [("channel", "0.0664 in wide"), ("liner", "0.035 in thick"), ("rib", "0.05 in"), ("pressure across the liner", "547 psi"), ("temperature drop in the liner", "200 °F"), ("yield strength", "9,000 psi")],
            "Work out the bulge of one cycle from the plastic strain. The liner tears when it has thinned to the critical thickness.",
            r"N = \frac{2H - t_{cr}}{\Delta t}", "structures-chamber", _life, "The bands of the thinning and of the number of fires are chosen as 1 % of the answer.", code="structures.life.ligament_life"),
    Example("fin", "Vehicle", "Flutter of a fin", "martin1958flutter", "The worked example on page 6",
            "What is the stiffness term X of a fin of aspect ratio 2 and 4 % thickness?",
            [("aspect ratio of one panel", "2"), ("thickness over chord", "0.04")],
            "Put both numbers into Eq. 19 of the source.", r"X = \frac{39.3\,A^3}{(t/c)^3\,(A+2)}", "flight", _flutter,
            "The source gives about 1.25 million psi for this example, and the band is chosen as 3 % of it.", "flight.flutter.martin_X"),
]


def run_all() -> list:
    return [e.run() for e in EXAMPLES]


def get(id_: str) -> Example:
    for e in EXAMPLES:
        if e.id == id_:
            return e.run()
    raise ValueError(f"no example called {id_!r}. There are: {', '.join(e.id for e in EXAMPLES)}")


def to_dict(e: Example) -> dict:
    return dict(id=e.id, topic=e.topic, title=e.title, source=e.source, where=e.where, question=e.question, given=[dict(name=n, value=v) for n, v in e.given], by_hand=e.by_hand,
                model=e.model, note=e.note, code=e.code, ok=e.ok, answers=[dict(name=a.name, printed=a.text, read=a.read, shown=a.shown, value=float(a.value), unit=a.unit, band=a.band, ok=a.ok) for a in e.answers])


# --- wiki page and command line ---------------------------------------------------------------------------------------------------------

MARK = "<!-- examples: written by python -m bsep_sim.validation.examples docs -->"


def by_origin(answers) -> list:
    """[(heading, answers)]: the printed answers and those read from a chart, apart."""
    return [(h, g) for h, g in (("Printed", [a for a in answers if not a.read]), ("Read from the figure", [a for a in answers if a.read])) if g]


def markdown() -> str:
    """The examples as the wiki page shows them, grouped by topic."""
    L, topic = [], None
    for e in sorted(run_all(), key=lambda e: TOPICS.index(e.topic)):
        if e.topic != topic:
            topic = e.topic
            L += [f"## {topic}", ""]
        L += [f'<a id="{e.id}"></a>', f"### {e.title}", "", e.question, "", "| Given | |", "|---|---|"] + [f"| {n} | {v} |" for n, v in e.given]
        L += ["", e.by_hand, "", "\\[", e.tex, "\\]"]
        for head, group in by_origin(e.answers):
            L += ["", f"| Answer | {head} | BSEP-Sim | Band |", "|---|---:|---:|---:|"]
            for a in group:
                u = f" {a.unit}" if a.unit and a.unit != "°" else a.unit
                L.append(f"| {a.name} | {a.text}{u} | {a.shown}{u} | ±{a.band:g} |".replace("e-05", " × 10⁻⁵").replace("e-06", " × 10⁻⁶"))
        L += ["", f"Source: [@{e.source}], {e.where}. {e.note}".rstrip(), "", f"Run it with `bsep examples {e.id}`. The [model page]({e.model}.md) has the full method.", ""]
    return "\n".join(L)


def text(e: Example) -> str:
    w = max(len(n) for n, _ in e.given)
    out = [f"{e.title} ({e.id})", "", e.question, ""] + [f"  {n:<{w}}  {v}" for n, v in e.given] + ["", f"By hand: {e.by_hand}"]
    for head, group in by_origin(e.answers):
        out += ["", f"  {'answer':<44}{head.lower():>20}{'BSEP-Sim':>14}{'band':>12}  unit"]
        out += [f"  {a.name:<44}{a.text:>20}{a.shown:>14}{a.band:>12g}  {a.unit:<16}{'agrees' if a.ok else 'DOES NOT AGREE'}" for a in group]
    return "\n".join(out + ["", f"Source: {source_text(e.source)}", f"  {e.where}. {e.note}".rstrip(), f"Function: bsep_sim.{e.code}, wiki page models/{e.model}"])


SOURCES = {
    "ames1953equations": "Ames Research Staff, Equations, Tables, and Charts for Compressible Flow, NACA Report 1135, 1953",
    "evans1963deflector": "Evans and Sparks, Launch Deflector Design Criteria, NASA TN D-1275, 1963",
    "burkhardt2004evaluation": "Burkhardt and others, Evaluation of Green Propellants for Space Applications, DLR SART TN-003/2004, 2004",
    "rao1958exhaust": "Rao, Exhaust Nozzle Contour for Optimum Thrust, Jet Propulsion 28(6), 1958",
    "huzel1967design": "Huzel and Huang, Design of Liquid Propellant Rocket Engines, NASA SP-125, 1967",
    "yoon2018swirl": "Yoon and Ahn, Spray Angles of Bi-Swirl Coaxial Injectors, Journal of Applied Fluid Mechanics 11(5), 2018",
    "steward1967cooldown": "Steward, Smith and Brennan, Cooldown Time for Simple Cryogenic Pipelines, NASA CR-91256, 1967",
    "coesa1976standard": "U.S. Standard Atmosphere, 1976, NASA TM-X-74335",
    "porowski1981development": "Porowski and others, Development of a Simplified Procedure for Rocket Engine Thrust Chamber Life Prediction, NASA CR-165585, 1981",
    "martin1958flutter": "Martin, Summary of Flutter Experiences, NACA TN 4197, 1958",
}
TOPICS = ["Combustion", "Nozzle", "Cooling", "Structure", "Injector", "Feed", "Vehicle"]


def source_text(key: str) -> str:
    return SOURCES[key]


def write_docs(path) -> None:
    t = path.read_text(encoding="utf-8")
    head, tail = t.split(MARK)[0], t.split(MARK)[2]
    path.write_text(f"{head}{MARK}\n\n{markdown()}\n{MARK}{tail}", encoding="utf-8")


def main(argv=None) -> int:
    import argparse
    import sys
    from pathlib import Path
    ap = argparse.ArgumentParser(prog="bsep examples", description="worked examples from books and reports, with the printed answer beside the program's own")
    ap.add_argument("id", nargs="?", help="one example, in full. Left out, all are listed")
    ap.add_argument("--csv", help="write every answer to this file")
    a = ap.parse_args(argv)
    if a.id == "docs":
        write_docs(Path(__file__).resolve().parents[2] / "docs/models/worked-examples.md")
        return 0
    try:
        todo = [get(a.id)] if a.id else run_all()
    except ValueError as e:
        print(f"bsep examples: {e}", file=sys.stderr)
        return 2
    if a.csv:
        import csv
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["id", "topic", "answer", "printed", "read_from_a_figure", "value", "band", "unit", "agrees", "source", "where"])
            w.writerows([e.id, e.topic, x.name, x.printed, x.read, f"{x.value:.8g}", x.band, x.unit, x.ok, SOURCES[e.source], e.where] for e in todo for x in e.answers)
    if a.id:
        print(text(todo[0]))
    else:
        for e in todo:
            print(f"{e.id:<12}{e.topic:<12}{e.title:<52}{'agrees' if e.ok else 'DOES NOT AGREE'}")
        print(f"\n{sum(e.ok for e in todo)} of {len(todo)} agree with the printed answers. bsep examples ID shows one in full.")
    return 0 if all(e.ok for e in todo) else 1


if __name__ == "__main__":
    raise SystemExit(main())
