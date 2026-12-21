# Install BSEP-Sim on your laptop

BSEP-Sim runs locally: a Python package, a small server on your own machine and the app window. It works offline (at the stand too).

## Once per laptop

You need Python 3.12 and [uv](https://docs.astral.sh/uv/) (or plain `python -m venv` + pip).

1. Get the code: clone the BSEP-Sim repository to a normal folder on your laptop.
2. Make the environment in your home folder (never inside the repo on the shared exFAT drive):

    ```bash
    uv venv --python 3.12 ~/.venvs/bsep-sim
    ```

3. Install BSEP-Sim and the app window into it, from the repository folder:

    ```bash
    uv pip install --python ~/.venvs/bsep-sim/bin/python -e ".[ui,desktop,docs]"
    ```

4. Build the wiki the app opens from its Wiki button:

    ```bash
    ~/.venvs/bsep-sim/bin/mkdocs build
    ```

    The install is editable (`-e`): the data files and the wiki stay in the repository, and updates are a `git pull`.

Windows: use `%USERPROFILE%\.venvs\bsep-sim\Scripts\python.exe` in place of `~/.venvs/bsep-sim/bin/python`. The app window uses Edge WebView2, which ships with Windows 10 and 11.

## Every day

```bash
~/.venvs/bsep-sim/bin/bsep app
```

This opens BSEP-Sim in its own window. Closing the window stops everything.

| Command | What it does |
|---|---|
| `bsep app` | App window with BSEP-Sim/CAE |
| `bsep app --page /` | App window with the older interface |
| `bsep serve --port 8765` | Server only; open http://localhost:8765/cae/ in a browser |
| `bsep run CONFIG` | Command-line run of one design |
| `bsep --help` | All commands |

## Wiki inside the app

The wiki pages are built with MkDocs into `site/`. After pulling new docs:

```bash
NO_MKDOCS_2_WARNING=1 ~/.venvs/bsep-docs/bin/mkdocs build
```

(`bsep-docs` is a separate environment with mkdocs-material; create it the same way and `uv pip install mkdocs-material`.)

## Checked on

| Machine | Status |
|---|---|
| Mac, Apple silicon (M2), Python 3.12 | Works: install, `bsep app`, the window and the server (2026-12-18) |
| Windows 10/11 | Not checked yet: CoolProp, rocketcea and feos wheels, and the app window |
| Mac, Intel | Not checked yet |
