// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: a page for each branch of the model tree. A click on 4.3 Channels leaves the inputs, results and wiki links of the channels on the page,
   and a click on 4 Cooling shows the whole stage again. The address holds the branch: #preset=NAME&stage=cooling&node=4.3 opens it, and Back returns to the one before.
   The page itself is not rebuilt: a style sheet hides what is not part of the branch, so a refresh of the results cannot bring it back.
   VIEW: branch -> rows (inputs, keys of C.ROWS), secs (cards of the left column), side (true, or selectors in the right column), wiki ([WIKIMAP id, label]),
   field (what the engine picture shows on this branch), ck (the branch holds checks, so it can pass). The main action, the value beside the name and a state
   of its own come from C.branch(id, {...}) in the stage files (ui.js). */
(function (C) {
  const { q, H, A, GL } = C, ST = C.STATE;
  const V = (rows, secs, side, wiki, field, ck) => ({ rows: rows ? rows.split(' ') : [], secs: secs ? secs.split(' ') : [], side, wiki, field: field || '', ck: !!ck });
  const VIEW = C.BRANCH_VIEW = {
    '1.1': V('fuel ox', '', false, [['perf', 'Performance'], ['prop-cards', 'Propellant data']], 'gas_t'),
    '1.1/fuel': V('fuel fT fp fpv', 'sec-fuel', false, [['prop-cards', 'Propellant data'], ['coolant-props', 'Fluid properties']], 'gas_t'),
    '1.1/ox': V('ox oT', 'sec-ox', false, [['prop-cards', 'Propellant data']], 'gas_t'),
    '1.1/pairs': V('fuel ox', 'sec-pairs', false, [['prop-compare', 'Comparing pairs']], 'gas_t'),
    '1.2': V('thrust pc of eta dt md', 'sec-point', true, [['perf', 'Performance'], ['delivered', 'Delivered values']], 'mach'),
    '1.3': V('fuel ox pc of', 'sec-gas', false, [['perf', 'Gas properties']], 'gas_t'),
    '1.3/x': V('pc of', 'sec-gasx', false, [['perf', 'Gas properties']], 'gas_t'),
    '1.3/of': V('fuel ox pc', 'sec-gasof', false, [['perf', 'Gas properties']], 'gas_t'),
    '1.3/mix': V('fuel ox pc of', 'sec-products', false, [['gas-products', 'Combustion products']], 'gas_t'),
    '1.4': V('pc of eta', 'sec-sweeps', false, [['sweep', 'Sweeps']], 'gas_t'),
    '1.4/*': V('pc of eta', 'sec-swp', false, [['sweep', 'Sweeps']], 'gas_t'),
    '1.5': V('pc of', 'sec-window', false, [['wall-temp', 'Wall temperature'], ['wall-limit', 'Hot-wall limit']], 'gas_t'),
    '2.1': V('eps pe pam', 'sec-exp sec-wallp sec-mach sec-side', ['#sdExp'], [['perf', 'Expansion'], ['separation', 'Separation'], ['side-load', 'Side load']], 'wall_p', 1),
    '2.2': V('src eps ls contr div al lf', 'sec-contour', ['#sdGeo'], [['contour', 'Contour'], ['contour-file', 'Contour from a file']], 'plain'),
    '2.2/chamber': V('src ls contr tc rcu', 'sec-cham', ['#sdCham'], [['contour', 'Contour']], 'mach'),
    '2.2/throat': V('src dt r1 r2', 'sec-thr', ['#sdThr'], [['discharge', 'Discharge coefficient'], ['wall-temp', 'Wall temperature']], 'mach'),
    '2.2/bell': V('src div al tn te tnc tec mta mld mmd mte lf', 'sec-bell', ['#sdBell'], [['bell-angles', 'Bell angles'], ['moc', 'Characteristics']], 'mach'),
    '2.2/fit': V('', 'sec-bellfit', false, [['bell-length', 'Bell inside a length']], 'plain'),
    '2.2/size': V('', 'sec-size', false, [['size-limits', 'Size limits']], 'plain'),
    '2.3': V('eps div lf lbl lkin', 'sec-losses', ['#sdPerf'], [['delivered', 'Delivered values'], ['bl-loss', 'Boundary-layer loss'], ['kinetics', 'Reaction rates']], 'mach'),
    '2.4': V('eps pam', 'sec-alt sec-throttle', false, [['throttle', 'Throttle'], ['separation', 'Separation']], 'wall_p'),
    '2.5': V('eps div', 'sec-flow', false, [['cfd-gas', 'Flow field']], 'mach'),
    '2.5/in': V('eps div lf', 'sec-flowin', false, [['cfd-gas', 'Flow field'], ['flow-lines', 'Streamlines']], 'mach'),
    '2.5/plume': V('', 'sec-plume', false, [['plume-cfd', 'Plume check'], ['cfd-gas', 'Flow field']], 'mach'),
    '2.5/out': V('', 'sec-exhaust', false, [['exhaust-loads', 'Exhaust on the stand']], 'wall_p'),
    '2.6': V('eps ls', 'sec-sweeps', false, [['sweep', 'Sweeps']], 'mach'),
    '2.6/*': V('eps ls contr lf', 'sec-nzswp', false, [['sweep', 'Sweeps']], 'mach'),
    '2.7': V('eps', 'sec-ext', false, [['nozzle-ext', 'Cut-back'], ['nozzle-swap', 'Swap']], 'plain'),
    '2.8': V('eps contr fa fze', 'sec-expand', false, [['finite-area', 'Finite-area chamber'], ['freeze-point', 'Freeze point']], 'mach'),
    '2.9': V('eps ls contr', 'sec-rules', false, [['sizing-rules', 'Sizing checks']], 'plain'),
    '3.1': V('liner', 'sec-library sec-preview', false, [['material-library', 'Material library'], ['liner-registry', 'Liners']], 'assign'),
    '3.1/*': V('liner', 'sec-matone', false, [['liner-registry', 'Liner library'], ['allowables', 'Strength data']], 'assign'),
    '3.2': V('liner tc mc ec ra lim shell', 'sec-assign sec-matsel', true, [['liner', 'Liner'], ['allowables', 'Strength data']], 'assign', 1),
    '3.3': V('liner lim', '', false, [['study-materials', 'Materials in this design']], 'assign'),
    '3.3/props': V('liner', 'sec-matprops', false, [['liner-registry', 'Liner library']], 'assign'),
    '3.3/tables': V('', 'sec-compare', false, [['material-compare', 'Comparing materials']], 'assign'),
    '3.3/design': V('liner lim', 'sec-matcmp', false, [['study-materials', 'Materials in this design'], ['material-whatif', 'Other liners']], 'wall_t'),
    '3.3/best': V('liner', 'sec-matbest', false, [['study-materials', 'Materials in this design'], ['optimise', 'Optimiser']], 'wall_t'),
    '4.1': V('cool tin cmd pin ff', 'sec-ccmp', false, [['coolant-props', 'Coolant']], 'coolant_t', 1),
    '4.3': V('n hx wth wch wex hth hch hex wl', 'sec-fe', ['#sec-channels', '#sec-channels + *'], [['channels', 'Channels']], 'coolant_t', 1),
    '4.3/w': V('n wth wch wex wprof', 'sec-chw', ['#sec-channels'], [['channels', 'Channels']], 'wall_t', 1),
    '4.3/h': V('n hth hch hex hprof', 'sec-chh', ['#sec-channels'], [['channels', 'Channels']], 'coolant_t', 1),
    '4.3/hx': V('n hx', 'sec-chx', ['#sec-channels'], [['channels', 'Channels']], 'coolant_t', 1),
    '4.3/split': V('n lay rib', 'sec-csp', ['#sec-channels'], [['channels', 'Channels']], 'coolant_t'),
    '4.3/roof': V('dir roof roofps gab fil', 'sec-crf', ['#sec-channels'], [['channels', 'Channels'], ['fig-printability', 'Printability']], 'coolant_t', 1),
    '4.3/limits': V('lch lrib lli lroof', 'sec-plim', false, [['print-limits', 'Print limits'], ['channels', 'Channels'], ['fig-printability', 'Printability']], 'coolant_t', 1),
    '4.13': V('n lim', 'sec-chopt', false, [['optimise', 'Optimiser'], ['channels', 'Channels']], 'wall_t'),
    '4.4': V('lay pas dirn pin ff dpj', 'sec-lay', false, [['cooling-layout', 'Jacket layout'], ['manifold-shape', 'Ring manifold']], 'press', 1),
    '4.2': V('ra sil sc hl lim', 'sec-gsb sec-gas', false, [['heat-load', 'Heat load'], ['gas-integral', 'Gas side']], 'q', 1),
    '4.5': V('cool tin n wl sc lim', 'sec-fe', true, [['wall-temp', 'Wall temperature'], ['wall-limit', 'Hot-wall limit']], 'wall_t', 1),
    '4.5/tw': V('wl lim sil', 'sec-wall', false, [['wall-temp', 'Wall temperature'], ['wall-limit', 'Hot-wall limit']], 'wall_t', 1),
    '4.5/cool': V('cool tin', 'sec-margin', false, [['coolant-props', 'Coolant'], ['coolant-range', 'Range of the correlation']], 'coolant_t', 1),
    '4.5/q': V('sc sil', 'sec-flux sec-qsum', false, [['heat-load', 'Heat load']], 'q'),
    '4.5/p': V('n dpj pin', 'sec-press', false, [['cooling-layout', 'Jacket layout']], 'press', 1),
    '4.6': V('tld trp tbn tsd tfl lim', 'sec-tr', false, [['transient', 'Transient']], 'wall_t'),
    '4.6/up': V('tld trp lim', 'sec-tr', false, [['transient', 'Transient']], 'wall_t'),
    '4.6/down': V('tbn tsd tfl lim', 'sec-tr', false, [['transient', 'Transient']], 'wall_t'),
    '4.6/soak': V('', 'sec-soak', false, [['soak-back', 'Soak-back']], 'wall_t'),
    '4.7': V('lim', '', false, [['sens', 'Sensitivity'], ['sweep', 'Sweeps']], 'wall_t'),
    '4.7/sweep': V('lim', 'sec-csw', false, [['sweep', 'Sweeps']], 'wall_t'),
    '4.7/sens': V('lim', 'sec-sens', false, [['sens', 'Sensitivity']], 'wall_t'),
    '4.8': V('o_rough o_rbasis o_rval o_rsk o_rfrom o_rto o_rsm', 'sec-rough', false, [['rough', 'Roughness']], 'q'),
    '4.9': V('o_coat o_ct o_ck o_cbt o_cbk o_cbl o_csl', 'sec-coat', false, [['tbc', 'Coating']], 'wall_t'),
    '4.14': V('', 'sec-uncooled', false, [['uncooled', 'Chamber without a jacket']], 'plain'),
    '4.15': V('o_she', 'sec-headend', false, [['head-end', 'Wall near the injector']], 'q'),
    '4.16': V('', 'sec-layer', false, [['gas-layer', 'Boundary layer']], 'q'),
    '4.10': V('o_sax o_sip o_scv o_ssc o_sw2 o_boil', 'sec-screens', false, [['axial', 'Axial conduction'], ['ipa-decomp', 'IPA decomposition'], ['curvature', 'Channel curvature'], ['supercritical', 'Supercritical regime'], ['wall-section', '2-D wall section'], ['flow-boiling', 'Boiling coolant']], 'wall_t'),
    '4.11': V('n ra', 'sec-fault', false, [['fault', 'Channel fault']], 'wall_t'),
    '4.12': V('wl', 'sec-tc', false, [['tc-placement', 'Thermocouples']], 'wall_t'),
    '5.1': V('meop rv pf bf nf bt ts', 'sec-loads sec-loadp', false, [['st-proof-burst', 'Proof and burst'], ['limit-defs', 'Limits']], 'mises', 1),
    '5.2': V('sf co ts cond', 'sec-worst', false, [['stress', 'Wall stress']], 'mises', 1),
    '5.2/hot': V('sf co ts cond', 'sec-stress', false, [['fig-stress-allow', 'Stress against yield'], ['stress', 'Wall stress']], 'mises'),
    '5.2/util': V('sf co cond', 'sec-util', false, [['stress', 'Wall stress']], 'util'),
    '5.2/bree': V('co ts cond', 'sec-bree', false, [['fig-bree', 'Bree diagram']], 'mises'),
    '5.2/printed': V('pr', 'sec-printed', false, [['st-printed', 'Printed condition']], 'util'),
    '5.3': V('co ts cond', 'sec-fe4', false, [['stress', 'Wall stress'], ['wall-temp', 'Wall temperature']], 'wall_t'),
    '5.3/cell': V('co ts cond', 'sec-fe', false, [['fig-xs-strip', 'Wall section'], ['wall-temp', 'Wall temperature']], 'wall_t'),
    '5.3/sector': V('co ts cond', 'sec-sector', false, [['sector-3d', '3-D sector']], 'mises'),
    '5.3/window': V('co ts cond', 'sec-window', false, [['fig-thick-window', 'Thickness window']], 'mises'),
    '5.4': V('fires nf bt', 'sec-lifesum', false, [['life', 'Life'], ['three-fires', 'Three fires']], 'life', 1),
    '5.4/fires': V('fires', 'sec-fires sec-tf1 sec-tf2', false, [['three-fires', 'Three fires']], 'util'),
    '5.4/life': V('fires nf bt cond', 'sec-life', false, [['life', 'Life'], ['st-creep', 'Creep']], 'life'),
    '5.5': V('meop rv pf bf co pr', 'sec-margins', false, [['st-proof-burst', 'Proof and burst'], ['allowables', 'Strength data']], 'mises', 1),
    '5.5/list': V('meop rv pf bf nf bt co pr', 'sec-stlist', false, [['st-checklist', 'Checks']], 'mises'),
    '5.5/split': V('meop pf co ts', 'sec-split', false, [['st-checklist', 'Load split']], 'mises'),
    '5.5/proof': V('meop rv pf bf co pr', 'sec-checks', false, [['st-proof-burst', 'Proof and burst']], 'mises'),
    '5.5/buckling': V('meop co', 'sec-buck', false, [['st-buckling', 'Buckling']], 'mises'),
    '5.5/creep': V('nf bt pr', 'sec-creep', false, [['st-creep', 'Creep']], 'life'),
    '5.5/throat': V('ts', 'sec-throat', false, [['st-throat-growth', 'Throat growth']], 'wall_t'),
    '5.5/trapped': V('meop pf', 'sec-trap', false, [['st-trapped', 'Trapped liquid']], 'wall_t'),
    '5.5/joints': V('', 'sec-joints', false, [['st-proof-burst', 'Proof and burst']], 'plain'),
    '5.6': V('', 'sec-3d sec-3dx', false, [['stress', 'Wall stress']], 'mises'),
    '5.9': V('meop pf bf', 'sec-bolted', false, [['st-joints', 'Bolted joints']], 'mises', 1),
    '5.10': V('fires ts', 'sec-flaw', false, [['st-flaw', 'Flaw in the wall']], 'mises', 1),
    '5.11': V('', 'sec-pstrain', false, [['st-pstrain', 'Print distortion']], 'plain', 1),
    '6.1': V('n nho nhf cdo cdf n2m dpf dpo tp cone nio nif rbo rbf e_cdo e_cdf e_ldo e_ldf e_n2m e_mid e_ann e_inc e_fl e_sp e_cf e_no e_nf e_pd e_pw e_np e_ps e_bl e_pa e_sk e_cant e_ao e_out', 'sec-els sec-types', true, [['injector', 'Injector'], ['injector-types', 'Element types']], 'elements'),
    '6.1/*': V('n', 'sec-ring', false, [['injector-layout', 'Face layout'], ['injector-wall', 'Gas at the wall']], 'elements'),
    '6.4': V('n', 'sec-sweeps', false, [['injector', 'Injector']], 'elements'),
    '6.2': V('tp cone e_cf e_inc e_fl e_ao e_n2m n2m', 'sec-spray', false, [['injector-jets', 'Jets'], ['injector-friction', 'Friction and film']], 'elements'),
    '6.6': V('cone tp rec tol', 'sec-sheets', false, [['injector-coax', 'Coaxial sheets']], 'elements'),
    '6.7': V('n rbo rbf rec pw tol plt pld l_rec l_pw l_tol l_mh l_plt l_pld', 'sec-face', false, [['injector-layout', 'Face layout']], 'elements'),
    '6.9': V('n emx', 'sec-wallgas', false, [['injector-wall', 'Gas at the wall']], 'elements'),
    '6.8': V('etai', 'sec-cstar', false, [['injector-cstar', 'c* efficiency']], 'elements'),
    '6.3': V('dpf dpo', 'sec-modes', false, [['acoustics', 'Chamber modes'], ['stability', 'Stability']], 'elements'),
    '6.3/chug': V('dpf dpo', 'sec-stab sec-trade', false, [['stability', 'Stability']], 'elements'),
    '6.3/hf': V('hfn hft hfca hfcd hfch hfbn hfbl', 'sec-hf', false, [['high-frequency', 'High frequency']], 'elements'),
    '6.11': V('f_on f_t f_g f_l', 'sec-fplate', false, [['injector-face', 'Face plate']], 'elements'),
    '6.13': V('ip_a ip_t ip_T ip_m ip_e ip_l ip_b id_a id_t id_h id_T id_m id_b', 'sec-plate', false, [['injector-plate', 'Plate and dome']], 'elements', 1),
    '6.12': V('dpf dpo', 'sec-boil', false, [['injector-boiling', 'Boiling at the injector']], 'elements'),
    '6.10': V('', 'sec-cda', false, [['cold-flow', 'Cold flow']], 'elements'),
    '6.10/water': V('', 'sec-cold', false, [['cold-flow', 'Cold flow']], 'elements'),
    '6.10/test': V('', 'sec-coldred', false, [['cold-flow-reduction', 'Reducing a test']], 'elements'),
    '6.5': V('', 'sec-orifice', false, [['orifice-tool', 'Plain orifice']], 'elements'),
    '7.1': V('pf po lf lo of oo mf mo sp', 'sec-budget sec-stand', ['.panelbox:has(>#results)'], [['feed', 'Pressure budget'], ['stand-limits', 'Stand limits']], 'press', 1),
    '7.1/fuel': V('pf lf of mf sp', 'sec-budfuel', false, [['feed', 'Pressure budget']], 'press', 1),
    '7.1/ox': V('po lo oo mo', 'sec-budox sec-n2o', false, [['feed', 'Pressure budget'], ['n2o-feed', 'N2O tank pressure']], 'press', 1),
    '7.1/loss': V('', 'sec-supply', false, [['supply-losses', 'Fittings and manifolds']], 'press'),
    '7.2': V('', 'sec-tanks', false, [['feed', 'Tanks'], ['stand-limits', 'Stand limits']], 'press'),
    '7.2/fuel': V('', 'sec-tankfuel', false, [['feed', 'Tanks']], 'press'),
    '7.2/ox': V('', 'sec-tankox', false, [['feed', 'Tanks']], 'press'),
    '7.3': V('', 'sec-lines', false, [['feed-line', 'Line loss']], 'press'),
    '7.3/fuel': V('', 'sec-linefuel', false, [['feed-line', 'Line loss'], ['feed-venturi', 'Venturi']], 'press'),
    '7.3/ox': V('', 'sec-lineox', false, [['feed-line', 'Line loss'], ['feed-venturi', 'Venturi']], 'press'),
    '7.4': V('', 'sec-gas', false, [['feed-gas', 'Tanks and gas']], 'press'),
    '7.5': V('', 'sec-burn', false, [['feed-burn', 'Burn']], 'press'),
    '7.6': V('', 'sec-start', false, [['feed-start', 'Start and stop']], 'press'),
    '7.6/start': V('', 'sec-runstart', false, [['feed-start', 'Start and stop'], ['feed-hardstart', 'Hard start']], 'press'),
    '7.6/stop': V('', 'sec-runstop', false, [['feed-start', 'Start and stop']], 'press'),
    '7.7': V('', 'sec-trap', false, [['feed-trapped', 'Shut-in liquid']], 'press'),
    '7.8': V('', 'sec-manifold', false, [['manifold-shape', 'Manifold shape'], ['manifold-spread', 'Flow spread']], 'press'),
    '7.8/ring': V('', 'sec-ring', false, [['ring-optimise', 'Ports and header size'], ['manifold-spread', 'Flow spread']], 'press'),
    '7.9': V('', 'sec-sequence', false, [['sequence', 'Test sequence'], ['sequence-chill', 'Chill-down'], ['sequence-purge', 'Purge']], 'press'),
    '7.10': V('', 'sec-feedcal', false, [['feed-calibration', 'Calibration from a fire']], 'press'),
    '8.1': V('', 'sec-ign', false, [['igniter', 'Torch'], ['igniter-spark', 'Spark']]),
    '8.1/size': V('', 'sec-igsize', false, [['igniter', 'Torch']]),
    '8.1/spark': V('', 'sec-igspark', false, [['igniter-spark', 'Spark']]),
    '8.1/time': V('', 'sec-igtime', false, [['igniter-start', 'Start sequence']]),
    '8.2': V('', 'sec-igeng sec-iglate', false, [['igniter-engine', 'Against the engine'], ['igniter-delay', 'Late ignition']]),
    '8.2/heat': V('', 'sec-igeng', false, [['igniter-engine', 'Against the engine']]),
    '8.2/late': V('', 'sec-iglate', false, [['igniter-delay', 'Late ignition']]),
    '8.3': V('', 'sec-igstart', false, [['igniter-start', 'Start sequence']]),
    '9.1': V('dir ov roofps gab lrib lroof lch lli', 'sec-print', true, [['fig-printability', 'Printability']], 'roof', 1),
    '9.1/over': V('dir ov roofps gab lroof', 'sec-over sec-hist sec-helix', false, [['fig-printability', 'Printability'], ['channels', 'Channels']], 'roof'),
    '9.1/walls': V('gab lrib lch lli', 'sec-walls sec-count', false, [['fig-printability', 'Printability'], ['channels', 'Channels']], 'plain'),
    '9.2': V('', 'sec-geo', false, [['contour', 'Contour'], ['hand-geometry', 'Geometry by hand']], 'plain'),
    '9.2/draw': V('', 'sec-draw', false, [['contour', 'Contour']], 'plain'),
    '9.2/section': V('fil gab', 'sec-sections', false, [['fig-xs-strip', 'Channel sections'], ['channels', 'Channels']], 'plain'),
    '9.2/vol': V('', 'sec-vols', false, [['hand-geometry', 'Geometry by hand']], 'plain'),
    '9.3': V('', 'sec-export sec-exprev', false, [['geo-export', 'CAD export']], 'plain'),
    '9.4': V('', 'sec-mass', false, [['mass-volumes', 'Mass and volume']], 'plain'),
    '9.4/parts': V('', 'sec-mparts', false, [['mass-volumes', 'Mass and volume']], 'plain'),
    '9.4/jacket': V('', 'sec-mjacket', false, [['mass-trapped', 'Coolant in the jacket']], 'plain'),
    '9.4/purge': V('', 'sec-mpurge', false, [['mass-purge', 'Purge'], ['mass-fill', 'Fill']], 'plain'),
    '9.5': V('', 'sec-freeze sec-frzst', false, [['frozen-copy', 'Frozen copy'], ['as-built-file', 'As-built file']], 'plain'),
    '9.9': V('', 'sec-fittings', false, [['make-fittings', 'Fittings']], 'plain'),
    '9.11': V('', 'sec-body', false, [['make-body', 'Body features'], ['mount-strength', 'Strength checks']], 'plain'),
    '9.10': V('', 'sec-collector', false, [['make-outlet', 'Fuel outlet']], 'plain'),
    '9.13': V('', 'sec-mount', false, [['make-mounting', 'Mounting'], ['mount-strength', 'Strength checks']], 'plain'),
    '9.14': V('', 'sec-iso', false, [['make-isogrid', 'Isogrid']], 'plain'),
    '9.12': V('', 'sec-media', false, [['make-media', 'Pictures and video'], ['make-build-up', 'Build-up animation']], 'plain'),
    '9.15': V('', 'sec-engrave', false, [['make-engraving', 'Engraving']], 'plain'),
    '9.6': V('', 'sec-cad-list sec-cad-store', false, [['cad-parts', 'CAD parts']], 'plain'),
    '9.6/*': V('', 'sec-cad-part sec-cad-view sec-cad-checks', false, [['cad-parts', 'CAD parts']], 'plain'),
    '9.16': V('', 'sec-plate', false, [['print-check', 'Print check'], ['cad-parts', 'CAD parts']], 'plain', 1),
    '9.7': V('', 'sec-stl', false, [['stl-check', 'Print check of a file']], 'plain'),
    '9.8': V('', 'sec-stlgeo', false, [['stl-geometry', 'Geometry from a file']], 'plain'),
    '10.1': Object.assign(V('', 'sec-veh', true, [['flight', 'Vehicle']], 'plain'), { flat: 1 }),      /* flat: the right column is a long table, so it takes the whole width under the cards */
    '10.2': V('', 'sec-flight', false, [['flight', 'Flight']], 'plain'),
    '10.3': V('', 'sec-vehengine', false, [['flight-history', 'Engine history'], ['flight-tanks', 'Tank sizing']], 'plain'),
    '10.4': V('', 'sec-vehlimits', false, [['flight-stages', 'Recovery and limits']], 'plain'),
    '10.5': V('', 'sec-apogee', false, [['flight-apogee', 'Highest apogee']], 'plain'),
    '10.6': V('', 'sec-spread', false, [['flight-spread', 'Spread of results']], 'plain'),
    '11.1': Object.assign(V('', 'sec-extdef sec-extnotes', true, [['nozzle-ext', 'Extension and swap']], 'plain'), { form: 1 }),      /* form: a table of its own stands in the input column */
    '11.2': V('', 'sec-extperf', false, [['nozzle-ext', 'Extension and swap']]),
    '11.3': V('', 'sec-exttemp', false, [['nozzle-ext-structure', 'Wall and joint']]),
    '11.4': V('', 'sec-extchecks', false, [['nozzle-ext-structure', 'Wall and joint']])
  };
  const css = document.createElement('style'); css.id = 'branchcss'; document.head.appendChild(css);
  const DRY = V('', 'sec-cstart', false, [['cooling-layout', 'Jacket layout'], ['channels', 'Channels']], 'plain');      /* every Cooling page of an engine without a jacket */
  const WET = /^(1\.5$|4\.(?!14$)|5\.[1-5]|9\.(1|4|6|16)(\/|$)|9\.2\/section$)/;      /* pages that work on the jacket: without one they show the way to it */
  const BARE = V('', 'sec-ststart', false, [['stress', 'Wall stress'], ['st-proof-burst', 'Proof and burst']], 'plain'), bare = id => /^5\.[1-5]/.test(id) && !(C.coolNone && C.coolNone()) && !(engine.cfg || {}).structures;      /* a cooled design without a structures block */
  const viewOf = C.branchView = id => (bare(id) ? BARE : null) || (WET.test(id) && C.coolNone && C.coolNone() ? DRY : null) || VIEW[id] || VIEW[String(id).split('/')[0] + '/*'] || null;      /* 3.1/*: the page of every line that comes and goes under 3.1 */
  const kid = () => { const n = C.here(); if (A.mode !== 'design' || A.emb || n === A.stage) return null; const f = ST.find(n); return f && f.stage === A.stage && viewOf(n) ? Object.assign({ f, res: /^r:/.test(A.node) }, f.p || f.k) : null; };
  C.nodeNow = kid;
  /* the results of a branch stand under its inputs, beside the picture, not in a column that starts below both. Where they are long the cards go under the picture too,
     so that the page is two columns from top to bottom. On a narrow page everything is where stages.js put it */
  const LCOL = ':is(#body>.xy,#top>.topl)>.lcol', SIDE = ':is(#body>.xy,#inpcol)>.side';
  const LEFT = { 3.2: '#sec-assign', 9.1: '', 7.1: '', cooling: '*', nozzle: '#sec-wallp' };      /* of a page in two columns, the cards that stand under the picture. The others, too long for it, take the whole width below. A page not named here has all of them under the picture */
  C.place = () => {
    const xy = q('#body>.xy'), ic = q('#inpcol'), top = q('#top'), tl = q('#top>.topl'), k = kid(), v = k && viewOf(k.id); if (!ic || !tl) return;
    const side = q(SIDE), col = q('#body>.xy>.lcol'), has = !!v && !k.res && !v.form && !C.gated(k.id) && rowsOf(A.stage, v).length > 0, W = q('#content').clientWidth;
    if (xy && side && col) {
      const on = (has ? !!v.side && !v.flat : !k && !!wide()) && W > 900, two = on && (k ? !!v && (v.side === true || /^(4\.3|7\.1)$/.test(k.id)) : A.stage in LEFT), id = k ? k.id : A.stage, bn = q('#banner'); let up = q('.lcol', tl);
      if (on && !ic.contains(side)) { const si = q('#body #sec-inputs'); if (si) ic.appendChild(si); ic.appendChild(side); ic.hidden = false; top.classList.remove('one'); } else if (!on && ic.contains(side)) xy.appendChild(side);
      if (two && !up) { up = document.createElement('div'); up.className = 'lcol'; if (bn) tl.appendChild(bn); tl.appendChild(up); up.append(...(id in LEFT ? (LEFT[id] ? col.querySelectorAll(':scope>' + LEFT[id]) : []) : [...col.children])); }
      else if (!two && up) { col.prepend(...up.children); up.remove(); if (bn) q('#body').prepend(bn); }
    }
    /* the picture is as tall as the column beside it, within reason */
    const vp = q('#vp'), tall = has && !!v.side && !q('.lcol', tl) && !!q('.side', ic) ? Math.min(460, Math.max(A.vpH, ic.offsetHeight)) : A.vpH; let dr = false; if (vp && vp.style.height !== tall + 'px') { vp.style.height = tall + 'px'; dr = true; }
    /* a few inputs beside the picture would leave a blank block under them: they stand under it instead, in columns, and the picture takes the whole width */
    const w = has && W > 700 && !ic.hidden && !q('.side', ic) && ![...ic.querySelectorAll('input[type=radio]')].some(e => e.offsetParent) && rowsOf(A.stage, v).length <= 7;
    if (top.classList.contains('wide') !== !!w) { top.classList.toggle('wide', !!w); dr = true; }
    if (dr) C.drawView();
  };

  /* the page of a whole stage: its branches in a table and these cards. The work of a branch is done on the page of the branch */
  const WHOLE = { combustion: 'sec-gas sec-point sec-window', nozzle: 'sec-contour sec-wallp sec-losses', material: 'sec-assign sec-library sec-matsel', get cooling() { return C.coolNone && C.coolNone() ? 'sec-cstart' : 'sec-wall sec-flux sec-press sec-fe sec-margin'; }, get structure() { return C.coolNone && C.coolNone() ? 'sec-cstart' : bare('5.1') ? 'sec-ststart' : 'sec-worst sec-lifesum sec-margins'; }, injector: 'sec-els sec-modes', feed: 'sec-budget sec-tanks', igniter: 'sec-ign sec-igeng', get make() { return C.coolNone && C.coolNone() ? 'sec-cstart sec-geo' : 'sec-print sec-geo sec-mass'; } };
  const wide = () => A.mode === 'design' && !A.emb && C.here() === A.stage && WHOLE[A.stage] && (!C.state || A.stage === 'cooling' || ['structure', 'make'].includes(A.stage) && C.coolNone() || !['off'].includes(C.state.stages[A.stage].status)), wideRules = pre => { const l = WHOLE[A.stage].split(' '); if (['cooling', 'structure'].includes(A.stage) && C.coolNone()) return rules(A.stage, DRY); return pre || l.some(x => q('#' + x)) ? LCOL + '>*' + l.concat('sec-range').map(x => ':not(#' + x + ')').join('') + '{display:none}' : ''; };
  const rowsOf = (stage, v) => v.rows.filter(k => (C.ROWS[stage] || []).some(r => r.k === k && !(r.hide && r.hide())));      /* an input this design does not have leaves no empty table */
  const rules = (stage, v) => {
    const not = (list, f) => list.map(x => ':not(' + f(x) + ')').join(''), t = '#content table.q[data-inp="' + stage + '"] ', out = [];
    const rows = rowsOf(stage, v);
    if (rows.length) out.push(t + 'tr[data-r]' + not(rows, k => '[data-r="' + k + '"]') + ',' + t + 'tr[data-r]' + not(rows, k => '[data-r="' + k + '"]') + '+tr:not([data-r]){display:none}', t + 'tr.gh.sub{display:none}'); else if (!v.form) out.push('#inpcol{display:none}#top{grid-template-columns:minmax(0,1fr)}');
    const L = LCOL, R = SIDE;
    if (v.secs.length) out.push(L + '>*' + not(v.secs.concat('sec-range'), k => '#' + k) + '{display:none}'); else out.push(L + '>*:not(#sec-range){display:none}');
    if (v.side === false) out.push(R + '{display:none}'); else if (Array.isArray(v.side)) out.push(R + '>*' + not(v.side, x => x) + '{display:none}');
    if (v.side === false || v.flat || !v.secs.length) out.push('#body>.xy{grid-template-columns:minmax(0,1fr)}');
    return out.join('\n');
  };
  const order = id => ST.TREE.flatMap(g => g.kids.flatMap(k => [k].concat(C.brOf(k.id).list === false && !String(id).startsWith(k.id + '/') ? [] : ST.partsOf(k))).map(k => ({ id: k.id, label: k.label })));
  const title = k => ST.num(k.id) + '  ' + k.label;
  /* a table with a way into each branch or part, its value and its state */
  const table = (l, head, rp, add) => {
    const h2 = '<div class="cap"><span class="wk" style="cursor:default">' + H(head) + '</span></div><div class="cbd"><table class="dt"><tbody>' + l.map(x => { const [st, w] = C.branchState(x.id), m = C.brOf(x.id), pt = ST.partsOf(x), key = m.key && !C.gated(x.id) && !C.noResult(x.id) ? m.key() : ''; return '<tr class="pick" data-brgo="' + rp + H(x.id) + '" tabindex="0"><td><b>' + H(title(x)) + '</b> ' + C.wki(((viewOf(x.id) || {}).wiki || [[]])[0][0]) + '</td><td>' + H(m.about ? m.about() : pt.length && m.list !== false ? pt.map(y => y.label).join(', ') : m.act ? m.act.label : '') + '</td><td class="n"' + (String(key).length < 14 ? ' style="white-space:nowrap"' : '') + '>' + H(key) + '</td><td class="brst">' + (st && st !== 'idle' ? GL[st] + '<span>' + H((w || ST.WORD[st] || '').split('\n')[0]) + '</span>' : '') + '</td></tr>'; }).join('') + '</tbody></table>' + (add ? '<div class="act"><button class="bt sm" data-bradd="' + add[0] + '">' + H(add[1]) + '</button></div>' : '') + '</div>';
    let ov = q('#brparts'); if (!ov) { ov = document.createElement('div'); ov.id = 'brparts'; ov.className = 'xyt'; } const under = !rp && C.here() === A.stage && !q('#top').classList.contains('one') && innerWidth > 760 || q('#top>.topl>.lcol') ? q('#top .topl') : null; if (under) { if (ov.parentElement !== under) under.insertBefore(ov, q('.lcol', under)); } else if (ov.nextElementSibling !== q('#body')) q('#content').insertBefore(ov, q('#body')); if (ov._h !== h2) { ov._h = h2; C.keepFocus(ov, () => { ov.innerHTML = h2; }); }
  };
  /* the line over the page: where this is, the way back, the main action, the wiki pages of the topic. Below the page: the branch before and the next one */
  const bar = k => {
    const s = ST.SID[A.stage], foot = q('#brfoot'), old = q('#brbar'); const rp = /^r:/.test(A.node || '') ? 'r:' : ''; if (!k) { if (old) old.remove(); if (foot) foot.remove(); if (wide()) { const g = ST.TREE.find(x => x.stage === A.stage); table(g.kids, 'Branches of ' + s.n + '  ' + s.name, rp); return; } const x = q('#brparts'); if (x) x.remove(); return; }
    const o = C.brOf(k.id), act = k.res ? { label: 'Open in Model', run: () => { A.tab = 'model'; C.selectNode(k.id); } } : (viewOf(k.id) === DRY ? C.noJacketAct && C.noJacketAct() : viewOf(k.id) === BARE ? C.addStruct : C.structFix && C.structFix(k.id)) || o.act, why = act && !k.res && C.gated(k.id) && !/^4\.(1|13)$/.test(k.id) ? 'No cooling result' : act && act.off ? act.off() : '', busy = act && act.busy && act.busy();
    const html = '<button class="bt sm" id="brall">' + (k.res ? 'Results of ' : 'All of ') + s.n + ' ' + H(s.name) + '</button>' + (k.f.p ? '<button class="bt sm" data-brgo="' + rp + k.f.k.id + '">' + H(title(k.f.k)) + '</button>' : '') + '<b>' + H(title(k)) + '</b>' + (act ? '<button class="bt def" id="bract"' + (why || busy ? ' disabled' : '') + (why ? ' title="' + H(why) + '"' : '') + '>' + H(busy ? act.doing || 'Running' : act.label) + '</button>' + (busy && act.cancel ? '<button class="bt sm" id="brcancel">Cancel</button>' : '') + (why ? '<span class="hint' + (why.length > 60 ? ' why' : '') + '">' + H(why) + '</span>' : '') : '') + '<span class="sp"></span><span>Wiki:</span>' + viewOf(k.id).wiki.map(w => C.wk(w[0], H(w[1]))).join('');
    let el = old; if (!el) { el = document.createElement('div'); el.id = 'brbar'; el.className = 'brbar'; q('#content').insertBefore(el, q('#content').firstChild); }
    if (el._h !== html) { el._h = html; C.keepFocus(el, () => { el.innerHTML = html; }); q('#brall').onclick = () => (/^r:/.test(A.node || '') ? C.openResult(A.stage) : C.gotoStage(A.stage)); const b = q('#bract'), cn = q('#brcancel'); if (b) b.onclick = () => { act.run(); bar(k); }; if (cn) cn.onclick = () => { act.cancel(); bar(k); }; }
    const parts = k.f.p || o.list === false || [DRY, BARE].includes(viewOf(k.id)) ? [] : ST.partsOf(k.f.k); if (parts.length) table(parts, 'Parts of ' + title(k), rp, k.res ? null : o.add && [k.id, o.add.label]); else { const ov = q('#brparts'); if (ov) ov.remove(); }
    const all = order(k.id), i = all.findIndex(x => x.id === k.id), pv = all[i - 1], nx = all[i + 1], f = (pv ? '<button class="bt" data-brgo="' + rp + pv.id + '">\u2039 ' + H(title(pv)) + '</button>' : '<span></span>') + (nx ? '<button class="bt def" data-brgo="' + rp + nx.id + '">Next: ' + H(title(nx)) + ' \u203a</button>' : '');
    let e2 = foot; if (!e2) { e2 = document.createElement('div'); e2.id = 'brfoot'; e2.className = 'brfoot'; } if (q('#content').lastElementChild !== e2) q('#content').appendChild(e2); if (e2._h !== f) { e2._h = f; e2.innerHTML = f; }
  };
  document.addEventListener('click', e => { const bt = e.target.closest('button'), b0 = e.target.closest('[data-brgo]'), b = bt && b0 && bt !== b0 && b0.contains(bt) || e.target.closest('[data-wkgo]') ? null : b0, a = e.target.closest('[data-bradd]'); if (b) { if (!/^r:/.test(b.dataset.brgo) && A.tab !== 'model') A.tab = 'model'; C.selectNode(b.dataset.brgo); const t = q('#brbar b') || q('#chead'); if (t) { t.tabIndex = -1; t.focus({ preventScroll: true }); } } else if (a) { C.BR[a.dataset.bradd].add.run(); C.renderTree(); } });
  document.addEventListener('keydown', e => { if ((e.key === 'Enter' || e.key === ' ') && e.target.matches && e.target.matches('tr[data-brgo]')) { e.preventDefault(); C.selectNode(e.target.dataset.brgo); } });

  /* ---- the state of a branch in the tree: [state, why]. A reason of the stage belongs to the branches that hold its input or its topic ---- */
  const mine = (id, r) => { const v = viewOf(id), p = C.FLAG_.place(r.text), stage = (ST.find(id) || {}).stage; if (!v) return false; if (r.key) return v.rows.some(k => { const x = (C.ROWS[stage] || []).find(y => y.k === k); return x && C.rowKeyOf(x) === r.key; }); if (!p) return false; if (p.rows.some(k => v.rows.includes(k))) return true; return !(/\//.test(id) && p.rows.length) && v.wiki.some(w => w[0] === p.wk); };
  /* reasons that belong to certain branches only. The page of the stage shows all of them */
  const ABOUT = [[/^Yield factor/, /^5\.2(\/(hot|util))?$/], [/^The wall screen|^Wall screen NOT CHECKED/, /^5\.[2-4]/], [/^(Melan|Shakedown) ratio/, /^5\.2(\/bree)?$/], [/^Life /, /^5\.4(\/life)?$/], [/^(Proof|Burst) margin|^Pressure parts/, /^5\.(1|5|5\/proof)$/], [/^Buckling/, /^5\.5(\/buckling)?$/],
    [/^Creep/, /^5\.(4\/life|5|5\/creep)$/], [/^Three fires/, /^5\.4(\/fires)?$/], [/^Burnout margin/, /^4\.5(\/cool)?$/], [/^Chug/, /^6\.3(\/chug)?$/], [/^Overhang .*NOT CHECKED/, /^9\.1(\/over)?$/], [/^Print NOT CHECKED/, /^9\.1(\/|$)/], [/^(Rib|Channel|Liner)\b.*NOT CHECKED/, /^9\.1(\/walls)?$/],
    [/^Hot wall|^Spare (fuel|oxidiser) pressure/, /^(3\.|4\.([1-5]|7|13)(\/|$)|7\.1)/]];
  const about = C.aboutBranch = (id, r) => { const a = !r.key && ABOUT.find(x => x[0].test(r.text)); return a ? a[1].test(id) : mine(id, r); };
  C.FLAG_ = window.CAE_FLAG || { place: () => null };
  const WORST = ['fail', 'need', 'running', 'stale', 'warn'];
  C.branchState = id => {
    const f = ST.find(id), own = f ? one(id, f) : [null, '']; if (!f || f.p || own[0] === 'idle') return own;
    const all = [own].concat(ST.partsOf(f.k).map(x => { const [st, w] = one(x.id, ST.find(x.id)); return [st, w && st !== 'pass' ? x.label + ': ' + w : w]; })), bad = WORST.map(w => all.find(x => x[0] === w)).find(Boolean); return bad || all.find(x => x[0] === 'pass') || own;
  };
  /* why a branch has no result for the design as it is now, or ''. What a page still holds is then of the design before, so it gives no pass and no value */
  const NEEDS = /^(3\.2$|3\.3\/(design|best)|4\.(?!14$)|5\.|7\.1(\/|$))/, GEOM = /^4\.(3\/|13$|7$)/;
  C.noResult = id => { if (!NEEDS.test(id) || C.coolNone() && !/^[45]\./.test(id)) return ''; const m = C.coolFail(); return m ? 'No cooling result: ' + CAE_FIX.plain(m) : ''; };
  /* one gate for a refused design: a page that rests on the cooling run shows no card at all, only why and its inputs. The pages that hold the shape of the channels stay */
  const GATE = /^(3\.2$|3\.3\/(design|best)|4\.(?!14$)|5\.[1-5]|6\.(?!5$)|7\.|8\.[23]|9\.(1|4|5|6)|11\.)/, GSTAGE = ['cooling', 'structure', 'feed', 'make'];
  C.gated = id => { if (C.coolNone() || GEOM.test(id) || !(GATE.test(id) || GSTAGE.includes(id))) return ''; const m = C.coolFail(); return m ? 'No cooling result: ' + CAE_FIX.plain(m) : ''; };
  const SHUT = '\n' + LCOL + '>*,' + SIDE + '>*{display:none!important}';
  const cssOf = (k, v) => rules(A.stage, v) + (C.gated(k.id) ? SHUT : '');
  /* pages that work a result out on request do not carry the verdict of the steady run */
  const ASKED = /^(3\.3|4\.1[34]$|4\.6|4\.7)/;
  const one = (id, f) => {
    const g = f.g, v = viewOf(id), o = C.brOf(id), sg = g && C.state && C.state.stages[g.stage]; if (!sg) return [null, ''];
    if (sg.status === 'off' || sg.status === 'idle' && ST.SID[g.stage].optional) return ['idle', 'Off'];
    if (o.act && o.act.busy && o.act.busy()) return ['running', o.act.doing || 'Running'];
    const k = f.p || f.k, gap = ((typeof k.input === 'function' ? k.input(engine.cfg) : k.input) || []).filter(p => { const x = p.split('.').reduce((a, y) => (a == null ? a : a[y]), engine.cfg), r = (C.ROWS[g.stage] || []).find(y => y.path === p); return (x == null || x === '') && (!r || C.rowState(r) === 'need'); }); if (gap.length) return ['need', 'Needs ' + (typeof meta === 'function' && meta(gap[0]) && meta(gap[0]).label || gap[0].split('.').pop().replace(/_/g, ' '))];
    const none = GEOM.test(id) ? '' : C.noResult(id); if (none && !(ASKED.test(id) && /\//.test(id))) return ['fail', none]; if (!none && C.gated(id)) return [null, ''];      /* no tick on a page that shows nothing */
    if (GEOM.test(id) && C.coolFail() && (/channel width/i.test(C.coolFail()) ? /^4\.3\/w$/ : /channel (height|depth)/i.test(C.coolFail()) ? /^4\.3\/h$/ : /^$/).test(id)) return ['fail', C.coolFail()];      /* the page that holds the input to change */
    if (o.st) { const own = o.st(); if (own) return own; }
    if (ASKED.test(id) || GEOM.test(id) && C.noResult(id)) return [null, '']; if (sg.status === 'running') return ['running', 'Calculating']; if (sg.status === 'stale') return ['stale', sg.cause ? 'Changed: ' + sg.cause.label : 'An input has changed'];
    C.FLAG_ = window.CAE_FLAG || C.FLAG_; const rs = (sg.reasons || []).filter(r => about(id, r)), bad = rs.filter(r => r.st === 'fail'), all = bad.length ? bad : rs.filter(r => r.st === 'warn');
    if (all.length) return [bad.length ? 'fail' : 'warn', all.map(r => r.text).join('\n')];
    return v && v.ck && ['pass', 'warn', 'fail'].includes(sg.status) ? ['pass', 'Within the limits that are set'] : [null, ''];
  };
  /* a stage in the tree is as bad as the worst of its branches: a failed shutdown shows on 4 Cooling too */
  C.stageShown = (g, sg) => {
    if (!['pass', 'warn', 'stale'].includes(sg.status)) return [sg.status, sg.why || '']; const F = A.failedBr = A.failedBr || {}; let bad = null;
    for (const k of g.kids) for (const x of [k].concat(ST.partsOf(k))) {
      const [st, w] = one(x.id, ST.find(x.id)), name = ST.num(x.id) + ' ' + x.label + ': ';
      if (st === 'fail') { F[x.id] = w; bad = bad || name + w; }
      else if (F[x.id]) { if (['stale', 'running'].includes(st) || st === 'warn' && /NOT CHECKED/.test(w) || !st && /^[45]\./.test(x.id)) bad = bad || name + F[x.id] + ST.OLD; else delete F[x.id]; }      /* a branch that failed and has not run again is no better than failed */
    }
    return bad ? ['fail', bad] : [sg.status, sg.why || ''];
  };
  /* a stage that is off, or without its block, shows one card with the way in: the branch then shows the whole stage */
  const there = v => !v.secs.length || v.secs.some(x => { const e = q('#' + x); return e && !e.hidden; });
  /* a branch page holds only its own cards, so it opens at the top, with the menus in view */
  C.branchShown = () => !!css.textContent;
  /* pre: before the page of the stage is built, so that no card of another branch is on the screen for a moment and starts its work */
  let seen = null;
  C.applyBranch = pre => { if (A.cv && seen !== A.node && seen != null) C.cvisis.close(); seen = A.node; if (!pre && C.coolNone && C.coolNone()) C.coolStart.draw(); const k = kid(), t = k && (pre || there(viewOf(k.id))) ? cssOf(k, viewOf(k.id)) : !k && wide() ? wideRules(pre) + (C.gated(A.stage) ? SHUT : '') : ''; if (css.textContent !== t) css.textContent = t; C.place(); if (C.chipCard) C.chipCard(); bar(k); };
  C.branchBar = () => bar(kid());
  C.nodeMenu = id => {
    const o = C.brOf(id), f = ST.find(id), up = f && f.p ? C.brOf(f.k.id) : {}, v = viewOf(id), out = [], here = fn => () => { if (A.node !== id) C.selectNode(id); setTimeout(() => { fn(); C.renderTree(); }, 60); };
    const act = v === DRY && C.noJacketAct() || v === BARE && C.addStruct || o.act; if (act && !(act.off && act.off())) out.push({ t: act.label, f: here(act.run) }); if (o.add) out.push({ t: o.add.label, f: here(o.add.run) }); if (o.csv) out.push({ t: 'Save as CSV', f: here(o.csv) });
    if (o.menu) out.push(...o.menu()); if (f && f.p && up.lines) out.push(...up.lines(id)); if (v && v.wiki[0]) out.push(0, { t: 'Wiki', f: () => C.helpOpen(v.wiki[0][0]) }); return out;
  };
  /* the picture shows the field of the topic when the branch is opened. Another field can be picked after that */
  let at = ''; C.branchField = () => { const k = kid(), id = k ? k.id : A.stage; if (id === at) return; at = id; const f = k && viewOf(k.id).field; if (f && (C.FIELDS[A.stage] || []).some(x => x[0] === f)) A.field[A.stage] = f; };

  /* where the value that is missing is entered: in the table beside the picture, or on another branch */
  C.needWhere = () => {
    const k = kid(); if (!k) return 'Set the value in the table on the right.'; const v = viewOf(k.id), r = (C.ROWS[A.stage] || []).find(x => !x.head && !(x.hide && x.hide()) && C.rowState(x) === 'need'); if (v.form || r && v.rows.includes(r.k)) return 'Set the value in the table on the right.'; if (!r) return '';      /* the reason names a setting that no row here holds */
    const to = order(k.id).find(x => { const w = viewOf(x.id); return w && w.rows.includes(r.k); }); return to ? 'Set it on <button class="bt sm" data-brgo="' + to.id + '">' + H(title(to)) + '</button>' : '';
  };

  /* ---- the address ---- */
  let from = false;      // a change that came from the address does not write it
  const params = () => new Map(location.hash.replace(/^#/, '').split('&').filter(Boolean).map(p => { const i = p.indexOf('='); return i < 0 ? [p, ''] : [p.slice(0, i), decodeURIComponent(p.slice(i + 1))]; }));
  const address = () => {
    const p = params(), src = engine.s.src || {}; ['preset', 'design', 'stage', 'node', 'mode', 'emb'].forEach(k => p.delete(k));
    const out = []; if (src.kind && src.name) out.push([src.kind, src.name]);
    if (A.mode === 'test') out.push(['mode', 'test'], ['node', A.node]); else { out.push(['stage', A.stage]); if (A.node && A.node !== A.stage) out.push(['node', (/^r:/.test(A.node) ? 'r:' : '') + ST.slug(A.node.replace(/^r:/, ''))]); }
    return '#' + out.concat([...p]).map(([k, v]) => k + (v === '' ? '' : '=' + encodeURIComponent(v))).join('&');
  };
  const sync = () => { if (from || !window.__caeBooted) return; const a = address(); if (a === location.hash) return; history[location.hash ? 'pushState' : 'replaceState'](null, '', a); }; C.syncAddress = sync;
  C.openNode = async id => {
    id = (/^r:/.test(id) ? 'r:' : '') + ST.bySlug(id.replace(/^r:/, ''));
    if (/^r:/.test(id)) { if (A.mode === 'test') await C.setMode('design'); return C.openResult(id.slice(2)); }
    const test = /^T\d/.test(id), n = test || C.nodeOf(id); if (!n) return false;
    if (test) { if (A.mode !== 'test') await C.setMode('test'); if (A.frozen) C.selectNode(id); return true; }
    if (A.mode === 'test') await C.setMode('design');
    A.tab = /^ST\./.test(id) ? 'studies' : /^R\./.test(id) ? 'results' : 'model';
    if (ST.SID[id]) C.gotoStage(id); else C.selectNode(id);
    return true;
  };
  window.addEventListener('popstate', async () => {
    if (!window.__caeBooted) return; const p = params(), id = p.get('node') || p.get('stage'); if (!id) return;
    from = true; try { await C.openNode(id); } finally { from = false; }
  });

  /* an edit can bring an input or take it away, such as the tank temperature of N2O */
  const fi = C.fillInspector; C.fillInspector = (...a) => { const r = fi(...a), k = kid(); if (k && there(viewOf(k.id))) { const t = cssOf(k, viewOf(k.id)); if (css.textContent !== t) css.textContent = t; } return r; };
  const rc = C.renderContent; C.renderContent = () => { C.branchField(); C.applyBranch(true); document.querySelectorAll('#top>.topl>.lcol,#top>.topl>#banner').forEach(e => e.remove()); rc(); C.applyBranch(); sync(); };
  const rt = C.renderTree; C.renderTree = () => { rt(); if (kid() || wide()) C.branchBar(); };
})(CAE);
