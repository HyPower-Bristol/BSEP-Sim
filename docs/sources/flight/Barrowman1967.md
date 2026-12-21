# Barrowman 1967 thesis (NTRS 20010047838 = NASA/TM-2001-209983)

**Reference.** J. S. Barrowman, *The Practical Calculation of the Aerodynamic Characteristics of Slender Finned Vehicles*, MSc dissertation, Catholic University of America, Washington DC, March 1967 (advisor S. J. Ying). Library copy `data/literature/flight/Barrowman1967_NTRS20010047838.pdf`, 103 PDF pages, 7 OCR pages (15, 18, 22, 32, 73, 90, 99). **Printed page = PDF page minus 10.** The earlier NARAM-8 paper (J. S. and J. A. Barrowman, "The Theoretical Prediction of the Center of Pressure") was NOT obtained (see MISSING.md).

**Scope extracted.** Section 3.11-3.12 (fin normal force and CP), 3.21-3.22 body (subsonic), 3.30-3.32 interference, 4.1 skin friction, plus stated assumptions/accuracy. Not extracted: 3.13-3.14 roll forcing/damping, 3.33 canted tail, 3.4 total/pitch damping/roll damping in presence of body, Sec. 4.2 pressure drag (tail 4.21, body 4.22, base drag eqs 4-41 to 4-57), supersonic body shock-expansion (3-67 onward), Appendix A (fin supersonic strip theory from ref. 1), interference charts Fig. 3-9/3-10 (curves viewed, not digitised), comparison figures 5-x (Aerobee 350 wind tunnel, Aerobee 150A etc.; plots only, not digitised). Equations below checked against page images: yes (PDF pp. 13, 14, 16, 19, 20, 31, 39, 40, 41, 57, 58).

## Stated assumptions and claims
General assumptions (PDF 12, printed 2.40): angle of attack very near zero; steady irrotational flow; rigid body; sharp nose tip. Method covers 3- or 4-fin axisymmetric vehicles, subsonic and supersonic; transonic only "analyzed". Conclusion (PDF 84, printed 74): normal force derivative, CP, roll forcing, roll damping and pitch damping "well within ten percent" of experiment **between Mach 2 and 8**; no pitch-damping data to compare; "the lack of subsonic experimental data prevents any concrete conclusions" about subsonic accuracy. **Conflict with the first-pass survey and Niskanen:** Niskanen (2013, Sec. 6.4) writes that Barrowman "obtained results accurate to about 6%"; the thesis text itself states ten percent and only for M 2-8. Both recorded; not resolved here.

## Fin normal force coefficient derivative (printed pp. 3-4)
Reference area $A_r$ (body cross-section), $A_f$ one-fin planform area, $\mathbb{R}$ (printed $\AA$) fin aspect ratio, $\beta=\sqrt{1-M^2}$ subsonic, $\Gamma_c$ mid-chord sweep, $N$ number of fins.

$$(C_{N_\alpha})_1=\frac{C_{N_{\alpha0}}F_D\,(A_f/A_r)\cos\Gamma_c}{2+F_D\sqrt{1+4/F_D^2}}\quad(3\text{-}1),\qquad F_D=\frac{\mathbb{R}}{\frac1{2\pi}C_{N_{\alpha0}}\cos\Gamma_c}\quad(3\text{-}2)$$

$$C_{N_{\alpha0}}=2\pi\ (3\text{-}3)\to \frac{2\pi}{\beta}\ (3\text{-}4,\ \text{Gothert}),\qquad F_D=\frac{\beta\mathbb{R}}{\cos\Gamma_c}\ (3\text{-}5)$$

$$(C_{N_\alpha})_1=\frac{2\pi\,\mathbb{R}\,(A_f/A_r)}{2+\sqrt{4+\left(\dfrac{\beta\mathbb{R}}{\cos\Gamma_c}\right)^2}}\ \ \text{(one fin, subsonic)}\ (3\text{-}6),\qquad (C_{N_\alpha})_T=\frac N2 (C_{N_\alpha})_1\ (3\text{-}11),\ (3\text{-}12)$$

Dihedral effect (3-8): $(C_{N_\alpha})_t=2(C_{N_\alpha})_1\cos^2\Lambda$ for a panel pair; 3 fins: $\tfrac32(C_{N_\alpha})_1$ (3-9); 4 fins: $2(C_{N_\alpha})_1$ (3-10). (3-12) is printed with $N\pi\mathbb{R}(A_f/A_r)$ in the numerator, i.e. (3-6) times $N/2$.

Supersonic strip theory (Busemann third order, eq 3-7; full method in Appendix A, not extracted): $C_{p_i}=K_1\eta_i+K_2\eta_i^2+K_3\eta_i^3+B_3\eta_L^3$ with $\beta=\sqrt{M^2-1}$ in this branch,

$$K_1=\frac2\beta,\ K_2=\frac{(\gamma+1)M^4-4\beta^2}{4\beta^4},\ K_3=\frac{(\gamma+1)M^8+(2\gamma^2-7\gamma-5)M^6+10(\gamma+1)M^4-12M^2+8}{6\beta^7},\ B_3=(\gamma+1)M^4\left[(5-3\gamma)M^4+4(\gamma-3)M^2+8\right]\frac1{48}.$$

Strip values summed spanwise with a correction for strips cut by the tip Mach cone. **Niskanen (2013) prints $K_3$ with "$+10(\gamma+1)M^4+8$" and without the $-12M^2$ term of the thesis (his eq 3.44 text layer); a possible transcription difference in one of the two, flagged, not resolved (the image of Niskanen p.40 was not viewed for this term).**

## Fin geometry and CP (printed pp. 6-10)
Subsonic CP at the intersection of the quarter-chord line and the mean aerodynamic chord, "considered to remain constant with Mach number" (printed p. 6). With $\lambda=c_t/c_r$:

$$c_{MA}=\frac1{A_f}\int_0^s c^2dy\ (3\text{-}13)=\frac23\left[c_r+c_t-\frac{c_rc_t}{c_r+c_t}\right]\ (3\text{-}24),\qquad Y_{MA}=\frac s3\frac{c_r+2c_t}{c_r+c_t}\ (3\text{-}26),\qquad \bar Y_T=r_t+Y_{MA}\ (3\text{-}27)$$

$$\bar X_T=l_T+l_{MA}+\tfrac14c_{MA}\ (3\text{-}28),\quad l_{MA}=Y_{MA}\tan\Gamma_L=\frac{Y_{MA}}{s}x_t\ (3\text{-}29)$$

$$\bar X_T=l_T+\frac{x_t}{3}\frac{c_r+2c_t}{c_r+c_t}+\frac16\left[c_r+c_t-\frac{c_rc_t}{c_r+c_t}\right]\ (3\text{-}30)$$

($l_T$ nose-tip to fin root leading edge, $x_t$ sweep distance root LE to tip LE along root; supersonic fin CP from Appendix A, not extracted.)

## Body normal force and CP, subsonic (printed pp. 18, 21, 28-29)
Slender-body running load $n(x)=\rho V\frac{\partial}{\partial x}[A(x)w(x)]$, $w=V\sin\alpha\approx V\alpha$ (3-57)-(3-59); $C_n(x)=\frac{2\alpha}{A_r}\frac{dA}{dx}$ (3-61).

$$(C_{N_\alpha})_B=2\frac{A_{BN}}{A_r}\ (3\text{-}66),\qquad (C_{m_\alpha})_B=\frac{2}{A_rL_r}\left[l_0A(l_0)-V_B\right]\ (3\text{-}87),\qquad \bar X_B=\frac{(C_{m_\alpha})_B}{(C_{N_\alpha})_B}L_r\ (3\text{-}88)\Rightarrow\bar X_B=l_0-\frac{V_B}{A_B}\ (3\text{-}89)$$

Compressibility is not applied to the subsonic body ("From a static stability point of view, this is a conservative assumption", printed p. 18). Body CN is independent of shape for smooth bodies: only the area at the aft end enters (printed p. 20). Components must have no discontinuities in area or slope. Supersonic body: second-order shock expansion over tangent conical frusta (eqs 3-67 onward, pp. 21-27 printed), not extracted; pitch-moment derivative $C_{m_\alpha}=-\frac{2\pi}{A_Bd}\int\lambda r\,dx$ (3-91 as printed, glyph unclear), $\bar X_B=(C_{m_\alpha}/C_{N_\alpha})d$ (3-92). Tangent-ogive volume formula (3-90) is on PDF 40, not transcribed.

## Interference (printed pp. 30-31)
$(C_{N_\alpha})_{T(B)}=(C_{N_\alpha})_TK_{T(B)}$, $(C_{N_\alpha})_{B(T)}=(C_{N_\alpha})_TK_{B(T)}$ (3-93, 3-94), roll analogue (3-95). With $\tau=(s+r_t)/r_t$ (symbol table: $s+r_t$ over $r_t$ ratio):

$$K_{T(B)}=\frac{2}{\pi\left(1-\frac1\tau\right)^2}\left\{\left(1+\frac1{\tau^4}\right)\left[\frac12\tan^{-1}\frac12\left(\tau-\frac1\tau\right)\right]-\frac1{\tau^2}\left[\left(\tau-\frac1\tau\right)+2\tan^{-1}\left(\frac1\tau\right)\right]\right\}\quad(3\text{-}96,\ \text{as printed})$$

Source says the value "is available from references 7 and 17" for low-aspect-ratio fins. **Erratum candidate (numerical check here, not stated by the source):** evaluated exactly as printed, (3-96) gives $-400$ at $\tau=1.05$, $-0.67$ at $\tau=2$ and $0.50$ at $\tau=100$, which cannot be an interference factor (it should tend to 1 as $\tau\to\infty$). Inserting $+\pi/4$ inside the square bracket ($\tfrac12\tan^{-1}[\ldots]+\pi/4$) gives 1.945, 1.450, 1.007 at those $\tau$, within 0.4, 3.3 and 0.3 percent of $1+1/\tau=1+r_t/(s+r_t)$; worst case over $\tau=1.05$-100 is 3.7 percent at $\tau=3$ (1.284 vs 1.333) [verifier, 2nd pass: the printed page (PDF p41) contains no $\pi/4$ and no text supporting it, so the fix is numerically motivated only] (1.952, 1.500, 1.010); the closed form $K_{T(B)}=1+r_t/(s+r_t)$ is the one quoted by Niskanen (his eq 3.56, citing [3]). The $+\pi/4$ is therefore a probable typesetting omission on PDF p. 41 (image checked: yes, the bracket closes without it); do not use (3-96) as printed. Longitudinal tail CP independent of interference $\bar X_{T(B)}=\bar X_T$ (3-97). Body in presence of tail, subsonic (slender-body, ref. 3): $K_{B(T)}=\frac{(1-1/\tau^2)^2}{(1-1/\tau)^2}-K_{T(B)}$ (3-98). Supersonic: eq 3-98 valid until the fin-tip Mach cone reaches the body, condition $\beta\mathbb{R}(1+\lambda)\left(\frac1{\beta m}+1\right)>4$ (3-99, as printed); beyond that a chart $K'_{B(T)}$ (Fig. 3-9) is used. CP of body in presence of tail: charts Fig. 3-10 (subsonic, $\bar X/c_r$ vs $\beta\mathbb R$ for $\tau=0,0.2,0.4,0.6$ and $\lambda=0,\tfrac12,1$), not digitised.

## Skin friction and drag build-up (printed pp. 47-48)
$R_e$ Reynolds number, $R_s$ roughness height, $L_r$ reference length.

$$C_f=\frac1{(3.46\log_{10}R_e-5.6)^2}-\frac{1700}{R_e}\ (R_e>5\times10^5)\ (4\text{-}6)$$

$$(R_e)_{cr}=51\left(R_s/L_r\right)^{-1.039}\ (4\text{-}7),\qquad C_f=0.032\left(R_s/L_r\right)^{0.2}\ \text{for}\ R_e>(R_e)_{cr}\ (4\text{-}8)$$

Subsonic compressibility: smooth turbulent $C_{f_c}=C_f(1-0.09M^2)$ (4-9); with roughness $C_{f_c}=C_f(1-0.12M^2)$ (4-10). Supersonic: laminar $C_{f_c}=C_f/(1+0.045M^2)^{1/4}$ (4-11); turbulent smooth $C_{f_c}=C_f/(1+kM^2)^{0.58}$, $k=0.15$ (no heat transfer), $0.0512$ (cooled wall) (4-12, Fig. 4-3); with roughness $C_{f_c}=C_f/(1+0.18M^2)$ (4-13), "must be used with care", never below the smooth value. Drag coefficients: $C_{D_f}=C_{f_c}A_w/A_r$ (4-14); fins $C_{D_{f_t}}=2NC_{f_c}A_T/A_r$ (4-15); body $C_{D_{f_B}}=\left[1+\frac{0.5}{f_B}\right]C_{f_c}\frac{A_{wB}}{A_r}$ (4-16), $f_B$ body fineness ratio. Total drag: $C_D=(C_D)_T+(C_D)_B$, no interference drag (4-58, printed p. 62); body $C_D=C_{D_f}+C_{D_P}+C_{D_{BB}}$ style sum (4-57), formulas 4-41..4-56 not extracted. Roughness table 4-1 (ref. 6) and Fig. 4-2 on PDF 56-57 not transcribed here (Niskanen Table 3.2 gives a similar list).
Validity: $R_e>5\times10^5$ for (4-6); laminar and transition equations (4-1 to 4-5) not extracted.

## Conflicts vs Niskanen (recorded, not resolved)
(a) Smooth-turbulent subsonic factor 0.09 (Barrowman 4-9) vs Niskanen (3.82) 0.1 applied to turbulent and roughness-limited; Barrowman 4-10 has 0.12 for the rough case. (b) Niskanen (3.78) $C_f=1/(1.50\ln R-5.6)^2$ omits the $-1700/R_e$ term of 4-6; $3.46\log_{10}R=1.503\ln R$, so the logarithmic forms are equivalent. Niskanen states the difference between the full Barrowman laminar/transition treatment and fully turbulent was below 5 percent of apogee in all tested designs (his p. 43).
