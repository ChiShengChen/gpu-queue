# Shared machine: schedule GPU work through `gq`

<!-- Copy this file into ~/.claude/CLAUDE.md, or whatever your agents read when a session
     starts, and put your own machine in the next sentence. -->
This workstation has **one GPU with 24 GiB of VRAM**, 24 cores and 125 GB RAM, and many
agent sessions across many projects use it at once. Starting a training run
directly is how two sessions end up OOM-ing each other, so heavy work goes
through the `gq` queue instead.

## The rule

Anything that loads a model onto the GPU, or pins cores for more than a minute,
gets submitted. Quick checks (`python -c`, `pip`, `--help`, `nvidia-smi`) do not.
A `PreToolUse` hook will stop and remind you if you forget.

```bash
gq run    -g 8G -- python train.py --epochs 100   # blocks + streams, like the bare command
gq submit -g 12G -n sweep -p 5 -- bash sweep.sh   # queue it and carry on
```

`gq run` is a drop-in replacement: same stdout, same exit code, it just waits for
the VRAM first. Use `gq submit` when the session should not sit and wait.

## Declaring resources honestly

The scheduler admits jobs by what they *declare*, so a wrong number is what
causes a collision.

| flag | meaning | default |
|---|---|---|
| `-g 8G` / `--vram 8192` | VRAM to reserve | 4G |
| `--cpu-only` | never touches the GPU | — |
| `-x` | needs the whole card, and keeps it to itself while it runs (large batch, unpredictable peak) | off |
| `-G 2` | how many GPUs, where the machine has several; `-g` is then for each of them | 1 |
| `-c 4` | cores | 2 |
| `-m 16` | RAM in GB | 8 |
| `-p 5` | priority, higher runs first | 0 |
| `-t 90m` | expected duration, feeds the ETA | inferred |

Rough guide: a small MLP or CNN 2–4G, a ViT or BERT-size model 8–12G, an LLM
fine-tune or diffusion training `-x`. If you genuinely do not know, measure once
with `-x`, read the peak off `gq status`, then declare that plus ~20%.

## How the queue is ordered

One daemon decides everything, so submitting never races another session.
Order is: **effective priority** (your `-p` plus one point per hour already
spent queued, so nothing starves), then the project with fewest jobs already
running, then first-come.

A blocked job at the front of the queue **reserves** what it needs after two
minutes, and jobs behind it stop being handed that resource — otherwise a 20G
run would wait forever behind a stream of 4G ones. Jobs blocked on a *different*
resource still backfill, so a CPU-only job runs even while a GPU job is holding
the card. `gq status` says which job is holding what.

Practical upshot: **declare what you need and let it wait.** Splitting a big run
into small pieces to sneak past the queue makes your own job slower, not faster.

## What stops the machine dying

The machine this was written for had 46 OOM kills in 30 days and the victims were **chrome (31)
and VS Code (13)** -- almost never the training job that caused it. Electron and
Chrome raise their own `oom_score_adj` to volunteer as victims, so the kernel ate
the editor while the runaway job kept going. `gq` inverts that:

- every job runs at **nice 10, ionice idle, `oom_score_adj` 800**, well above
  Chrome's 300 -- so batch work is now the kernel's first target, and the desktop
  stays responsive under full load;
- a **watchdog** samples each job's real RAM and VRAM every 2s. It does *not*
  enforce your declaration while there is room to spare. Only when free RAM drops
  under 6 GB (or free VRAM under 512 MiB) does it kill one job -- the one that
  overshot **its own declaration** by the most. If nobody overshot, it takes the
  largest consumer, and if no job holds more than 1 GB it kills nothing and says
  the pressure is coming from outside the queue;
- with `crash_guard` set to `block`, nothing new starts while the machine is in trouble. A
  job noted `held, machine in trouble: …` is fine: leave it queued, and do not run it
  outside `gq`.

A killed job says why, and `gq retry <id> --fit` resubmits it declared at the peak it
reached plus 20%. To watch without killing:
`gq config watchdog_action warn`.

**Note there are no hard limits.** A cgroup v1 host gives no user-level
memory controller, so `systemd-run -p MemoryMax=` is silently ignored there.
The watchdog is the enforcement, which is why an honest `-m` matters.

## Right-sizing your declaration

`gq status` shows the **peak** each job actually reached, with `!` when it went
past what it declared. Check it once and fix your numbers -- over-declaring is
not the safe choice: it idles the card and makes everyone queue behind resources
nobody is using.

## Your environment comes with the job

A job runs with **the environment of the session that submitted it** -- the conda
env you had activated, your `PATH`, `PYTHONPATH`, `LD_LIBRARY_PATH`, everything.
So `gq run -- python train.py` uses the same `python` as running it directly; you
do not need absolute interpreter paths (they still work fine).

Only the resource variables are overwritten: `CUDA_VISIBLE_DEVICES` is set to the
card the scheduler assigned -- or to no card at all for a `--cpu-only` job, so it
cannot end up on the GPU by accident -- and `OMP_NUM_THREADS` / `MKL_NUM_THREADS`
to the cores you declared with `-c`.

## When a job fails

`gq log <id>` shows the traceback. Check the **exit code** first, it tells you
whose fault it is:

- `exit_code=1` (or any positive number) -- your program raised. A real bug, not
  the queue. Fix it and `gq retry <id>`.
- a job that is **running but barely moving** -- `gq status` and the dashboard show
  each job's own GPU utilisation and an "N× slower than this script's history"
  flag. Both usually mean something outside the queue is hammering the disk (the
  dashboard's IO-wait panel shows it); gq jobs run `ionice idle` and yield to it.
- `exit_code=-9` with a `killed by watchdog` note -- the machine ran out and your
  job was the biggest overshooter. Raise `-m` / `-g` to the peak it reached and
  resubmit.

## Progress and ETA

`gq status` and the dashboard show how far along each running job is and roughly
how long is left. To be told when a batch is done instead of polling, use
`gq wait` (above) or the dashboard's 🔔 on a project / on a filtered set of jobs.

The estimate comes from the first of these that works, and the source is always labelled so you know how much to trust it:

1. **`log`** -- parsed straight out of your own output: a tqdm bar, `Epoch 12/50`,
   `[405/416]`, `fold 3/5`. Nested loops are combined. This is the accurate one, so
   **printing a counter makes your job estimable** -- `[{i}/{n}]` is enough.
2. **`宣告`** -- what you passed to `-t` at submit time (`-t 90m`, `-t 2h30m`).
3. **`同模型×n` / `同組×n` / `同腳本×n` / `同專案×n`** -- median of past successful runs,
   matched first on script+flags+model (what `--model`, `--encoder`, `--backbone`, `--arch`
   or `--net` names), then script+flags, then script name, then anything in the project.
   A wide match with a small `n` is a weak guess.
4. **`無可比歷史`** -- there is history, but it is nothing like this run (a `--pilot`
   run cannot predict a full sweep), so no number is claimed.

Queued jobs also show roughly when they will start, from a slot simulation. It
ignores per-job CPU/VRAM shape, so treat it as a floor.

## Everything else

```bash
gq status          # GPU/CPU/RAM + queue, one shot
gq top             # same, live
gq list [--all]    # jobs
gq log -f 42       # follow output
gq cancel 42       # queued -> dropped, running -> whole process tree killed
gq cancel --project X --queued   # drop a whole batch; also --session S, --match REGEX
gq wait 42 43 44   # block until all of them finish; exit 1 if any failed
gq wait --project X              # block until the project has nothing queued or running
gq retry 42        # resubmit with the same settings
gq retry 42 --fit  # ...re-declared from the peak it reached (+20%): use after a watchdog kill
gq prio 5 42 43    # re-rank queued jobs
gq dash            # dashboard URL (default http://127.0.0.1:8787)
gq config          # tunables; `gq config <key> <value>` changes one
```

The daemon starts itself on the first `gq` command. Jobs run under `setsid` in
their own process group with `CUDA_VISIBLE_DEVICES` and `OMP_NUM_THREADS` set
from what they declared. Logs live in `~/.gq/logs/<id>.log`.

## Escape hatches

Append `# nogq` to a command, or approve the hook's prompt, to run something
unscheduled. Fine for a one-line debug; not for a training run.
