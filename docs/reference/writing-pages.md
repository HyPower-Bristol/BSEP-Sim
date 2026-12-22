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
- Take examples and screenshots from the demo engine.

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

The summary table comes from the front matter. `features` takes ids from [Feature status](../status/index.md), and the rank is read from there.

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

## Equations, sources and figures

Write inline maths as `\( ... \)` and displayed maths as `\[ ... \]` with a `\tag{1}` for its number.

Cite a source with its key from `docs/references.bib` in square brackets, as in `[@bartz1957simple]`. Put `<!-- references -->` where the list should appear. Check a new entry against its DOI record before adding it.

Figures that need a light and a dark version are saved as `name-light.svg` and `name-dark.svg`, and both are placed on the page. The style sheet shows the right one.

Three scripts in `docs/tools/` make the images again. Run them from the repository root, and look at every image before committing it.

```bash
python docs/tools/figures.py              # plots, from the data files
python docs/tools/screenshots.py          # app screenshots, from the demo engine
```

`browser.py` is the part they share for driving Chrome. The screenshot script also prints the numbers quoted in the [walkthrough](../guide/walkthrough.md), to compare with its text.

## Addresses

Published addresses are kept working, because the app and other sites link to them. Group pages in the `nav` section of `mkdocs.yml` and leave the files where they are. When a heading changes, put the old address above the new one.

```html
<a id="old-heading"></a>
```

## What the build checks

The build fails when it finds any of these.

- A link inside the wiki to a page or heading that does not exist.
- A link from the app to a page or heading that has gone.
- An address in `docs/tools/published.txt` that has gone.
- A citation key or a feature id that is unknown.
- A theory page with a summary table that cites no source.
