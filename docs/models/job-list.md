---
no_source: "the page describes how the app runs calculations"
facts:
  Gives: Calculations that go on while you work on something else
  features: [X18]
  Command line: "`bsep jobs`"
  Code: "`bsep_sim/server/job_list.py`, tests in `tests/test_job_list.py`"
---
# Job list

A long calculation on a page stops when you change the design or close the page. A job in the list goes on. Several can wait in line, and you can cancel each one.

## In the app

Open **Tools**, **Jobs**. The upper table shows what the pages are calculating. The lower one is the job list.

1. Choose the kind of job, such as the design report or a test plan.
2. Press **Add for this design**. The job takes the design as it is on the screen now. Later changes do not reach it.
3. Work on, or close the page. The list is there again when you come back.

**Open** shows a report, or saves the result of another job as a file. When you run the same calculation on its page with the same settings, the result appears at once.

**Tell me when one ends** shows a message of your computer when a job is done or has failed. The browser asks you for permission first. The message area of the app shows it in any case.

## Rules

- Jobs run one after the other, so that one worker stays free for the page you are on. `bsep serve --workers 4` allows three at a time.
- **Cancel** stops a job at the next step of its calculation. If it does not stop within a few seconds, its process is ended.
- The list lives as long as the program does. Closing the app or `bsep serve` ends every job in it.
- A job with the same question as one that is waiting or running is not added twice.

## Kept results

The result of a finished job is kept in `runs/cache/jobs`. It is found again under a checksum of everything that it depends on:

- the task and its settings
- the design with every default filled in
- the content of the files that the design reads
- the data tables and the code of the software

If any of them changes, the job is calculated again. So it is when a file that the result names, such as a report, was written again or is gone. The folder holds at most 300 results or 500 MB, and the oldest go first. You can delete it at any time.

## From the command line

The commands talk to an app or a server that is running on this computer.

```bash
bsep jobs add transient my_engine.yaml
bsep jobs list
bsep jobs result 1 -o transient.json     # waits until job 1 has ended
bsep jobs cancel 2
```

`bsep jobs add` takes any task of the [live server](live-server.md), with its settings as JSON after `--params`.
