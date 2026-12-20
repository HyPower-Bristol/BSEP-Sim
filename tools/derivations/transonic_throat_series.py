# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent symbolic derivation of the transonic throat series (Hall 1962; Kliegel and Levine 1969).

Run:  ~/.venvs/bsep-sim/bin/python -I tools/derivations/transonic_throat_series.py <out.pkl>   (about 4 min)

Nothing in the derivation reads a printed coefficient. Printed coefficients appear only
in the comparison section (PRINTED dict, near the end).

Governing equations (Hall 1962 Eqs 4-5, PDF p6 = printed p491; velocities over a*, lengths over
throat half-height (2D) or radius (axisymmetric)):
    du/dy = dv/dx                                    (irrotational)
    (a^2-u^2) u_x - 2uv u_y + (a^2-v^2) v_y + om a^2 v/y = 0     (om = 0 planar, 1 axisymmetric)
    a^2 = (g+1)/2 - (g-1)/2 (u^2+v^2)               (a* = 1)
Stretching (Hall Eq 12, p492): x = [(g+1)/((1+om) R)]^(1/2) z, u = 1+U, v = S V,
    U = sum u_n e^n, V = sum v_n e^n, e = 1/R, S^2 = (g+1) e/(1+om)  (Eqs 13-14).
Wall (Hall Eq 3, p490, circular arc sigma=1; exact circle used here, h(0)=1, radius R about y=1+R):
    boundary condition v = u dh/dx at y = h(x) (Eq 10, p492), Taylor-expanded about y=1 (p493).
Hall's solution class (p494 footnote and sec 3(a)): v odd and u even in y (nozzle symmetric about
the axis, regular there), u_n a polynomial in z of degree <= n ("higher powers of z would have to be
identically zero to satisfy the boundary condition"); the first-order root B1 > 0 (du/dz > 0, p494).
Here the z-degree is allowed to be n+1 and the code shows the extra terms vanish.
Mass flow (Hall Eq 91, p508, with the factor 2 that the print omits): W/W* = 2 int_0^1 rho u/(rho* a*) y dy
at z = 0 (omega=1); W/W* = int_0^1 rho u/(rho* a*) dy (omega=0).
"""
import sys
import sympy as sp
from sympy import Rational as Q

y, z, p, g = sp.symbols('y z p gamma')
NMAX = 3          # velocity orders u1..u3, v1..v3
PTOP = 4          # series truncation in p for residual / flux (e^4)


def tr(expr, N):
    """truncate polynomial-in-p expression at p^N"""
    expr = sp.expand(expr)
    return sum(expr.coeff(p, k) * p**k for k in range(N + 1))


def eps_series(eps_of_p, N=6):
    return sp.series(eps_of_p, p, 0, N + 1).removeO()


def wall_height(om, eps_of_p, N=6):
    """h-1 and (1+...)-factor of exact circular wall, as series in p. e=1/R=eps_of_p, x^2 = S^2 z^2."""
    e = eps_series(eps_of_p, N)
    S2 = (g + 1) * p / (1 + om)
    x2 = S2 * z**2
    # h-1 = R(1 - sqrt(1 - x^2/R^2)),  dh/dx = (x/R)/sqrt(1 - x^2/R^2); here x^2/R^2 = e^2 S^2 z^2
    t = sp.symbols('t')
    h1 = sp.series((1 - sp.sqrt(1 - t)) , t, 0, 4).removeO()      # (1-sqrt(1-t)) in t = e^2 x^2
    hm1 = tr(sp.expand(h1.subs(t, e**2 * x2) / e), N) if False else None
    # do division by e analytically: (1 - sqrt(1-t))/e with t = e^2 x2  ->  e*x2*(1/2 + t/8 + t^2/16 + 5 t^3/128)
    tt = e**2 * x2
    hm1 = tr(e * x2 * (Q(1, 2) + tt / 8 + tt**2 / 16 + 5 * tt**3 / 128), N)
    # dh/dx / (x) = (e)/sqrt(1-tt);  v-BC: V(h) = (1+U(h)) * e * z * (1-tt)^(-1/2)
    slope = tr(e * z * (1 + tt / 2 + 3 * tt**2 / 8 + 5 * tt**3 / 16), N)
    return hm1, slope


def build_fields(us, vs):
    U = sum(us[i] * p**(i + 1) for i in range(len(us)))
    V = sum(vs[i] * p**(i + 1) for i in range(len(vs)))
    return U, V


def pde_series(U, V, om, N):
    """PDE multiplied by S (see module docstring), as series in p to p^N."""
    S2 = (g + 1) * p / (1 + om)
    U = sp.expand(U); V = sp.expand(V)
    u = 1 + U
    Uz, Uy, Vy = sp.diff(U, z), sp.diff(U, y), sp.diff(V, y)
    SV2 = tr(S2 * V**2, N)
    a2 = 1 - (g - 1) * (U + tr(U**2, N) / 2 + SV2 / 2)
    a2 = tr(a2, N)
    a2mu2 = tr(a2 - u**2, N)
    t1 = tr(a2mu2 * Uz, N)
    t2 = tr(-2 * u * S2 * V * Uy, N)
    t3 = tr(S2 * (a2 - SV2) * Vy, N)
    t4 = tr(om * S2 * a2 * sp.expand(sp.cancel(V / y)), N) if om else 0
    return tr(t1 + t2 + t3 + t4, N)


def bc_series(V, U, om, eps_of_p, N):
    hm1, slope = wall_height(om, eps_of_p, N + 2)
    Vh = V.subs(y, 1) + sp.diff(V, y).subs(y, 1) * hm1 + sp.diff(V, y, 2).subs(y, 1) * hm1**2 / 2
    Uh = U.subs(y, 1) + sp.diff(U, y).subs(y, 1) * hm1
    return tr(Vh - (1 + Uh) * slope, N)


def solve_flow(om, eps_of_p, verbose=True, nmax=NMAX, zextra=1):
    us, vs = [], []
    info = {}
    for n in range(1, nmax + 1):
        cu = {(j, k): sp.Symbol(f'c_{n}_{j}_{k}') for j in range(n + 1 + (zextra if n > 1 else 0)) for k in range(2 * n + 1)}
        cv = {(j, k): sp.Symbol(f'd_{n}_{j}_{k}') for j in range(n + 1 + (zextra if n > 1 else 0)) for k in range(2 * n + 1)}
        un = sum(c * z**j * y**(2 * k) for (j, k), c in cu.items())
        vn = sum(c * z**j * y**(2 * k + 1) for (j, k), c in cv.items())
        U, V = build_fields(us + [un], vs + [vn])
        eqs = []
        # irrotation at order n: v_n,z = u_n,y
        eqs += sp.Poly(sp.expand(sp.diff(vn, z) - sp.diff(un, y)), y, z).coeffs()
        # PDE at p^(n+1)
        # PDE coefficient built with opaque functions for the order-n unknowns (keeps expansion small),
        # then the polynomials are substituted
        Fn, Gn = sp.Function('F')(y, z), sp.Function('G')(y, z)
        Uf, Vf = build_fields(us + [Fn], vs + [Gn])
        pde = pde_series(Uf, Vf, om, n + 1).coeff(p, n + 1)
        pde = pde.subs({Fn: un, Gn: vn}).doit()
        eqs += sp.Poly(sp.expand(pde), y, z).coeffs()
        # wall BC at p^n
        bc = bc_series(V, U, om, eps_of_p, n).coeff(p, n)
        eqs += sp.Poly(sp.expand(bc), z).coeffs()
        unknowns = list(cu.values()) + list(cv.values())
        if n == 1:
            # first order is quadratic (u1 u1_z); Hall sec 5(a): B1^2 = 1, positive root so du/dz > 0
            sols = sp.solve(eqs, unknowns, dict=True)
            sols = [s_ for s_ in sols if sp.simplify(sp.diff(un.subs(s_), z)) .subs({y: 0, z: 0}) > 0]
            assert len(sols) == 1, f'order 1: {len(sols)} admissible branches'
            sub = sols[0]
            sol = [sub.get(u_, u_) for u_ in unknowns]
        else:
            sol = sp.linsolve(eqs, unknowns)
            assert len(sol) == 1, f'order {n}: no/multiple solution sets'
            sol = list(sol)[0]
            sub = dict(zip(unknowns, sol))
        free = set().union(*[sp.sympify(s).free_symbols for s in sol]) - {g}
        if free:
            info[n] = ('FREE PARAMETERS', sorted(map(str, free)))
        else:
            info[n] = ('unique', None)
        un_s = sp.expand(un.subs(sub)); vn_s = sp.expand(vn.subs(sub))
        # report extra-z-degree terms (must be zero)
        extra_u = sp.Poly(un_s, z).degree() if un_s != 0 else -1
        info[n] = info[n] + (f'deg_z(u_n)={extra_u} (Hall: {n})',)
        us.append(sp.factor_terms(un_s)); vs.append(sp.factor_terms(vn_s))
        if verbose:
            print(f'  order {n}: {info[n]}', flush=True)
    return us, vs, info


def flux_deficit(us, vs, om, N=PTOP):
    U, V = build_fields(us, vs)
    U = tr(U, N); V = tr(V, N)
    U0 = U.subs(z, 0); V0 = V.subs(z, 0)
    S2 = (g + 1) * p / (1 + om)
    w = tr(U0 + (tr(U0**2, N) + tr(S2 * V0**2, N)) / 2, N)
    t = (g - 1) * w
    k = 1 / (g - 1)
    rho = 1 - k * t + k * (k - 1) / 2 * tr(t**2, N) - k * (k - 1) * (k - 2) / 6 * tr(t**3, N) \
        + k * (k - 1) * (k - 2) * (k - 3) / 24 * tr(t**4, N)
    integrand = tr((1 + U0) * rho, N)
    wgt = 2 * y if om else 1
    W = sp.integrate(sp.expand(integrand * wgt), (y, 0, 1))
    D = sp.expand(1 - W)
    return [sp.factor(sp.simplify(D.coeff(p, k))) for k in range(0, N + 1)]


def residual_report(us, vs, om, eps_of_p, N=PTOP):
    U, V = build_fields(us, vs)
    out = {}
    irr = sp.expand(sp.diff(V, z) - sp.diff(U, y))
    out['irrotation V_z-U_y through p^3'] = sp.simplify(sum(irr.coeff(p, k) for k in range(1, NMAX + 1)))
    pde = pde_series(U, V, om, N)
    for k in range(1, N + 1):
        out[f'PDE coeff p^{k}'] = sp.simplify(pde.coeff(p, k))
    bc = bc_series(V, U, om, eps_of_p, N)
    for k in range(1, N + 1):
        out[f'wall BC coeff p^{k}'] = sp.simplify(bc.coeff(p, k))
    return out


def speed_angle(us, vs, om):
    """Hall's q (Eq 83) and theta (Eq 84) series from components: q = |(1+U, S V)|, theta = atan(S V/(1+U))."""
    U, V = build_fields(us, vs)
    N = NMAX
    S2 = (g + 1) * p / (1 + om)
    q2 = tr((1 + U)**2 + S2 * V**2, N)
    d = q2 - 1
    q = tr(1 + d / 2 - tr(d**2, N) / 8 + tr(d**3, N) / 16, N)
    # theta/S = V/(1+U) - S2 V^3/(3(1+U)^3) + ...
    inv = tr(1 - U + tr(U**2, N) - tr(U**3, N), N)
    inv3 = tr(1 - 3 * U + 6 * tr(U**2, N), N)
    Th = tr(V * inv - S2 * V**3 * inv3 / 3, N)
    qs = [sp.expand(q.coeff(p, k)) for k in (1, 2, 3)]
    ths = [sp.expand(Th.coeff(p, k)) for k in (1, 2, 3)]
    return qs, ths


def deficit_coeffs_to_bracket(D):
    """D = list of coefficients of p^0..p^4 -> (g+1)-factored bracket coefficients [c2, c3, c4]/(g+1)."""
    return [sp.factor(sp.simplify(D[k] / (g + 1))) for k in (2, 3, 4)]


def reexpand_in_delta(Dbr_eps):
    """deficit (g+1) sum_k c_k e^k with e = d/(1-d) -> (g+1) sum_k c'_k d^k through d^4."""
    d = sp.Symbol('d')
    e = d / (1 - d)
    ex = sum(Dbr_eps[i] * e**(i + 2) for i in range(3))
    ser = sp.series(ex, d, 0, 5).removeO()
    return [sp.factor(sp.simplify(ser.coeff(d, k))) for k in (2, 3, 4)]


def pretty_poly_g(c):
    """c as rational polynomial in g: returns (common denominator, numerator poly)"""
    c = sp.together(sp.simplify(c))
    n, dn = sp.fraction(c)
    return sp.expand(n), dn


# --------------------------------------------------------------------------------------------
if __name__ == '__main__':
    results = {}
    cases = [('axisym_R', 1, p), ('axisym_toroidal', 1, p / (1 - p)), ('planar_R', 0, p)]
    sols = {}
    for name, om, eps_of_p in cases:
        print(f'=== {name} (omega={om}) ===', flush=True)
        us, vs, info = solve_flow(om, eps_of_p)
        sols[name] = (us, vs)
        for i in range(NMAX):
            print(f'  u{i+1} =', us[i]); print(f'  v{i+1} =', vs[i])
        res = residual_report(us, vs, om, eps_of_p)
        for k, v in res.items():
            print('  residual', k, '=', v)
        D = flux_deficit(us, vs, om)
        print('  deficit series (coeff of p^k):', D)
        br = deficit_coeffs_to_bracket(D)
        print('  bracket [c2,c3,c4] (deficit = (g+1) sum c_k p^k):')
        for k, b in zip((2, 3, 4), br):
            print(f'     c{k} =', b, ' | num/den:', pretty_poly_g(b))
        results[name] = dict(us=us, vs=vs, D=D, br=br)
        if om == 1 and name == 'axisym_R':
            qs, ths = speed_angle(us, vs, om)
            results[name]['qs'] = qs; results[name]['ths'] = ths
            for i in range(3):
                print(f'  q{i+1} =', sp.collect(qs[i], z)); print(f'  theta{i+1} =', sp.collect(ths[i], z))
    # re-expansion of the R-series in delta vs direct delta solve
    print('=== re-expansion of derived 1/R series in d = 1/(1+R) ===')
    re = reexpand_in_delta(results['axisym_R']['br'])
    for k, b in zip((2, 3, 4), re):
        print(f'   c{k}(re-expanded) =', b)
    direct = results['axisym_toroidal']['br']
    print('   difference direct-delta-solve minus re-expansion:', [sp.simplify(a - b) for a, b in zip(direct, re)])
    import pickle
    out = sys.argv[1] if len(sys.argv) > 1 else 'derivation.pkl'
    with open(out, 'wb') as f:
        pickle.dump({k: {kk: vv for kk, vv in v.items()} for k, v in results.items()}, f)
