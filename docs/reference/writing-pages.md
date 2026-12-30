# Writing wiki pages

The wiki is built with MkDocs from the Markdown files in `docs/`. Build it with the command the checks use, which stops on any warning.

```bash
mkdocs build --strict
mkdocs serve            # preview while you write
```

## Text

- Write for an engineer who has not used the software. Explain a term the first time it appears, or link to [Symbols](symbols.md).
- Say what is true now. The history of a model goes in a short table at the foot of its page.
- Keep one idea to a sentence. Do not use semicolons in running text.
- State a result with its number, its unit and what it was compared with.
- Never remove a stated limitation, a failed check or an UNVALIDATED label unless the evidence has changed.
- Give an uncertainty only when it comes from held-out measurements or from the source of the data.
- Do not copy text or figures from papers. Cite them, and draw figures from the data.
- Take examples and screenshots from the demo engine. A page about starting a design uses one that New engine made.

## A theory page

Use these headings in this order. Leave one out only when there is nothing to say.

| Heading | Contents |
|---|---|
| Summary table | from the `facts` block, see below |
| Introduction | two or three sentences on what the model predicts and what depends on it |
| Equations | numbered, each introduced by a sentence, with a symbol table that gives units |
| Assumptions and valid range | what is assumed, the limits, and what the software does outside them |
| Use in the software | config fields, defaults and result names |
| Verification | checks that the code solves the equations |
| Validation | comparisons with measurements, or a statement that there are none |
| References | the generated list |
| Change history | dates and what changed |

Long tables of results go on their own page under Validation, with a summary on the theory page.

The summary table comes from the front matter. `features` takes ids from [Feature status](../status/index.md), and the rank and its evidence are read from there. Every page under `docs/models` needs at least one, or the build fails. Add a row to `docs/status/features.csv` if none fits, then run `python tools/status_table.py`.

```yaml
---
facts:
  Predicts: Heat flux from the gas to the wall
  features: [H01, H06]
  Known error: Over-predicts by 1.2 to 2.9 times on air data
  Not covered: UNVALIDATED for LOx and alcohol above 26 bar
  Used in: "[Cooling stage](../guide/cooling.md), `bsep run`"
  Code: "`bsep_sim/heat/bartz.py`"
---
```

## Pages written from the code

[Commands](commands.md), [Design file](design-file.md) and [Hand calculations](../verification/hand-calcs.md) are written by a script. Change the code or the script, then run it. A test fails when one of the first two is out of date. [Worked examples](../models/worked-examples.md), below its first line of dashes, is written by `python -m bsep_sim.validation.examples docs`, and [Feature status](../status/index.md) by `python tools/status_table.py`.

```bash
python docs/tools/reference_tables.py
python -m bsep_sim.validation.handcalc docs
```

## Equations, sources and figures

Write inline maths as `\( ... \)` and displayed maths as `\[ ... \]` with a `\tag{1}` for its number.

Cite a source with its key from `docs/references.bib` in square brackets, as in `[@bartz1957simple]`. Put `<!-- references -->` where the list should appear. Check a new entry against its DOI record before adding it.

The build fails when a page under `docs/models` cites nothing. A page that only describes a tool can say why in its front matter, as in `no_source: "the page describes a file format"`. The reason is shown on the page. A theory page always needs a source.

Diagrams and plots are SVG files that take their colours from the app. Give the image the class `diagram` and the build sets it into the page, where it follows light and dark mode. Links inside it are written as `models/page.md` and are checked like any other.

```markdown
![What the picture shows](../img/diagrams/engine-map.svg){.diagram}
```

App pictures go in `docs/img/app/`. Use the whole window for an overview, and crop to the cards that the text is about everywhere else. A click opens the picture at full size.

Three scripts in `docs/tools/` make the images again. Run them from the repository root, and look at every image before committing it.

```bash
python docs/tools/diagrams.py             # labelled diagrams, from the demo engine
python docs/tools/figures.py              # plots, from the data files
python docs/tools/screenshots.py          # app screenshots, from the demo engine
```

`browser.py` drives Chrome for the screenshot script. The screenshot script also prints the numbers quoted in the [walkthrough](../guide/walkthrough.md), to compare with its text. `figures.py validation` prints the table for the [validation overview](../verification/index.md) with the plot.

## Colours, stages and symbols

The wiki has no colours of its own. `docs/tools/app_style.py` reads the colours, stage names, stage icons, status marks and logo from the app when the wiki is built. Change them in `bsep_sim/web/cae/` and both follow. `docs/assets/wiki.css` uses them by name and adds only the darker greys for dark mode, which the app does not have.

A page that belongs to a stage says so in its front matter. It then gets that stage's icon and accent colour, and the row of links between the stage's pages.

```yaml
---
stage: cooling
---
```

These short codes put a symbol of the app in the text.

| Write | To get |
|---|---|
| `:stage-cooling:` | :stage-cooling: the icon of a stage |
| `:mark-pass:`, `:mark-warn:`, `:mark-fail:` | :mark-pass: :mark-warn: :mark-fail: a status mark |
| `:icon-play:` | :icon-play: any other icon of the app |
| `:app-channels:` | :app-channels: a place in the app |

The names of places in the app are all in `docs/tools/app_places.csv`, so a change of the menus or the tree is one edit there. Do not type them in the text of a page. A test compares the file with the app.

## Addresses

Published addresses are kept working, because the app and other sites link to them. Group pages in the `nav` section of `mkdocs.yml` and leave the files where they are. When a heading changes, put the old address above the new one.

```html
<a id="old-heading"></a>
```

When a rewrite removes headings, list their addresses under `moved:` in the front matter. An old link then goes to the heading that took over the text, or to the top of the page if you give a plain list.

```yaml
moved:
  new-heading: [old-heading, older-heading]
```

`:rank-H01:` puts the rank of a row of the status table in the text.

## Check the wording

```bash
python docs/tools/wording.py
```

This lists long dashes, semicolons, bold words that stand in for a heading, "X, not Y" phrases and sentences of more than 45 words. A test runs it on every page. Source notes are checked for long dashes only, and the pages written from the code are skipped.

```bash
python docs/tools/app_wording.py
```

This does the same for the text of the program: labels, messages, warnings, option help and the report. It reads the strings of the Python and JavaScript files and leaves out comments, docstrings and code. Write two sentences where a semicolon would go.

## What the build checks

The build fails when it finds any of these.

- A link inside the wiki to a page or heading that does not exist.
- A link from the app to a page or heading that has gone.
- An address in `docs/tools/published.txt` that has gone.
- A citation key or a feature id that is unknown.
- A theory page that cites no source.
