# gpu-queue — a scheduler that a fleet of agents shares a workstation through

Reusable instructions, a tool, and an enforcement mechanism given to a model, so that
many concurrent agent sessions can share one GPU without destroying each other's work.

Three layers:

| layer | file | role |
|---|---|---|
| instructions | `docs/CLAUDE.md` | rules every agent session loads automatically |
| enforcement | `hooks/gq_guard.py` | a PreToolUse hook that intercepts a session about to grab the GPU directly and redirects it into the queue |
| tool | `gq` | the CLI the model calls instead: submit, inspect, cancel, pause |

Instructions alone do not survive contact with a dozen agents; the hook is what
makes the rule real, and the CLI is what makes following it cheaper than not.

## Why it exists, and what it measured

Built on a workstation with one RTX 3090 shared by agent sessions across ~30
research projects. Every design decision came from a measurement, not a guess:

- **The OOM victims were the wrong processes.** 46 kernel OOM kills in a month;
  the victims were Chrome (31) and VS Code (13), almost never the runaway
  training job. Chromium and Electron raise their own `oom_score_adj` to
  volunteer as victims. Jobs now run at `oom_score_adj` 800, inverting the order.
- **Declarations are not usage.** Jobs declared 20 GB of VRAM and touched none —
  one held 4 GB for twelve hours without a single CUDA allocation — while 67 jobs
  queued and the card sat at 18% utilisation. Reservations now decay toward
  measured usage after a grace period; applying that recovered 12 GB and cleared
  an eleven-hour stall immediately.
- **Free memory overstates safety when swap is exhausted.** The watchdog once sat
  idle at 12.8 GB "available" with swap 100% full and three jobs each well past
  their declaration. Headroom is now free RAM *plus* free swap.
- **A consumer GPU cannot prioritise the display.** Four CUDA processes held the
  card at 100% for 96% of a half-hour window and the desktop stopped repainting
  while every process remained healthy. Hence `max_gpu_jobs`, and `gq pause`,
  which SIGSTOPs a job to hand the card back without losing hours of training.

The dashboard exists to make the gap between declared and actual impossible to
ignore — see `docs/images/`.

## Notes

- Single Python file, standard library only, no root, no build step. The web UI
  is embedded in it; there are no external assets.
- Screenshots are real renders of the real UI driven by synthetic data —
  `docs/make_demo.py` seeds a scratch state directory and captures them, so
  nothing private appears.
