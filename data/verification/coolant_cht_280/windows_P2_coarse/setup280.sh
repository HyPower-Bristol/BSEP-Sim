#!/bin/bash
# setup280.sh (setup_final.sh with the cht280 cases.csv columns and inputs)
# usage: setup_cht.sh <case name> <mesh dir name> <res|asb>
# chtMultiRegionSimpleFoam (v2312) case for one E5 coolant channel sector: fluid (IPA, tabulated at 76 bar) + solid (IN718 k(T)).
# Hot-face h_g list is written afterwards by write_hg.m (needs 0/solid/C from writeCellCentres).
ARGS=("$@"); set --; source /usr/lib/openfoam/openfoam2312/etc/bashrc; set -- "${ARGS[@]}"
set -e
N=$1; M=$2; K=$3  # K = case name in shapes/in/cases.csv
S=/mnt/c~/Documents/abaqus_channel_xcheck/coolant_cht
C=~/r2s/cht/$N; [ -e $C ] && { echo "$C exists"; exit 1; }; mkdir -p $C/constant/fluid $C/constant/solid $C/system/fluid $C/system/solid $C/0/fluid $C/0/solid
cp -r ~/r2s/cht/$M/constant/fluid/polyMesh $C/constant/fluid/; cp -r ~/r2s/cht/$M/constant/solid/polyMesh $C/constant/solid/
# inlet/outlet conditions from the station table (first row = x +29.99, last = -28.97)


CV=$S/cht280/in/cases.csv; TI=$(awk -F, -v c=$K '$1==c{printf "%.4f",$11}' $CV); PO=100000.0; MD=$(awk -F, -v c=$K '$1==c{printf "%.8f",$8}' $CV); TG=$(awk -F, -v c=$K '$1==c{printf "%.4f",$9}' $CV)
H() { echo "FoamFile { version 2.0; format ascii; class $1; object $2; }"; }
# property tables (IPA 76 bar v3: 5 K, 2.5 K steps 500-570 K), padded with linear extrapolation at both ends
tab() { awk -F, -v c=$1 'NR>1{T[++n]=$1; v[n]=$c} END{printf "        (%g %g)\n", 2*T[1]-T[2], 2*v[1]-v[2]; for(i=1;i<=n;i++) printf "        (%g %g)\n", T[i], v[i]; printf "        (%g %g)\n", T[n]+200, v[n]+200*(v[n]-v[n-1])/(T[n]-T[n-1])}' $S/ipa_76bar_v3.csv; }
cat > $C/constant/regionProperties <<EOF
$(H dictionary regionProperties)
regions ( fluid (fluid) solid (solid) );
EOF
cat > $C/constant/g <<EOF
$(H uniformDimensionedVectorField g)
dimensions [0 1 -2 0 0 0 0]; value (0 0 0);
EOF
cat > $C/constant/fluid/thermophysicalProperties <<EOF
$(H dictionary thermophysicalProperties)
// IPA at 76 bar, BSEP tables (isobaric; Scalabrin-Stringari EOS, PC-SAFT mu, ethanol-CS k). UNVALIDATED above 403 K (mu) / 323 K (k).
thermoType { type heRhoThermo; mixture pureMixture; transport tabulated; thermo hTabulated; equationOfState icoTabulated; specie specie; energy sensibleEnthalpy; }
mixture
{
    specie { molWeight 60.096; }
    equationOfState { rho
    (
$(tab 2)
    ); }
    thermodynamics { Hf 0; Sf 0; Cp
    (
$(tab 3)
    ); }
    transport
    {
        mu
        (
$(tab 5)
        );
        kappa
        (
$(tab 4)
        );
    }
}
EOF
cat > $C/constant/fluid/turbulenceProperties <<EOF
$(H dictionary turbulenceProperties)
simulationType RAS; RAS { RASModel kOmegaSST; turbulence on; printCoeffs on; kOmegaSSTCoeffs { Prt 0.85; } }
EOF
cat > $C/constant/fluid/radiationProperties <<EOF
$(H dictionary radiationProperties)
radiation off; radiationModel none;
EOF
KT=$(awk -F, 'NR>1&&$1<=1273{T[++n]=$1; v[n]=$2} END{printf "(%g %g) ", 250, v[1]-50*(v[2]-v[1])/(T[2]-T[1]); for(i=1;i<=n;i++) printf "(%g %g) ", T[i], v[i]; printf "(1273 27.1) (2200 27.1) "}' $S/cht280/in/in718_conductivity.csv)
cat > $C/constant/solid/thermophysicalProperties <<EOF
$(H dictionary thermophysicalProperties)
// IN718, measured (Haynes) k(T), 27.1 W/m K held above 1273 K. rho, cp irrelevant for steady state.
thermoType { type heSolidThermo; mixture pureMixture; transport tabulated; thermo hTabulated; equationOfState icoPolynomial; specie specie; energy sensibleEnthalpy; }
mixture
{
    specie { molWeight 58.7; }
    transport { kappa ( $KT ); }
    thermodynamics { Hf 0; Sf 0; Cp ( (200 500) (3500 500) ); }  // constant cp: keeps the external-wall mixed BC exact in enthalpy
    equationOfState { rhoCoeffs<8> (8190 0 0 0 0 0 0 0); }
}
EOF
cat > $C/constant/solid/radiationProperties <<EOF
$(H dictionary radiationProperties)
radiation off; radiationModel none;
EOF
# ---- fields
W=fluid_to_solid
cat > $C/0/fluid/U <<EOF
$(H volVectorField U)
dimensions [0 1 -1 0 0 0 0]; internalField uniform (0 0 0);
boundaryField {
  inlet { type flowRateInletVelocity; massFlowRate constant $MD; rhoInlet 780; value uniform (0 0 0); }
  outlet { type inletOutlet; inletValue uniform (0 0 0); value uniform (0 0 0); }
  $W { type noSlip; } }
EOF
cat > $C/0/fluid/p_rgh <<EOF
$(H volScalarField p_rgh)
dimensions [1 -1 -2 0 0 0 0]; internalField uniform $PO;
boundaryField { inlet { type fixedFluxPressure; value uniform $PO; } outlet { type fixedValue; value uniform $PO; } $W { type fixedFluxPressure; value uniform $PO; } }
EOF
cat > $C/0/fluid/p <<EOF
$(H volScalarField p)
dimensions [1 -1 -2 0 0 0 0]; internalField uniform $PO;
boundaryField { ".*" { type calculated; value uniform $PO; } }
EOF
cat > $C/0/fluid/T <<EOF
$(H volScalarField T)
dimensions [0 0 0 1 0 0 0]; internalField uniform $TI;
boundaryField {
  inlet { type fixedValue; value uniform $TI; }
  outlet { type inletOutlet; inletValue uniform $TI; value uniform $TI; }
  $W { type compressible::turbulentTemperatureCoupledBaffleMixed; Tnbr T; kappaMethod fluidThermo; value uniform $TI; } }
EOF
cat > $C/0/fluid/k <<EOF
$(H volScalarField k)
dimensions [0 2 -2 0 0 0 0]; internalField uniform 1.5;
boundaryField { inlet { type turbulentIntensityKineticEnergyInlet; intensity 0.05; value uniform 1.5; }
  outlet { type inletOutlet; inletValue uniform 1.5; value uniform 1.5; } $W { type fixedValue; value uniform 1e-10; } }
EOF
cat > $C/0/fluid/omega <<EOF
$(H volScalarField omega)
dimensions [0 0 -1 0 0 0 0]; internalField uniform 1e5;
boundaryField { inlet { type turbulentMixingLengthFrequencyInlet; mixingLength 1.2e-4; value uniform 1e5; }
  outlet { type inletOutlet; inletValue uniform 1e5; value uniform 1e5; } $W { type omegaWallFunction; value uniform 1e5; } }
EOF
cat > $C/0/fluid/nut <<EOF
$(H volScalarField nut)
dimensions [0 2 -1 0 0 0 0]; internalField uniform 0;
boundaryField { inlet { type calculated; value uniform 0; } outlet { type calculated; value uniform 0; } $W { type nutLowReWallFunction; value uniform 0; } }
EOF
cat > $C/0/fluid/alphat <<EOF
$(H volScalarField alphat)
dimensions [1 -1 -1 0 0 0 0]; internalField uniform 0;
boundaryField { inlet { type calculated; value uniform 0; } outlet { type calculated; value uniform 0; } $W { type compressible::alphatWallFunction; Prt 0.85; value uniform 0; } }
EOF
cat > $C/0/solid/T <<EOF
$(H volScalarField T)
dimensions [0 0 0 1 0 0 0]; internalField uniform 450;
boundaryField {
  hotWall { type externalWallHeatFluxTemperature; mode coefficient; Ta constant $TG; #include "hg_hotWall"
    kappaMethod solidThermo; value uniform 450; }
  outerWall { type zeroGradient; } solidInlet { type zeroGradient; } solidOutlet { type zeroGradient; } sideLend { type zeroGradient; } sideRend { type zeroGradient; }
  sideL { type cyclicAMI; value uniform 450; } sideR { type cyclicAMI; value uniform 450; }
  solid_to_fluid { type compressible::turbulentTemperatureCoupledBaffleMixed; Tnbr T; kappaMethod solidThermo; value uniform 450; } }
EOF
cat > $C/0/solid/p <<EOF
$(H volScalarField p)
dimensions [1 -1 -2 0 0 0 0]; internalField uniform $PO;
boundaryField { ".*" { type calculated; value uniform $PO; } sideL { type cyclicAMI; value uniform $PO; } sideR { type cyclicAMI; value uniform $PO; } }
EOF
# ---- system
cat > $C/system/controlDict <<EOF
$(H dictionary controlDict)
application chtMultiRegionSimpleFoam; startFrom latestTime; startTime 0; stopAt endTime; endTime 20000; deltaT 1;
writeControl timeStep; writeInterval 500; purgeWrite 2; writeFormat binary; writePrecision 10; timeFormat general; runTimeModifiable yes;
functions
{
  Tout { type surfaceFieldValue; libs (fieldFunctionObjects); region fluid; writeControl timeStep; writeInterval 10; log false;
    regionType patch; name outlet; operation weightedAverage; weightField phi; fields (T); writeFields false; }
  pin { type surfaceFieldValue; libs (fieldFunctionObjects); region fluid; writeControl timeStep; writeInterval 10; log false;
    regionType patch; name inlet; operation areaAverage; fields (p); writeFields false; }
  pout { type surfaceFieldValue; libs (fieldFunctionObjects); region fluid; writeControl timeStep; writeInterval 10; log false;
    regionType patch; name outlet; operation areaAverage; fields (p); writeFields false; }
  mdot { type surfaceFieldValue; libs (fieldFunctionObjects); region fluid; writeControl timeStep; writeInterval 10; log false;
    regionType patch; name outlet; operation sum; fields (phi); writeFields false; }
  qHot { type wallHeatFlux; libs (fieldFunctionObjects); region solid; patches (hotWall); writeControl timeStep; writeInterval 10; log false; }
  qCool { type wallHeatFlux; libs (fieldFunctionObjects); region fluid; patches (fluid_to_solid); writeControl timeStep; writeInterval 10; log false; }
  Tmax { type fieldMinMax; libs (fieldFunctionObjects); region solid; fields (T); location false; writeControl timeStep; writeInterval 10; log false; }
  yPlus { type yPlus; libs (fieldFunctionObjects); region fluid; writeControl writeTime; }
}
EOF
cat > $C/system/fvSchemes <<EOF
$(H dictionary fvSchemes)
ddtSchemes { default steadyState; } gradSchemes { default Gauss linear; } divSchemes { default none; } laplacianSchemes { default Gauss linear corrected; }
interpolationSchemes { default linear; } snGradSchemes { default corrected; }
EOF
cat > $C/system/fvSolution <<EOF
$(H dictionary fvSolution)
EOF
cat > $C/system/fluid/fvSchemes <<EOF
$(H dictionary fvSchemes)
ddtSchemes { default steadyState; }
gradSchemes { default Gauss linear; grad(U) cellLimited Gauss linear 1; grad(h) cellLimited Gauss linear 1; }
divSchemes { default none;
  div(phi,U) bounded Gauss linearUpwind grad(U); div(phi,h) bounded Gauss linearUpwind grad(h); div(phi,K) bounded Gauss linear;
  div(phi,k) bounded Gauss upwind; div(phi,omega) bounded Gauss upwind; div(((rho*nuEff)*dev2(T(grad(U))))) Gauss linear; }
laplacianSchemes { default Gauss linear corrected; } interpolationSchemes { default linear; } snGradSchemes { default corrected; }
wallDist { method meshWave; }
EOF
cat > $C/system/fluid/fvSolution <<EOF
$(H dictionary fvSolution)
solvers {
  p_rgh { solver PCG; preconditioner { preconditioner GAMG; smoother DICGaussSeidel; tolerance 1e-9; relTol 0.01; nVcycles 2; } tolerance 1e-8; relTol 0.01; maxIter 100; }
  "(U|h|k|omega)" { solver PBiCGStab; preconditioner DILU; tolerance 1e-9; relTol 0.1; }
}
SIMPLE { nNonOrthogonalCorrectors 0; rhoMin 30; rhoMax 900; }
relaxationFactors { fields { rho 1; p_rgh 0.7; } equations { U 0.3; h 0.5; k 0.3; omega 0.3; } }
EOF
cat > $C/system/solid/fvSchemes <<EOF
$(H dictionary fvSchemes)
ddtSchemes { default steadyState; } gradSchemes { default Gauss linear; } divSchemes { default none; }
laplacianSchemes { default Gauss linear corrected; } interpolationSchemes { default linear; } snGradSchemes { default corrected; }
EOF
cat > $C/system/solid/fvSolution <<EOF
$(H dictionary fvSolution)
solvers { h { solver PCG; preconditioner DIC; tolerance 1e-9; relTol 0.1; } }
SIMPLE { nNonOrthogonalCorrectors 0; }
relaxationFactors { equations { h 0.9; } }
EOF
for d in system system/fluid system/solid; do printf 'FoamFile { version 2.0; format ascii; class dictionary; object decomposeParDict; }\nnumberOfSubdomains %s;\nmethod scotch;\n' ${NP:-4} > $C/$d/decomposeParDict; done
cd $C; sed -i "s/writeFormat binary;/writeFormat ascii;/" system/controlDict; for R in solid fluid; do postProcess -region $R -func writeCellCentres -time 0 > log.C.$R 2>&1; done; sed -i "s/writeFormat ascii;/writeFormat binary;/" system/controlDict
ls 0/solid constant/solid
echo "CHT case $N ready (mesh $M, $K): T_in $TI K, p_out $PO Pa; mdot $MD kg/s, T0 $TG K"
python3 - $C $S/cht280/in/${K}_profile.csv <<'PY'
import sys, csv, re, numpy as np; sys.path.insert(0, '/mnt/c~/Documents/abaqus_channel_xcheck/coolant_cht/shapes'); from shapemesh import pchip
C, P = sys.argv[1:]; G = np.array([[float(v) for v in r] for r in list(csv.reader(open(P)))[1:]]); t = open(C+'/0/solid/C').read(); t = t[t.index('boundaryField'):]; t = t[t.index('hotWall'):]
n = int(re.search(r'List<vector>\s*(\d+)', t).group(1)); x = np.array(re.findall(r'\(([-0-9.eE+]+) [-0-9.eE+]+ [-0-9.eE+]+\)', t)[:n], float); h = pchip(G[:, 0], G[:, 3])(np.clip(x, G[0, 0], G[-1, 0]))
open(C+'/0/solid/hg_hotWall', 'w').write('h nonuniform List<scalar> %d\n(\n' % n+'\n'.join('%.6g' % v for v in h)+'\n);\n'); print('hg_hotWall: %d faces, x %.2f..%.2f mm, h %.0f..%.0f' % (n, x.min()*1e3, x.max()*1e3, h.min(), h.max()))
PY
decomposePar -allRegions > log.decompose 2>&1; tail -1 log.decompose; ls -d processor* | wc -l; touch case.foam
