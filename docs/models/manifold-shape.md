---
stage: feed
facts:
  Gives: The smallest ring manifold that keeps the flows of the cooling channels even
  features: [H08]
  Known error: Too even by up to 1.4 points on two rings in 3-D CFD
  Not covered: UNVALIDATED. No tapered ring has been compared with CFD or a test
  Used in: "[Feed stage](../guide/feed.md), `bsep manifold`. Config `manifold_shape`"
  Code: "`bsep_sim/feed/manifold.py`, `bsep_sim/feed/manifold_cli.py`, tests in `tests/test_manifold_shape.py`"
---
# Jacket manifold shape

Finds the smallest ring manifold that keeps the flows of the cooling channels even.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

```bash
bsep manifold configs/demo_3kN_40bar.yaml                       # smallest ring for a 2 % spread
bsep manifold configs/demo_3kN_40bar.yaml --shape 6.3 1.75 2    # check one ring: side at a port, side midway, ports
```

<figure markdown>
![The ring side against angle and the flow of each channel](../img/app/feed-manifold.webp)
<figcaption>The ring that the app sizes for the demo engine.</figcaption>
</figure>

## <a id="shape"></a>Shape

The ring has a square section on the wall of the jacket end it feeds. Its area is largest at each port and falls linearly with angle to the point midway between ports. Ports sit midway between two channels. Three numbers fix a ring: the side at a port, the side midway and the number of ports.

The search takes each number of ports in turn. For a given ratio of the two sides it finds the smallest ring whose flow spread meets the target. It then moves the ratio to the smallest volume. Limits on the largest and smallest side hold throughout. The same target is also solved for a constant section, for comparison.

The flow spread is the largest channel flow less the smallest, over the mean. It is the larger of the two tee bounds below. The default target of 2 % is a choice and has no source.

The result is a list of side against angle, saved as `ring_section.csv` for CAD.

## <a id="spread"></a>Flow spread

The network is the one of the [manifold flow distribution](../verification/manifold-distribution.md), with a term for the changing section:

- At a channel the static pressure steps by \(\rho \, (u_1^2 - u_2^2)(1 - \gamma/2)\), with \(u_1\) and \(u_2\) the ring speed before and after it. \(\gamma\) is the share of the ring speed that the channel flow keeps. It is not known for a given corner, so 0 and 1 are both run. They are bounds and no uncertainty.
- Between channels the static pressure follows Bernoulli with the change of area, less friction from [@colebrook1939turbulent].
- A channel takes its jacket drop, from marches at 0.9, 1 and 1.1 times the flow, plus an entry loss of 0.5 and an exit loss of 1 dynamic head.

The far end of every channel is taken at one pressure, so one ring is sized at a time.

Slowing flow raises the pressure towards the far side of a constant ring. A taper holds the speed up and takes that rise away, and friction then works the other way.

## Checks

`tests/test_manifold_shape.py`:

| Check | Agreement |
|---|---|
| Constant ring against `heat/manifold.py`, 9 channels, both γ | 1e-9 of the mean flow |
| Constant ring without friction against rho v² (1 - γ/2)(1 - 1/N) over the slope of the channel loss, N channels from a port to the far side | 1 % |
| Tapered rings, γ = 1, no friction: p + rho u²/2 is the same at every channel | 0.4 % of rho v² |
| Smallest ring against a brute-force search of sides | no smaller ring found |

Two constant rings were run in 3-D CFD ([results](../verification/manifold-cfd-results.md)). Spread of the channel flows, settled runs on the finer mesh:

| Ring | CFD | This model, γ = 0 | γ = 1 |
|---|---|---|---|
| Square ring, 9 channels | 2.7 % | 1.4 % | 0.6 % |
| Demo engine ring, 24 channels | 2.0 % | 0.6 % | 0.3 % |

The pressure of the model was checked on the same rings. On the square one the 3-D flow needs 3.0 % more at the port than the model gives, and the check **failed** its limit of 2 %. The model leaves out the lost speed of the port jet and the uneven flow in a short branch. On the ring of the demo engine it is 2.6 %, inside its limit of 5 %. The card and `bsep manifold` show both.

The model is too even by up to 1.4 points on both, so the two γ rows do not bound the real spread. The model is not changed to fit. A ring that meets its target by less than 1.4 points is listed as NOT CHECKED, which includes every ring sized for a target of 2 %. No tapered ring has been compared with CFD or a test, so the spread is UNVALIDATED.

## Limits

- Port jets, swirl left in the ring by helical channels and the curvature of the ring are not modelled.
- Single-pass jackets only.
- The cooling march uses its own `cooling.manifold` block with constant sections. It does not read this shape.
- Wall thickness, print angle and weld access are not checked.

## References

<!-- references -->
