# NACA TN 4197 (NTRS 19930085030): fin/wing flutter screening criterion

**Reference.** D. J. Martin, *Summary of Flutter Experiences as a Guide to the Preliminary Design of Lifting Surfaces on Missiles*, NACA Technical Note 4197, Langley Aeronautical Laboratory, February 1958 (supersedes declassified NACA RM L51J30, 1951). Library copy `data/literature/flight/NACA-TN-4197.pdf` (23 PDF pages; the page images are of a typewritten report; printed page = PDF page minus 2; PDF 2 is OCR of a blank/cover page). Download had a 436-byte non-PDF prefix, stripped (see SOURCES.md).

**Scope extracted.** Text; appendix derivation Eqs (1)-(19); Figs 3 and 4 (digitised/computed); Figs 1, 2, 5-8 read for content only (stall-flutter chart Fig. 7 and pitch-bending Fig. 8 not digitised). Checked against page images: yes (PDF 13-17, 21).

## What it is
A group of "crude criteria" (summary, PDF 3) giving the probability that bending-torsion flutter occurs, by comparing a design with wings that did or did not flutter in wind tunnels and rocket or bomb-drop tests (Fig. 3). It is not a flutter-speed equation. The source states: "many of the details of the flutter picture have been omitted"; "any simple criterion should not be considered as perfectly general" (printed p. 2); the data include missiles whose instrumentation "could not definitely indicate" flutter versus other failure (printed p. 6); margins of safety are not established for the stall-flutter criterion (printed p. 9).

## Nomenclature
$A$ exposed single-panel aspect ratio (not the full-span aspect ratio), $\lambda$ taper ratio $c_t/c_r$, $t/c$ streamwise thickness ratio, $G_E$ effective shear modulus of an equivalent solid section, $p/p_0$ static pressure ratio to sea level, $a$ speed of sound, $\omega_\alpha$ torsional frequency, $b$ semichord, $\kappa$ relative-density parameter, $L$ panel span, $V_f$ flutter speed, $\epsilon$ distance of section c.g. behind the quarter chord (fraction of chord).

## Derivation (Appendix, printed pp. 11-15)
Starting from the Theodorsen-Garrick empirical form for heavy high-aspect-ratio wings with low bending-to-torsion frequency ratio, evaluated at the 0.75 span station:

$$\frac{V_f}{b\omega_\alpha}=\sqrt{\frac{r_\alpha^2}{\kappa}\frac{1/2}{\frac12+a+x_\alpha}}\ (1),\qquad V_f^2=\frac{c^2\omega_\alpha^2r_\alpha^2}{16\kappa\epsilon}\ (2),\qquad \frac{V_f^2}{a^2}=\frac{c_{0.75}^2\omega_\alpha^2r_\alpha^2}{16\kappa\epsilon a^2}\ (3)$$

$r_\alpha^2=I/(mb^2)=4I/(mc^2)$ (4), $\kappa=\pi\rho b^2/m=\pi\rho c^2/(4m)$ (5), uniform-beam torsional frequency $\omega_\alpha=\frac{\pi}{2L}\sqrt{JG/I}$ (6), taper correction (Coleman, ref. 11) $(\omega_\alpha)_{tapered}=(\omega_\alpha)_{untapered}f_1(\lambda)$ (7), $f_1\approx1+1.87(1-\lambda)^{1.6}$ (8); then

$$\frac{V_f^2}{a^2}=\frac{\pi c_{0.75}^2f_1^2JG}{4\epsilon\rho c^4L^2a^2}\ (9),\quad J\approx\frac{ct^3}{6}\ (10),\quad (JG)_{meas}=J_SG_E\ (11),\quad G_E=\frac{6(JG)}{ct^3}\ (12)$$

$c_{0.75}=c_{0.50}f_2(\lambda)$ (13), $f_2=\frac{1+3\lambda}{2(1+\lambda)}$ (14); for constant thickness ratio

$$\left(\frac{V_f}{a}\right)^2=\frac{\pi(t/c)^3G_Ef_1^2f_2^2}{24\epsilon\rho\mathcal A^2a^2}\ (15)$$

Aspect-ratio correction of the form $A/(A+n)$ with $n=1,2,3$ tried; $n=2$ "gave the more consistent results" (ref. 12 suggested 2, ref. 13 used it), giving (16) $(V_f/a)^2=G_E\big/\left[\frac{24\epsilon}{\pi}\rho a^2\frac{A^3}{(t/c)^3(A+2)}\frac1{f_1^2f_2^2}\right]$. Empirical simplification $1/(f_1^2f_2^2)\approx(\lambda+1)/2$ ("closely approximated"); gas law $\rho a^2=\gamma p=\gamma p_0(p/p_0)$ (17), $\gamma=1.4$, air only; $\epsilon=0.25$ assumed (c.g. at mid-chord), "for sections with the center of gravity far from the 50-percent-chord position a correction may be required". Result:

$$\boxed{\left(\frac{V_f}{a}\right)^2=\frac{G_E}{\dfrac{39.3\,A^3}{(t/c)^3(A+2)}\ \dfrac{\lambda+1}{2}\ \dfrac p{p_0}}}\ (18),\qquad X=\frac{39.3A^3}{(t/c)^3(A+2)}\ (19)$$

$X$ in psi (units follow $G_E$ in psi). The criterion is a plot with no threshold: the ordinate of Fig. 3 is $\frac p{p_0}\frac{\lambda+1}{2}X$ against $G_E$; "if a critical value of $(V_f/a)^2$ exists" a separation of safe and unsafe wings should appear (printed p. 14). The source never states a numerical critical value or margin.

## Figures
- Fig. 4 ($X$ vs panel aspect ratio for 1, 2, 3, 4, 5/6, 8, 10 percent thickness): computed from Eq. (19), `data/extracted/flight/Martin1958_TN4197_eq19_X_computed.csv`; the text's worked example (A=2, t/c=4 percent gives about 1.25e6 psi) reproduces (computed 1.23e6).
- Fig. 3 flutter/no-flutter band: figure-digitised centre line, `data/extracted/flight/Martin1958_TN4197_fig3_boundary_figure_digitised.csv` (+/-0.1 decade). In the 250 dpi render the band is roughly a straight line of slope 1 on log-log axes, ordinate about 0.3 times $G_E$ (an observation here), equivalent to a critical $(V_f/a)^2$ of about 3 (i.e. $V_f/a\approx1.8$) if (18) is read at the band (hand arithmetic, not a statement of the source). Individual data points (open/solid circles unswept, squares swept) were not digitised; many solid (flutter) points sit at ordinates 1 to 6 psi x1e6 for $G_E$ 3-12e6 psi, i.e. above the band, and open points below.
- Stall flutter (printed pp. 7-9): flutter-speed coefficient $V/b\omega_\alpha$ at high angle of attack is "nearly equal to 1" for almost all wings and propeller blades at low speed; a free-of-stall-flutter value $b\omega_\alpha/a\ge0.5$ (Baker ref. 7, Rainey ref. 8 for unswept moderate-aspect-ratio low-damping wings); design chart Fig. 7 assumes $a=1100$ ft/s.
- Pitch-bending flutter (Fig. 8): qualitative; critical speed governed by bending stiffness and wing position relative to c.g.

## Stated or evident limitations
Panel-by-panel data from supersonic Mach 1.3 tunnels and missile flights, solid and fabricated wings; $G_E$ must be measured for built-up fins; rigid-root cantilever assumption is implicit in the torsional-frequency formula (6) (a fin on a flexible body or flexible root is outside it); no stated Mach-number range for the criterion other than "throughout the Mach number range" via the critical-$N$ argument; air only ($\gamma=1.4$); $\epsilon=0.25$ fixed; taper and sweep treated only via empirical $\lambda$ factors and sweep appears only in Fig. 2 trends; stall and pitch-bending flutter need separate criteria. Statistical meaning of the band: probabilistic separation of a limited sample (no confidence level stated). No published erratum was found in this pass; the internal flight survey's "known errors" claim is unsupported here.

## Cross-check note (not source content; resolved by independent verifier)
39.3 = (24*0.25/pi)*1.4*14.696 psi = 39.29 psi (eq 16 with eps=0.25, gamma*p0 = 20.57 psi; page image PDF p16 confirms 39.3 and the factor (lambda+1)/2 * p/p0). The "1.337" form is the same equation with ambient pressure p in psi and the factor 2 folded in: 39.3/(2*14.696) = 1.3371, giving (V_f/a)^2 = G_E / [1.337 A^3/((t/c)^3 (A+2)) * (lambda+1) * p_psi]. The two forms are algebraically identical; there is no discrepancy. Use 39.3 with dimensionless p/p0, or 1.337 with p in psi and (lambda+1); do not mix.
