---
no_source: "the page collects the design checks of the report"
facts:
  Gives: The design checks sorted by what failed and what is still open, and the subjects that the software does not check
  features: [V09]
  Command line: "`bsep safety-case`"
  Not covered: It gives no approval. Tests, hardware and people are outside it
  Code: "`bsep_sim/report/safety_case.py`, tests in `tests/test_safety_case.py`"
---
# Safety case page

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

!!! warning "This page gives no approval"
    It lists what the software checked on a design, what failed and what is not checked, for a review by people who know the hardware. It has no signature field, no score and no verdict on the design. A page without a failed row does not say that the engine may be built, pressurised or fired.

```bash
bsep safety-case configs/demo_3kN_40bar.yaml            # with the start-up and the residual band
bsep safety-case configs/demo_3kN_40bar.yaml --quick    # without them
```

In the app, open **Safety case** on the Results tab and press **Collect the checks**. The files are `safety_case.html`, `.md` and `.pdf`.

The page works nothing out. Each row is a row of the [design-checks table](design-report.md) of `bsep report`, with the same limit, value and status. The page sorts them by what is still open and adds what the table does not say.

## Order of the page

| Part | Status in the report | Meaning |
|---|---|---|
| Failed | FAIL | outside a limit |
| Not checked | NOT CHECKED, NOT RUN, NO DATA, and any status the page does not know | no result, good or bad, with the reason |
| Need a decision by a person | REVIEW, and a yield row that passes a required factor below 1 | the program has a value and no rule for it, or a rule that accepts yielding in every fire |
| Rest on an assumption | ASSUMED, RELIES ON LAYER, RELIES ON RESIDUAL | true only if the assumption is |
| Have no limit to compare with | INFO | a value alone |
| Inside their limit in the model | PASS | a statement about the model |

Nothing is drawn in a pass colour, on the page, in the PDF or in the app.

## What is added

- The report leaves some checks out when an input is missing. Here they are rows that read NOT CHECKED. They are the residual band without held residuals, the flow limits without `feed.mdot_fuel_max` and `feed.mdot_ox_max`, and each subject for which the design has no check at all.
- Eleven subjects without a check in the software are listed every time, for example ignition, joints and leaks, the part as made, and the people on site. The list is the program's own and is not complete. A hazard review has to add to it.
- Entries of the [verification registry](../verification/registry.md) that are failed, pending or blocked, and hand calculations that do not line up or were left out, are listed. Their number is in the first line.
- Every warning and note of the analysis is listed, the most serious first. Notes are included because some ask for hardware: a jacket closed at both ends needs relief after a few kelvin of heating, and the liner depends on its ribs and closeout.
- The page ends with the hash of the config, the version and revision of the code and the hash of the data tables.

## Hot-wall limit

The limit is the one of the report (`engine/wall_limit.py`). A design's own `limits.T_wg_max` applies when it is stricter than the value held for the liner. Otherwise the value of the material applies and the row says so.

## Options and exit code

With `--quick` the rows of the transient and the residual band read NOT CHECKED, and the first line names them, because a failure there would not be seen: the bulk boiling of the demo engine shows only in the full run. In the app this is the default, and a tick box adds them.

The exit code is 3 when a row is failed and 0 otherwise ([exit codes](design-report.md#exit-codes)). Code 0 means that no check failed. It is no approval. With `--strict` an open row gives 3 as well, and so does a row that needs a decision, except rows left out with `--quick`.

## Check

The rows are compared with the written report by a separate path: for each example engine `tests/test_safety_case.py` reads the Markdown file of `bsep report` and the Markdown file of the safety case, and finds every check of the first in the second, once, with the same value, limit and status.

| Demo engine, full run | Rows |
|---|---|
| Failed | 2 (bulk boiling in the transient, and a hot wall that yields at every fire) |
| Not checked | 16 (Reynolds number of the coolant, residual band, 8 pressure-part checks without their inputs or data, 3 pressure margins, two flow limits and the surge of a closing valve), and 11 subjects without a check |
| Need a decision, or rest on an assumption | 5 and 3 |

## Limits

- The subject of each row is set by the name of the check.
- Results of other pages, such as the high-frequency screen, the side loads and the feed system, are not carried here.
- The boiling check of the shutdown covers the time that was followed, `transient.t_after`, and its row says how long that is. Heat left in the wall can boil the coolant later than that.
- The page does not know what was tested. Measured results belong in the review beside it.
