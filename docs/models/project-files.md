---
no_source: "the page describes a file format"
facts:
  Gives: One file with a design and all that belongs to it, and the earlier versions of a design
  features: [X05, X06, X08]
  Command line: "`bsep project`, `bsep versions`, `bsep report --zip`"
  Code: "`bsep_sim/project/`, tests in `tests/test_project_files.py`"
---
# Project files and versions

A project file is one zip that you can send or keep. It holds a design, the as-built engine, the test data, results and notes. The other person opens it and gets the same design with the files that it needs.

## Make a project file

In the app, open **File**, **Save as project file**. Choose the as-built engine and the test data, and write your notes. From the command line:

```bash
bsep project pack my_engine.yaml --hardware my_engine.hardware.yaml --measured fire1.csv --results runs/my_engine --notes notes.md
```

Before anything is saved, the app shows every file that goes in and your notes. On the command line the same list is printed, and `--list` prints it without writing the project.

`--report` works out the quick design report and puts it in. `--versions` adds the earlier versions of a design that was saved in the app. The file is called `NAME.bsep.zip` unless `-o` says otherwise. With a folder in place of a zip name, the same files go into that folder.

## Open a project file

In the app, use **File**, **Open project file**. The design is added to your saved designs and its files go to `data/uploads/projects/NAME`. If a name is taken, the new one gets a number. Nothing of yours is replaced.

```bash
bsep project show my_engine.bsep.zip              # what is in it, and the notes
bsep project open my_engine.bsep.zip -o my_folder # write it to a new folder
```

A design of an older version of the software is brought up to date while it is opened, and every change is listed ([file versions](schema.md)). A project from a newer version is refused.

## What is in it

| File | Content |
|---|---|
| `project.json` | the list of files, with the size and SHA-256 checksum of each |
| `design.yaml` | the design |
| `hardware.yaml` | the as-built engine |
| `measured/` | test data |
| `inputs/` | files that the design reads: a heat-load table of your own, or a measured start profile |
| `results/` | folders written by `bsep run`, `bsep report` and other commands |
| `versions/` | earlier versions of the design |
| `notes.md` | your notes |

A heat-load table that comes with the software is not packed, because every copy has it.

## What never leaves your computer

- **Folders.** The path of a file on your computer can hold your name. In the design and in results, every path is replaced by the name of the file.
- **Keys and passwords.** Each file, your notes and the names of the files are searched for them. If one is found, no project is written. The message names the file and the line, and does not repeat what was found.
- **Your own files.** Test data and notes are not changed. A path in them stops the project in the same way, and you take it out yourself.
- **Links and hidden files.** A link is refused, or left out of a results folder. The zip has no user name and no time of day in it.

The search looks for these forms, in text files of UTF-8, UTF-16 and UTF-32 and in the readable parts of binary files:

| Looked for | Forms |
|---|---|
| Folders | `/home`, `/Users`, `/data`, `/scratch`, `/mnt`, `/run/media` and the like, `C:\...`, `/c/Users`, `../../Users`, `\\server\share`, `smb://` and other network addresses, `%USERPROFILE%`, `$HOME`, and the folder of your own account |
| A value behind a word | password, passphrase, secret, token, credential, API key, access key or private key, also inside a longer name such as `DB_PASSWORD`, followed by `=`, `:` or "is", or alone on a line with the value on the next one |
| Keys that show what they are | private key blocks, tokens of GitHub, GitLab, Hugging Face, npm, PyPI, Google, Amazon and Slack, login tokens (JWT), and a login inside a web address |

A list like this always misses some. It cannot read a compressed part of a binary file, such as a PDF or a packed HDF5 table, and it does not look for names of people or for email addresses. So look at every file in the list, and at your notes, before you send the project.

An opened file is not trusted either. A name that leads out of the folder, a link, a file that was changed after saving, a zip that grows beyond 1 GB, and a design or an as-built engine that is not valid are refused before anything is written.

## Send a report

```bash
bsep report my_engine.yaml --zip
```

This writes `NAME_report.zip` beside the report folder, with the same search. `report.html` in it needs no other file. In the app, build the report and use **Download as one zip to send**.

A link that others can only read is not part of this. It needs a server on the internet, and the software runs on your own computer.

## Versions of a design

Each time you save a design in the app, that state is kept as a version. **File**, **Versions** lists them and shows what differs from the design on the screen.

- **Two tabs.** A design that was saved somewhere else since you opened it is not replaced. The app says so and lets you save yours under another name, save it on top as the newest version, or open the other one.
- **Open this version** puts it on the screen. Your saved file does not change until you save.
- **Go back to it** saves it as the newest version. The versions in between stay.

Nothing is saved twice when nothing changed. A file that you edited by hand is kept as a version too, at the next save. The versions lie in `designs/.history/NAME`. They follow the design when it is renamed or put in the trash.

```bash
bsep versions my_engine                 # list
bsep versions my_engine --diff 1 3      # what changed from version 1 to version 3
bsep versions my_engine --restore 1     # save version 1 as the newest one
```

Before two versions are compared, defaults are filled in. An entry that one file leaves out and the other writes with its default value is no difference, and `4.0e6` is the same as `4000000`.

## For developers

| Code | What it does |
|---|---|
| `project/bundle.py` | puts a project together, writes and reads the zip |
| `project/private.py` | finds and takes out folders, keys and passwords |
| `project/history.py` | versions of a design and the difference of two designs |
| `project/cli.py` | the commands |
| `server/project_routes.py` | the same for the app, and the routes of the [job list](job-list.md) |
