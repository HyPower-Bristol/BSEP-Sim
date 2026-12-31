# Install

BSEP-Sim is a Python package with an app window. It runs on your own computer, and after the install it needs no internet. The install takes a few minutes, most of it downloading. New users can carry on with the [walkthrough](guide/walkthrough.md) afterwards.

| You need | Check it with |
|---|---|
| Python 3.12 | `python3.12 --version` |
| git | `git --version` |
| .NET 9 SDK, only for the CAD parts | `dotnet --version` |

On macOS and Linux you also need a Fortran compiler, because `rocketcea`, the package for the CEA code of NASA, is built on your machine. Windows gets it ready built.

| Machine | Before you start |
|---|---|
| macOS, Apple silicon | `brew install gcc` |
| macOS, Intel | `brew install gcc`. Homebrew compiles it from source on these machines, which can take over half an hour |
| Linux, x86 (Ubuntu, Debian) | `sudo apt-get install gfortran` |
| Windows, x86 | nothing more |
| Windows, ARM | install the 64-bit Intel (x64) build of Python 3.12. The ARM build cannot compile `rocketcea` |
| Linux, ARM | not supported. `feos`, which gives the transport properties of the fuel, has no build for it |

If the install stops with `Unknown compiler(s): [['gfortran'], ...`, the Fortran compiler is missing.

## Once per laptop

Run every command after the first from the `BSEP-Sim` folder.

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

4. Build the wiki that the app opens from its Help menu. This takes 5 to 10 seconds.

    ```bash
    .venv/bin/mkdocs build
    ```

5. Check that it works.

    ```bash
    .venv/bin/bsep run configs/demo_3kN_40bar.yaml
    ```

    The summary of the demo engine should show a `T_wg_max` of 1163, the peak hot-wall temperature in K.

    !!! note "The run ends with FAILED, and the installation works"
        The last lines are `FAILED: Shakedown, thermal and pressure stress`, the checks that were not made or need a decision, and `The calculation finished`. The wall of the demo engine yields at every fire, and the program reports that as a failed check with [exit code 3](models/design-report.md#exit-codes). A crash looks different: it says `bsep run:` and the name of an error, or `Traceback`, and ends with code 1 or 2.

Leave the folder where it is. The program reads its data and the wiki from there.

### Releases and updates

Step 1 installs the latest version on `main`. To install a release, clone its tag instead, for example `git clone --branch v0.1.0-alpha.1 https://github.com/HyPower-Bristol/BSEP-Sim.git`. The releases are listed at <https://github.com/HyPower-Bristol/BSEP-Sim/releases>. To update a clone of `main`, run `git pull`. To move a release clone to a newer release, run `git fetch --tags` and then `git checkout <tag>`.

### Windows

Use `py -3.12 -m venv .venv`, `.venv\Scripts\pip` and `.venv\Scripts\mkdocs`. The app window uses Edge WebView2, which ships with Windows 10 and 11.

### Linux

The app window needs GTK or Qt with its Python package. Without them `bsep app` stops with `You must have either QT or GTK`. Run `bsep serve` and open <http://127.0.0.1:8765/cae/> in a browser. It is the same app.

### Other set-ups

With [uv](https://docs.astral.sh/uv/), `uv venv --python 3.12` and `uv pip install -e ".[ui,desktop,docs,dev]"` do the same.

The detailed engine of the Full render look needs the `solid` extra: add it to the list, for example `.[ui,desktop,solid]`. The `dev` extra already includes its package.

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
| `bsep run CONFIG` | Command-line run of one design. Exit code 3 means that it was solved and a check failed ([exit codes](models/design-report.md#exit-codes)) |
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
| Linux, x86, Python 3.12 | Works: install, wiki, commands, and `bsep serve` with a browser (2026-12-22). `bsep app` needs GTK or Qt, see [Linux](#linux) |
