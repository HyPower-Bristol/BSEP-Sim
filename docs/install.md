# Install BSEP-Sim on your laptop

BSEP-Sim runs locally. It is a Python package, a small server on your own machine and an app window. It works offline, at the stand too.

## Once per laptop

You need Python 3.12 and git. Run every command from the repository root.

1. Clone the repository to a normal folder on your laptop.

    ```bash
    git clone https://github.com/HyPower-Bristol/BSEP-Sim.git
    cd BSEP-Sim
    ```

2. Make the environment.

    ```bash
    python3.12 -m venv .venv
    ```

3. Install BSEP-Sim and the app window into it.

    ```bash
    .venv/bin/pip install -e ".[ui,desktop,docs,dev]"
    ```

4. Build the wiki that the app opens from its Wiki button. This takes about 5 seconds.

    ```bash
    .venv/bin/mkdocs build
    ```

The install is editable (`-e`), so the data files and the wiki stay in the repository.

Step 1 installs the latest version on `main`. To install a release, clone its tag instead, for example `git clone --branch v0.1.0-alpha.1 https://github.com/HyPower-Bristol/BSEP-Sim.git`. The releases are listed at <https://github.com/HyPower-Bristol/BSEP-Sim/releases>. To update a clone of `main`, run `git pull`. To move a release clone to a newer release, run `git fetch --tags` and then `git checkout <tag>`.

On Windows use `py -3.12 -m venv .venv`, `.venv\Scripts\pip` and `.venv\Scripts\mkdocs`. The app window uses Edge WebView2, which ships with Windows 10 and 11.

With [uv](https://docs.astral.sh/uv/), `uv venv --python 3.12` and `uv pip install -e ".[ui,desktop,docs,dev]"` do the same.

On an exFAT drive, put the environment in your home folder because exFAT cannot hold one.

## Every day

```bash
.venv/bin/bsep app
```

This opens BSEP-Sim in its own window. Closing the window stops everything.

The commands below work as written once the environment is active: run `source .venv/bin/activate` (Windows: `.venv\Scripts\activate`) in each new terminal.

| Command | What it does |
|---|---|
| `bsep app` | App window with BSEP-Sim/CAE |
| `bsep app --page /` | App window with the older interface |
| `bsep serve --port 8765` | Server only. Open http://localhost:8765/cae/ in a browser |
| `bsep run CONFIG` | Command-line run of one design |
| `bsep --help` | All commands |

## PDF output

The report and the datasheet are drawn as PDF by matplotlib, which step 3 already installs. No browser, LaTeX or other program is needed, and there is nothing to set up.

| Command | Output |
|---|---|
| `bsep report CONFIG --pdf` | `report.html`, `report.md` and `report.pdf` in the report folder |
| `bsep report CONFIG --datasheet` | the report, and `datasheet.html` and `datasheet.pdf` on one page each |
| `bsep datasheet CONFIG` | the datasheet alone |

## Wiki inside the app

The wiki pages are built with MkDocs into `site/`. After pulling new docs, build again.

```bash
.venv/bin/mkdocs build
```

## Checked on

| Machine | Status |
|---|---|
| Mac, Apple silicon (M2), Python 3.12 | Works: install, `bsep app`, the window and the server (2026-12-18) |
| Windows 10/11 | Not checked yet: CoolProp, rocketcea and feos wheels, and the app window |
| Mac, Intel | Not checked yet |
