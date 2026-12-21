# RocketPy documentation "Equations of Motion v0" (variable-mass 6-DOF)

**Reference.** G. Ceotto (2017, Projeto Jupiter), rst translation G. F. Alves (2022), RocketPy documentation, https://docs.rocketpy.org/en/latest/technical/equations_of_motion.html (saved 2026-12-11 as `data/literature/flight/RocketPy_docs_equations_of_motion_v0.html`; machine extraction of the page's LaTeX source in `data/extracted/flight/RocketPy_docs_EoM_v0_latex_extract.txt`). The page points to G. H. Ceotto et al., J. Aerospace Eng. 34(6), 2021, doi:10.1061/(ASCE)AS.1943-5525.0001331 (paywalled, not obtained). Licence on the page: not stated. **Image check: not applicable (HTML); equations below are re-typed from the page's own LaTeX source, not from a rendered image.** The page says it describes the first implementation, "may suffer some changes", and that "at the beginning it was considering only solid motors, but it has been changed from the v1.0.0 release"; the current code has not been read, so these equations may not match current RocketPy.

## Model and stated assumptions
Rocket = permanent rigid body $R$ (centre of mass $O$ chosen as origin) + temporary solid phase $T$ (grains; here the propellant analogue) + gas phase $G$ (negligible mass). Frames: inertial $A$ (Earth, assumed inertial, $a_1a_2a_3$), body $B$ fixed to $R$ ($b_1b_2b_3$, $b_3$ along the axis). Kane's equations are derived for a constant-mass system $S$ and converted to a control volume $C$ by Reynolds transport. Only assumptions stated for the gas: internal flow steady and irrotational relative to the symmetry axis; volume integrals over $G$ stationary so their time derivatives are zero; flow axisymmetric; fins aligned with $b_1,b_2$ so $R_x=R_y=R_I$ and $b_i$ are principal axes. Thrust normal to the exit plane along $b_3$; $\rho\pi r_n^2v_e=-\dot m_T$, $|\vec T|=\rho\pi r_n^2v_e^2$ with the pressure-thrust term dropped ($p_e\approx p_{amb}$). The page does not use the words "jet damping" or "thrust misalignment"; the Coriolis term and the nozzle-flux inertia term (below) are the jet-damping effects. Thrust is fixed on $b_3$ (no misalignment, no lateral thrust).

## Core equations (boxed forms)
Translation, with $\vec r_{*-O}$ the offset of the centre of mass from $O$, $m=m_R+m_T$:

$$\vec R=m\left({}^A\vec a_O+{}^A\vec\alpha\times\vec r_{*-O}+{}^A\vec\omega\times({}^A\vec\omega\times\vec r_{*-O})\right)+2\int_{\partial C}{}^A\vec\omega\times\rho\,\vec r_{i-O}\,({}^R\vec v_i\cdot\vec n)\,dS+\int_{\partial C}\rho\,{}^R\vec v_i({}^R\vec v_i\cdot\vec n)\,dS$$

(first integral "the Coriolis term", second "thrust"). Rotation about the centre of mass $*$:

$$\vec M_*=\tilde I_*\cdot{}^A\vec\alpha+{}^A\vec\omega\times\tilde I_*\cdot{}^A\vec\omega+\left(\frac{{}^Bd\tilde I_*}{dt}\right)\cdot{}^A\vec\omega+\int_{\partial C}\rho\left[\vec r_{i-*}\times({}^A\vec\omega\times\vec r_{i-*})\right]({}^R\vec v_i\cdot\vec n)\,dS$$

Evaluated for the axisymmetric case ($\mu=m_Tm_R/(m_T+m_R)$, $b$ distance between the centres of mass of $R$ and $T$, $c$ distance from $O$ to the nozzle exit plane, $r_n$ nozzle exit radius, $\vec r_{*-O}=-b\,\frac{m_T}{m_R+m_T}\vec b_1$ on the page, so $m\,\vec r_{*-O}$ becomes $-bm_T\vec b_1$ in the component forms):

$$\tilde I_*=(R_I+T_I+b^2\mu)(\vec b_1\vec b_1+\vec b_2\vec b_2)+(R_z+T_z)\vec b_3\vec b_3,\quad \frac{{}^Bd\tilde I_*}{dt}=\left(\dot T_I+\dot m_Tb^2\frac{\mu^2}{m_T^2}\right)(\vec b_1\vec b_1+\vec b_2\vec b_2)+\dot T_z\vec b_3\vec b_3$$

$$M_1=\alpha_1(R_I+T_I+b^2\mu)+\omega_2\omega_3(R_z+T_z-R_I-T_I-b^2\mu)+\omega_1\Big[\Big(\dot T_I+\dot m_Tb^2\tfrac{\mu^2}{m_T^2}\Big)-\dot m_T\Big(\tfrac{r_n^2}{4}+\big(c-b\tfrac{\mu}{m_R}\big)^2\Big)\Big]$$

$M_2$ analogous ($\omega_1\omega_3(R_I+T_I+b^2\mu-R_z-T_z)$ and $\omega_2[\ldots]$), and $M_3=\alpha_3(R_z+T_z)+\omega_3\big[\dot T_z-\dot m_T\tfrac{r_n^2}{2}\big]$. The terms in $-\dot m_T(r_n^2/4+(c-b\mu/m_R)^2)\omega$ and $-\dot m_Tr_n^2/2\,\omega_3$ are the exhaust-flux (jet) damping moments about the transverse and roll axes.

$$R_1=ma_1+(\omega_2^2+\omega_3^2)bm_T+2c\dot m_T\omega_2,\quad R_2=ma_2-bm_T(\alpha_3+\omega_1\omega_2)-2c\dot m_T\omega_1,\quad R_3=ma_3+bm_T(\alpha_2-\omega_1\omega_3)+|\vec T|$$

State $\vec u=[x\ y\ z\ v_x\ v_y\ v_z\ e_0\ e_1\ e_2\ e_3\ \omega_1\ \omega_2\ \omega_3]^T$, Euler-parameter (quaternion) kinematics
$\dot e_0=\tfrac12(-\omega_1e_1-\omega_2e_2-\omega_3e_3)$, $\dot e_1=\tfrac12(\omega_1e_0+\omega_3e_2-\omega_2e_3)$, $\dot e_2=\tfrac12(\omega_2e_0-\omega_3e_1+\omega_1e_3)$, $\dot e_3=\tfrac12(\omega_3e_0+\omega_2e_1-\omega_1e_2)$, body-to-inertial rotation matrix from $e_i$ as printed on the page, and $\dot\omega_i=\alpha_i$ from $M_i$ above (final state-derivative vector: extract file lines 329-390). Inertial acceleration $[a_x\,a_y\,a_z]^T=C_{AB}\,[\,(R_1-bm_T(\omega_2^2+\omega_3^2)-2c\dot m_T\omega_2)/m,\ (R_2+bm_T(\alpha_3+\omega_1\omega_2)+2c\dot m_T\omega_1)/m,\ (R_3-bm_T(\alpha_2-\omega_1\omega_3)+|\vec T|)/m\,]^T$.

## Flags
1. **Sign inconsistency on the page (verifier analysis, physical resolution; the page itself is internally inconsistent).** Page eq (verbatim LaTeX lines 239, 243, 249): the exhaust momentum flux integral is first written $+\rho\pi r_n^2v_e^2\,\vec n$ and $-\dot m_Tv_e\vec n$, but then set equal to $-|\vec T|\vec n=+|\vec T|\vec b_3$ (with $\vec n=-\vec b_3$ at the nozzle). The first two forms give $\int\rho v(v\cdot n)dS=+|T|\vec n=-|T|\vec b_3$, so the translation equation should read $R_3=ma_3+bm_T(\alpha_2-\omega_1\omega_3)-|\vec T|$ (R = external force), giving $a_3=(R_3-bm_T(\alpha_2-\omega_1\omega_3)+|\vec T|)/m$, i.e. the state-space $a_z$ numerator with **+|T|** is the physically correct one (thrust accelerates the vehicle along +b3) and the $+|\vec T|$ printed in the component form of $R_3$ is the erroneous line. Both forms are as printed on the page; implement thrust as +|T| in the acceleration. This is a derived resolution, not a statement of the source.
2. $T$ is a single lumped "temporary solid phase" with known inertia $T_I,T_z$ and $\dot T_I,\dot T_z$; **no propellant slosh, free-surface or moving-mass dynamics are modelled**, and nothing in this page covers liquid tanks. For BSEP the engine model must supply $m_T(t)$, $\dot m_T(t)$, propellant centroid offset $b(t)$ and propellant inertia $T_I(t),T_z(t)$.
3. Nozzle-flux terms assume steady, axisymmetric exhaust with the exit-plane position $c$ fixed in $B$.
4. No numerical validation data on this page. RocketPy accuracy claims belong to other documents (see index).
