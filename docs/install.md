# Install BSEP-Sim on your laptop

BSEP-Sim runs locally. It is a Python package, a small server on your own machine and an app window. It works offline, at the stand too.

## Once per laptop

You need Python 3.12 and git. On macOS and Linux you also need a Fortran compiler, because the package for NASA's CEA code (`rocketcea`) is built on your machine. Windows gets it ready built.

| Machine | Before you start |
|---|---|
| macOS, Apple silicon | `brew install gcc` |
| macOS, Intel | `brew install gcc`. Homebrew compiles it from source on Intel Macs, which can take over half an hour. |
| Linux, x86 (Ubuntu, Debian) | `sudo apt-get install gfortran` |
| Windows, x86 | Nothing more |
| Windows, ARM | Install the 64-bit Intel (x64) build of Python 3.12. The ARM build cannot compile `rocketcea`. |
| Linux, ARM | Not supported. `feos`, which gives fuel transport properties, has no build for it. |

If the install stops with `Unknown compiler(s): [['gfortran'], ...`, the Fortran compiler is missing.

Run every command from the repository root.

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
| `bsep run CONFIG` | Command-line run of one design. Exit code 3 means that it was solved and a check failed ([exit codes](models/design-report.md#exit-codes)) |
| `bsep --help` | All commands |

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
