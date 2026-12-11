<h1 align="center">gpu-queue</h1>

<p align="center">
  <b>One GPU, twenty-four cores, a dozen AI agents all starting a training run at once. Make them queue.</b><br>
  A job scheduler for one shared workstation: a single Python file, nothing to install, with a live dashboard.
</p>

<p align="center">
  <a href="README.md">繁體中文</a> · <b>English</b>
</p>

<p align="center">
  <a href="LICENSE"><img alt="license: MIT" src="https://img.shields.io/badge/license-MIT-blue"></a>
  <img alt="Python 3.8+" src="https://img.shields.io/badge/python-3.8%2B-3776AB?logo=python&amp;logoColor=white">
  <img alt="platform: Linux" src="https://img.shields.io/badge/platform-Linux-555555?logo=linux&amp;logoColor=white">
  <img alt="GPU: NVIDIA" src="https://img.shields.io/badge/GPU-NVIDIA-76B900?logo=nvidia&amp;logoColor=white">
  <img alt="dependencies: none" src="https://img.shields.io/badge/dependencies-none-brightgreen">
  <img alt="themes: 12" src="https://img.shields.io/badge/themes-12-d6409f">
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#features">Features</a> ·
  <a href="#scheduling">Scheduling</a> ·
  <a href="#dashboard">Dashboard</a> ·
  <a href="#themes-and-scenes">Themes and scenes</a> ·
  <a href="#configuration">Configuration</a> ·
  <a href="ABOUT.md">Why it exists</a>
</p>

<p align="center">
  <img src="docs/images/hero.gif" alt="The gpu-queue dashboard, putting on its default look and its twelve themes one after another">
</p>

<p align="center">
  <img src="docs/images/scenes/flap.gif" width="32%" alt="the alert scenes of the 車站翻牌 theme">
  <img src="docs/images/scenes/temple.gif" width="32%" alt="the alert scenes of the 台灣廟宇 theme">
  <img src="docs/images/scenes/cat.gif" width="32%" alt="the alert scenes of the 貓咪日常 theme">
</p>

<p align="center">
  <sub>A job queued, done or failed, RAM nearly full, the machine about to go down: each plays a full-screen scene in the theme's own style.<br>
  Above: the station flap board, the Taiwanese temple and the cats. <a href="#every-themes-alert-scenes">All thirteen films</a> are further down.</sub>
</p>

---

gpu-queue is the thing that stops those runs colliding: jobs are submitted to its
one command, `gq`, instead of launched, and the daemon starts each one only when
the resources it asked for are genuinely free. A machine with several GPUs is
scheduled card by card.

```bash
gq run    -g 8G -- python train.py --epochs 100   # blocks and streams, like the bare command
gq submit -g 12G -n sweep -p 5 -- bash sweep.sh   # queue it and carry on
gq status          # GPU/CPU/RAM, the queue, and why each job is waiting
gq projects        # per-project progress and what is left
gq dash            # live dashboard, default http://127.0.0.1:8787
```

`gq run` is a drop-in replacement for the command you would have typed: same
stdout, same exit code, same environment — it just waits for the VRAM first.

## Features

<table>
  <tr>
    <td width="50%" valign="top">🎯 <b>A declaration protects the start; after that, measurement wins</b><br>Declared VRAM and cores are honoured for the first 30 / 15 minutes. After that a job's reservation shrinks toward what it really uses plus a margin, so what is held but unused goes back to the queue.</td>
    <td width="50%" valign="top">⚖️ <b>One daemon decides everything</b><br>Effective priority grows with the wait, so nothing starves; a big job that is blocked reserves what it needs, and the rest still backfill around it.</td>
  </tr>
  <tr>
    <td valign="top">🛡️ <b>The machine comes first</b><br>Every job runs at nice 10 and <code>oom_score_adj</code> 800. A watchdog samples RAM and VRAM every two seconds and, when the machine is about to run out, stops only the job that overshot its own declaration by the most.</td>
    <td valign="top">⏱️ <b>Progress and ETA in sight</b><br>Parsed straight from the job's own output (tqdm, <code>Epoch 12/50</code>, <code>[405/416]</code>), and every estimate says where it comes from.</td>
  </tr>
  <tr>
    <td valign="top">📊 <b>A live dashboard</b><br>Time series, declared against actual, per-project completion, and a curve of what every job held as it ran, beside its log.</td>
    <td valign="top">🎨 <b>Twelve themes</b><br>Each has its own lettering, frames, dials and cursor, and its own full-screen scenes for a job that is done or has failed.</td>
  </tr>
  <tr>
    <td valign="top">🤖 <b>Made for AI agents</b><br>It ships a Claude Code PreToolUse hook and a rules file: a session about to grab the GPU directly is stopped and pointed at the queue.</td>
    <td valign="top">🧩 <b>And the rest</b><br>Several GPUs are scheduled card by card; a whole batch can be waited on, cancelled or re-ranked at once; jobs cut off by a reboot are queued again.</td>
  </tr>
</table>

## Quick start

It needs Linux and Python 3.8 or newer, and `nvidia-smi` for the GPU side. No root, and nothing to `pip install`.

### 1. Install

```bash
git clone https://github.com/ChiShengChen/gpu-queue ~/gpu-queue && ~/gpu-queue/install.sh
```

That symlinks `gq` into `~/.local/bin` (and `gpu-queue`, the same command under its
long name) and hands the daemon to `systemd --user`; if `~/.claude` exists it also
installs the Claude Code guard hook and prints the settings snippet to enable it.
State lives in `~/.gq/`.
(One optional extra: `pip install --user python-xlib` enables click-to-focus — see below.)

### 2. Hand your commands to `gq`

Put `gq run` or `gq submit` in front of the command you would have typed, and declare
honestly what it needs:

```bash
gq run -g 8G -c 4 -m 16 -- python train.py          # 8 GB of VRAM, 4 cores, 16 GB of RAM
gq submit --cpu-only -c 8 -t 2h -- python prep.py   # never touches the GPU, about two hours
gq submit -x -n big-run -- python finetune.py       # the whole card, kept to itself
```

| flag | meaning | default |
|---|---|---|
| `-g 8G` / `--vram 8192` | VRAM to reserve | 4G |
| `--cpu-only` | never touches the GPU | — |
| `-x` | needs the whole card, and keeps it to itself while it runs | off |
| `-G 2` | how many GPUs; `-g` is then for each of them | 1 |
| `-c 4` | cores | 2 |
| `-m 16` | RAM in GB | 8 |
| `-p 5` | priority, higher runs first | 0 |
| `-t 90m` | expected duration, feeds the ETA | inferred |
| `-n sweep` | a short name for the job | — |

Then `gq status` shows the queue, `gq log -f <id>` follows a job's output, and `gq dash`
prints the dashboard's address.

### 3. Make the agents queue too

The scheduler was built for a fleet of agents working at once, in three layers
(the story is in [ABOUT.md](ABOUT.md)):

| layer | file | role |
|---|---|---|
| instructions | `docs/CLAUDE.md` | the rules every agent session loads automatically |
| enforcement | `hooks/gq_guard.py` | a PreToolUse hook that stops a session about to grab the GPU directly and points it at the queue |
| tool | `gq` | the command the model calls instead: submit, inspect, cancel, pause |

1. Copy `docs/CLAUDE.md` into `~/.claude/CLAUDE.md` (or merge it in) and change the machine it
   describes to your own.
2. Add the hook settings that `install.sh` prints to `~/.claude/settings.json`.

From then on, when an agent types a command that looks as if it will sit on the GPU
(`python train.py`, `accelerate launch`, setting `CUDA_VISIBLE_DEVICES` itself, …) without
going through `gq`, the hook stops it, asks for confirmation and offers the same command
rewritten as `gq run`. Quick checks (`python -c`, `pip`, `--help`) pass untouched; to run
something directly anyway, append `# nogq` to the command.

## The one idea worth stealing

**A declaration protects a job while it starts up; after that, measurement wins.**

Admission control on declared resources alone is easy to write and fails badly in
practice, because people over-declare. On the machine this was built for, jobs
declared 20 GB of VRAM and used none — one had been holding 4 GB for twelve hours
without ever touching the card — while 67 jobs queued behind them and the GPU sat
at 18% utilisation.

So `gq` keeps both numbers. A job's declaration is honoured for the first 30
minutes (VRAM) or 15 minutes (cores); after that its reservation shrinks toward
what it is *actually* using, plus a margin. Applying this recovered 12 GB and
unblocked an eleven-hour stall the moment it shipped. Usage outside the queue is
measured too, per-PID, so hand-run processes are subtracted rather than ignored.

## Scheduling

Order is **effective priority** (`-p`, plus one point per hour queued, so nothing
starves), then a **GPU-first tiebreak** when the card is idle — on a one-GPU box an
idle card costs more than an idle core — then the project with fewest jobs already
running, then first-come.

A blocked job at the front **dams** the queue after two minutes: the resources it
needs stop being handed to smaller jobs behind it, so a 20 GB run cannot starve
behind an endless stream of 4 GB ones. Only the front-most blocked job dams;
everything behind it still backfills into what the reservation leaves over, so a
CPU-only job keeps running while a GPU job holds the card. `gq status` names which
job is holding what.

**The whole card.** A job submitted with `-x` gets a card to itself: it starts when
no other job is on the card, and nothing else is started there while it runs. (Like
any reservation, it is given up if half an hour in the job holds no VRAM at all.)

**Several GPUs.** Each card is a pool of its own. `nvidia-smi` says which card every
process is on, so what a job holds, what runs outside the queue, the headroom, the
reclaim, the watchdog's floor and `max_gpu_jobs` are all reckoned card by card, and a
job goes to the card with the most room. `-G 2` asks for two cards at once: `-g` is
then the VRAM on each of them, `-x -G 2` takes both whole, and the job sees
`CUDA_VISIBLE_DEVICES=0,1`. `gq status` and the dashboard give every card a line, a
tile, its own history and a lane in the timeline.

**Batches.** A sweep is dozens of jobs, and the commands that take one id take a
batch too: `gq wait 42 43 44` blocks until all of them finish (exit 1 if any
failed), `gq wait --project X` until the project has nothing queued or running,
and `--session S` / `--match REGEX` select the same way. `gq cancel --project X
--queued` drops what has not started yet and leaves running jobs alone; `gq prio
5 42 43` re-ranks queued jobs. `gq retry 42 --fit` resubmits a finished job
declared at the peak it actually reached plus 20%, which is both the fix after a
watchdog kill and the fix for over-declaration.

## When the display shares the card

A consumer GPU has no priority control: compute kernels and the desktop's own
compositing contend for the same units. Saturating the card with training work
therefore starves X, the compositor and the browser — the machine looks frozen
while every process is in fact healthy and merely never gets a slice.

`max_gpu_jobs` caps how many GPU jobs run at once on a card. On a workstation that
doubles as a desktop, 2 leaves the display usable; on a headless box leave it at 0.

When the desktop is already unusable, `gq pause` hands the card back without
losing anything — it SIGSTOPs the process group, so the job keeps its memory and
its progress:

```bash
gq pause --gpu      # every running GPU job
gq resume --all     # put them back
```

Paused jobs still hold their reservation, so the scheduler will not start
replacements into the space just freed.

## Keeping the machine alive

The host this was written for had 46 OOM kills in a month, and the victims were
Chrome (31) and VS Code (13) — almost never the runaway training job. Electron and
Chrome raise their own `oom_score_adj` to volunteer as victims, so the kernel ate
the editor. `gq` inverts that:

- every job runs at **nice 10, ionice idle, `oom_score_adj` 800**, well above
  Chrome's 300, so batch work is the kernel's first target and the desktop stays
  responsive under full load;
- a **watchdog** samples real RAM and VRAM every two seconds. It does not enforce
  declarations while there is room to spare. It intervenes when free RAM drops under
  6 GB, when free VRAM drops under 512 MiB, or when **free RAM plus free swap** falls
  under 14 GB — that last one matters because once swap is exhausted `MemAvailable`
  overstates safety: there is no second line of defence left. It then kills one job,
  whichever overshot **its own declaration** by the most. If nobody overshot it takes
  the largest consumer, and if no job holds more than 1 GB it kills nothing and
  reports that the pressure is coming from outside the queue;
- with **`gq config crash_guard block`** nothing new starts while memory, the GPU or
  the disk is in trouble (see *Alerts* below), and RAM promised to jobs that are still
  loading is held back, so several big jobs submitted together cannot all count on the
  same free gigabytes. It is off by default.

There are **no hard limits**. cgroup v1 hosts give no user-level memory controller,
so `systemd-run -p MemoryMax=` is silently ignored (verified, not assumed). The
watchdog is the enforcement, which is why an honest `-m` matters.

## Progress and ETA

Estimates come from the first source that works, and the source is always labelled:

| label | source |
|---|---|
| `log` | parsed from your own output — tqdm, `Epoch 12/50`, `[405/416]`, `fold 3/5`; nested loops combined |
| `宣告` | what you passed to `-t` at submit time |
| `同模型×n` / `同組×n` / `同腳本×n` / `同專案×n` | median of past successful runs: of the same script, flags and model (`--model`, `--encoder`, `--backbone`, `--arch` or `--net`), then script+flags, then script, then project |
| `無可比歷史` | history exists but is nothing like this run (a `--pilot` run cannot predict a full sweep), so nothing is claimed |

Printing a counter is what makes a job estimable — `[{i}/{n}]` is enough. Queued
jobs also get a start time from a slot simulation; it ignores per-job resource
shape, so treat it as a floor.

## Dashboard

`gq dash`. Bound to loopback by default. The page is in Traditional Chinese (the command
line and the logs are in English); the labels quoted below are the ones on the screen.

![dashboard](docs/images/dashboard.png)

*The orange segment shows declared but unused VRAM. In this demo, all eight
execution slots are filled and 46 jobs are waiting.*

The dashboard opens on live jobs. The status buttons show running jobs and slot
capacity, the queue, or failures from the past 24 hours. Search and project
filters apply to the selected view. Open **資源趨勢** for the time series and project
statistics.

**Three cards sit on top**: GPU, CPU and RAM, each with a pie of how much is in use. The
CPU card also has a bar for every logical CPU, the two threads of a core side by side and
P-cores apart from E-cores; hover over one for its load, clock and temperature. If the
chip is slowing itself down because it is too hot, the card says so.

**Reaching it from a phone.** Setting `http_bind` to `0.0.0.0` works but puts every
job name, command and log on the local network with no authentication — the token
only gates cancel/retry, not reads. If the host is on a [Tailscale](https://tailscale.com)
tailnet, proxy it instead and leave `gq` on loopback:

```bash
gq config http_port 8790 && gq daemon restart
tailscale serve --bg --https=8445 http://127.0.0.1:8790
```

That gives an HTTPS URL reachable only by your own devices, with no firewall
change and no port exposed to the LAN. `tailscale serve status` lists what is
already published — pick a port that is free there, since re-using one silently
replaces the existing mapping. Never `tailscale funnel` this: it would publish the
dashboard, and every job log, to the open internet.

**Eight panels on one shared time axis**, with a crosshair that moves in all of them
at once:

- VRAM stacked by real / idle-reserved / external, then GPU utilisation and CPU
  utilisation (measured from `/proc/stat`, not loadavg, which inflates under I/O wait);
- memory in use, beside what the jobs declared and how much swap is gone, with a dashed
  line where the watchdog starts killing;
- I/O and memory pressure (PSI `some` from `/proc/pressure`);
- the temperature of the CPU and of the hottest card, with a mark along the top wherever
  the CPU was slowing itself down to cool off;
- running vs queued counts;
- the jobs themselves: a bar from start to end for each, GPU jobs in the lanes above and
  CPU-only ones below, a failed one in red, a cancelled one hollow, one still running
  ending in ▶. Hover a bar for the job, click it for its log.

Each panel names its own lines and what they read now. The pressure panel exists because
a job starved by something else hammering the disk looks healthy everywhere else: VRAM
held, log still moving, CPU within declaration. Only PSI, and the per-job GPU utilisation
in the table, show it.

![time series](docs/images/timeseries.png)

**Declared versus actual**, in three panels: VRAM, RAM and time. Every mark is a job,
the dashed line is a perfect declaration and the dotted one is half of it. Marks far
below are the reason the queue is long; marks above it, drawn as red diamonds, are the
reason something got killed or an ETA was wrong. The counts under each panel say how
many jobs stayed inside, went over, and used less than half. Click a mark for the job's
log. The project dropdown filters every chart here and the range buttons (24h / 7d /
30d / all) scope them.

![declared versus actual](docs/images/declared.png)

**What the period looked like**, six charts for the same range and project:

- GPU hours by project, with each project's declared-to-peak ratio, so a chronic
  over-declarer is one glance;
- GPU hours per hour, day or week: a row for the whole and one for each of the busiest
  projects;
- how jobs ended: completed above the line, failed and cancelled below it;
- what the failures were (the program's own error, never started, stopped by the
  watchdog, cut off by a reboot, vanished), each row opening the log of its latest case;
- how long jobs queued before they started: a histogram for each size of VRAM request,
  with its median and the wait nine in ten stayed under;
- a heat map of the week, hour by hour, of how much of the card was spoken for.

![charts](docs/images/charts.png)

**Per-project completion.** Done / running / cancelled / failed over the chosen
period, with the failure rate and the queue-clear estimate underneath, and a 🔔
that fires a browser notification when that project's queue drains.

![completion](docs/images/completion.png)

**Live tables** with progress and ETA per job, the failure reason inline so nobody
has to open a log to see what broke, peak-versus-declared for VRAM, cores and GPU
utilisation, a log drawer (search, more lines, the full file; tqdm's `\r` rewrites
collapsed to what a terminal would show), and pause / resume / cancel / retry
buttons. Rows are patched in place, keyed by id, so a 300-row queue is not rebuilt
every two seconds and a text selection survives the refresh. On a phone the
rows become cards with status, timing, **查看日誌**, and an actions menu.

A sweep shows up as one row per batch — jobs whose names differ only in digits are
folded together with "expand" and "cancel this batch" — and queued rows have
priority ▲▼. Filtering (by command, name, project or the submitting session) adds
two buttons: cancel every queued job that matches, and *notify me when these are
done*. "Load older" pages further back through the database than the recent list,
with the same filters. The queue shows the current scheduler gate, job-level
waiting reasons, and the earliest possible start from the slot estimate.
Finished jobs get *retry at peak*, which re-declares VRAM
and RAM from what the run actually reached plus 20% — the step a watchdog kill asks
for. The URL fragment carries the filters, ranges and the open job, so a reload
keeps them and a link to `#id=123` opens that job's log.

**The log drawer draws what the job held as it ran**: RAM and VRAM, a point every 30
seconds that stands for the most of that stretch, so a spike between two points still
shows, against the line of what the job declared. A leak is a slope, and a curve that
crosses the line turns red from there on. The watchdog writes the points
(`trace_every_sec`, kept for `trace_retain_days`), and a job's last stretch is written
when it ends, which is where a runaway shows.

![what a job held as it ran](docs/images/curve.png)

A running job on course to take several times what the same script took before is
flagged *N× slower than history* next to its ETA; together with the IO panel that
is usually the whole diagnosis. A job that names its model is only compared with past
runs of that model.

Two details earn their place. Each running row shows **how long since its log last
moved** — "is it stuck?" is the question people actually ask, and a job sitting at
99% that has printed nothing for an hour looks very different from one at 99% that
printed a second ago. A banner appears when the **GPU has been pegged long
enough to put the desktop at risk**. The phone-friendly button pauses GPU tasks
to reduce the compute load while preserving their VRAM allocations.

**Alerts.** When a job is queued, finishes or fails, when RAM is nearly full, or when the
machine may be about to go down, the page plays a short scene over the whole screen, in
the current theme's style, and leaves a card in the corner; the daemon also puts a
notification on its own desktop with `notify-send`, and on another computer the browser
shows one, once you allow it under the 🔔 button. The first job of a kind is announced at
once and those that follow within ten seconds go out together; the scene of a kind that
keeps coming back plays less and less often; and any click or key skips it without being
swallowed by it.

![alert scenes](docs/images/alerts.jpg)

That is one scene from each theme. All five of every theme play in the films under
[Every theme's alert scenes](#every-themes-alert-scenes).

"About to go down" means any of: memory within a hair of the watchdog's floor, the CPU
slowing itself down to cool off for most of five minutes, a GPU at 90 °C or no longer
answering, less than 10 GB left on the disk that holds `~/.gq` or on `/`, or a restart
that was not a clean shutdown. Each stays in a banner at the top of the page until it is
over or you wave it away.

The 🔔 button opens and shuts a bar at the top of the page, open at first on a wide
screen and afterwards wherever you left it. It has a tile for each kind of alert with two
switches, whether it plays a scene (per browser) and whether it is notified, by a card in
the corner and on the desktop (the `notify` setting), and a button that plays a sample;
the latest events fold out underneath. The page stays in use below it, so a sample can be
tried in one theme after another.
The batch and project watches above use the browser's own notifications and survive a
reload.

Over the LAN, actions need `http_token`: the 🔑 button stores it in the browser, and
the page says "read-only" until it has one.

The dashboard also minds where a request comes from. An action is refused unless the
page making it is the dashboard's own, so no other site open in the same browser can
cancel or re-run jobs; and a request that arrives under a name other than an address,
`localhost` or the machine's own gets no answer, which is what stops a page elsewhere
from pointing its own name at this port to read the queue. Behind a reverse proxy with
a name of its own, list that name in `http_hosts`.

**Clicking a project name raises that project's editor window.** With thirty
projects open, finding the right window is its own chore; a job already knows
which project it belongs to, and the editor puts that project's name in its
window title, so matching the two turns a hunt into a click. The daemon sends an
EWMH `_NET_ACTIVE_WINDOW` message (switching workspaces first if the window is
parked on another one). This needs `python-xlib` and a reachable `DISPLAY`;
without either it says so rather than silently doing nothing.

![tables](docs/images/tables.png)

## Themes and scenes

The menu at the top right picks a theme: the default, 昭和科幻管制室, 蒸氣龐克儀表,
復古電腦之夜, 萬博海報, 藍染夜, EVA 風, 中世紀奇幻, 水墨, 仙俠, 車站翻牌, 台灣廟宇 or 貓咪日常. All but the
default have their own colours, Chinese and Latin lettering, frames, buttons, tabs and scenery, their
own pies and core bars, their own mouse cursor (one object for the page, another over whatever can be
pressed), and their own alert scenes. The button beside it switches between light, dark
and following the system. Both are remembered per browser; `#theme=steam&scheme=dark` in the URL
overrides them for one visit (`control`, `steam`, `pc98`, `expo`, `indigo`, `eva`, `fantasy`, `ink`,
`xianxia`, `flap`, `temple`, `cat`).

![themes](docs/images/themes.jpg)

Light mode is a separate set of steps validated against the light surface, not an
automatic inversion:

![light mode](docs/images/dashboard-light.png)

### Every theme's alert scenes

Each film plays a theme's five scenes one after another over the demo page, with the plain
page in between: a job queued, a job done, a job failed, RAM nearly full, and the machine
about to go down.

<table>
  <tr>
    <td align="center"><img src="docs/images/scenes/default.gif" width="384" height="216" alt="the alert scenes of the default"><br>the default</td>
    <td align="center"><img src="docs/images/scenes/control.gif" width="384" height="216" alt="the alert scenes of 昭和科幻管制室"><br>昭和科幻管制室 · <code>control</code></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/images/scenes/steam.gif" width="384" height="216" alt="the alert scenes of 蒸氣龐克儀表"><br>蒸氣龐克儀表 · <code>steam</code></td>
    <td align="center"><img src="docs/images/scenes/pc98.gif" width="384" height="216" alt="the alert scenes of 復古電腦之夜"><br>復古電腦之夜 · <code>pc98</code></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/images/scenes/expo.gif" width="384" height="216" alt="the alert scenes of 萬博海報"><br>萬博海報 · <code>expo</code></td>
    <td align="center"><img src="docs/images/scenes/indigo.gif" width="384" height="216" alt="the alert scenes of 藍染夜"><br>藍染夜 · <code>indigo</code></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/images/scenes/eva.gif" width="384" height="216" alt="the alert scenes of EVA 風"><br>EVA 風 · <code>eva</code></td>
    <td align="center"><img src="docs/images/scenes/fantasy.gif" width="384" height="216" alt="the alert scenes of 中世紀奇幻"><br>中世紀奇幻 · <code>fantasy</code></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/images/scenes/ink.gif" width="384" height="216" alt="the alert scenes of 水墨"><br>水墨 · <code>ink</code></td>
    <td align="center"><img src="docs/images/scenes/xianxia.gif" width="384" height="216" alt="the alert scenes of 仙俠"><br>仙俠 · <code>xianxia</code></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/images/scenes/flap.gif" width="384" height="216" alt="the alert scenes of 車站翻牌"><br>車站翻牌 · <code>flap</code></td>
    <td align="center"><img src="docs/images/scenes/temple.gif" width="384" height="216" alt="the alert scenes of 台灣廟宇"><br>台灣廟宇 · <code>temple</code></td>
  </tr>
  <tr>
    <td align="center" colspan="2"><img src="docs/images/scenes/cat.gif" width="384" height="216" alt="the alert scenes of 貓咪日常"><br>貓咪日常 · <code>cat</code></td>
  </tr>
</table>

## Configuration

`gq config` lists everything; `gq config <key> <value>` changes one (the `http_*` ones
then need `gq daemon restart`). The knobs most worth knowing:

| key | default | meaning |
|---|---|---|
| `gpu_headroom_mb` | 768 | never hand out the last slice of VRAM |
| `vram_reclaim_after_sec` | 1800 | when measurement starts overriding the declaration |
| `cpu_reclaim_after_sec` | 900 | same for cores |
| `reserve_after_sec` | 120 | how long a blocked job waits before it dams the queue |
| `load_guard` | 3.0 | skip scheduling above `cores × this` |
| `watchdog_action` | `kill` | set to `warn` to observe without killing |
| `mem_floor_gb` | 6 | free RAM at which the watchdog intervenes |
| `crash_guard` | `warn` | set to `block` to start nothing new while the machine is in trouble |
| `notify` | `queued,done,failed,ram,danger` | which alerts leave a card on the page and pop up on the desktop |
| `max_running` | 8 | slot cap |
| `dash_links` | none | link buttons at the top of the dashboard, e.g. `"NAS=http://nas.local:8080"`; separate several with `;` |
| `http_hosts` | none | further names the dashboard answers to, as a reverse proxy gives it; addresses, `localhost` and the machine's own name always work |
| `recent_limit` | 99 | finished jobs kept in `gq status` and the dashboard |
| `max_gpu_jobs` | 0 | cap on concurrent GPU jobs on each card (0 = none); lower it if the desktop stutters |
| `requeue_on_reboot` | 1 | re-queue jobs that were running when the machine went down |
| `trace_every_sec` | 30 | how often each job's own RAM and VRAM are noted for the curve in its log drawer (0 = never) |
| `trace_retain_days` | 14 | how long those curves are kept |

## Surviving reboots

By default the daemon is started by the first `gq` command and lives until the
machine does. After a reboot nothing runs until someone types `gq`, so the
dashboard is dark and the queue stalls. `install.sh` therefore hands the daemon
to systemd:

```bash
gq daemon install     # ~/.config/systemd/user/gq-daemon.service + loginctl enable-linger
gq daemon status      # daemon running (pid …) / managed by systemd --user (enabled, active)
gq daemon uninstall   # back to start-on-first-command
```

The unit runs with `Restart=always`, so a crashed daemon is back within three
seconds, and `KillMode=process`, so `gq daemon restart` (which now goes through
`systemctl --user`) only replaces the scheduler: running jobs keep going and are
reconciled from their exit-code sentinels when it returns. Linger means the unit
starts at boot before any login.

On the way back up after a reboot the daemon notices every job whose start time
predates the boot. Those cannot still be running, whatever their recycled pid
says, so each is marked `failed` with the note `killed by a reboot; resubmitted
as #N` and a fresh copy, same settings and environment, is queued. Set
`requeue_on_reboot 0` to keep the old behaviour of just marking them failed. A job
whose directory is missing in the first quarter of an hour waits for it: the disk it
lives on may not be mounted yet.

## Layout

```
gq                  the whole scheduler — CLI, daemon, watchdog, HTTP dashboard
hooks/gq_guard.py   Claude Code PreToolUse hook: nudges GPU commands into the queue
docs/CLAUDE.md      the rules every agent session reads: copy it into ~/.claude/CLAUDE.md
docs/OFL.txt        licence and authors of the fonts embedded in gq
install.sh          symlinks, hook wiring, starts the daemon
ABOUT.md            why it exists, and what was measured on the way
~/.gq/              runtime state: SQLite, per-job logs, config (never committed)
```

`GQ_DIR` points the whole thing at a different state directory — useful for testing
scheduler behaviour without touching a live queue.

## Regenerating the screenshots and films

The images above are real renders of the real UI, but the data behind them is
invented — `docs/make_demo.py` seeds a scratch `GQ_DIR` with synthetic projects,
stubs the hardware probes so the numbers are reproducible, serves the dashboard,
and captures the crops, asking the page itself where each part lies.

```bash
python3 docs/make_demo.py --shoot     # regenerate the screenshots in docs/images
python3 docs/make_demo.py --hero      # film the piece at the top of this page: the dashboard in every look
python3 docs/make_demo.py --gifs      # film every theme's alert scenes into docs/images/scenes
python3 docs/make_demo.py --gifs cat eva   # ...or only those of the themes named
python3 docs/make_demo.py             # just serve the demo, to click around
python3 docs/make_demo.py --cards 4   # ...as a machine of four GPUs
```

For the films one headless Chrome is kept open and driven over the DevTools pipe. A scene is
started and stopped at once, then put a tenth of a second further for every frame, so a frame
shows exactly its moment however busy the machine is. Pillow shrinks the frames and writes the
GIF, in which a frame holds only what has changed. The piece at the top works the same way: a
look is stored once, and each frame of a wipe holds only the band that has just been uncovered.
`--shoot`, `--hero` and `--gifs` need Chrome or Chromium and Pillow; gq itself needs neither.

It never starts the scheduler loop, so the invented commands are never executed
and a live queue on the same machine is untouched.

## Known limitations

- Single-machine. No multi-node, no fair-share accounting across users.
- Several GPUs: a job can ask for a number of cards but not for a particular one, and
  the frozen-desktop warning cannot tell which card drives the display. This has so far
  run only against invented machines of two to four cards (`docs/make_demo.py --cards 4`),
  not on real multi-GPU hardware.
- Reclaim trades safety for throughput: a job that spends its first 30 minutes
  preprocessing and only then allocates 12 GB can find the space gone. Set
  `vram_reclaim_after_sec 0` to disable.
- The dashboard has no authentication beyond `http_token`.
- The dashboard's interface is in Traditional Chinese only.

## Maintaining this checkout

The repo is the single source of truth; the installed paths are symlinks into it,
so editing `gq` here changes what the daemon runs on the next `gq daemon restart`.

```
~/.local/bin/gq              -> <repo>/gq
~/.local/bin/gpu-queue       -> <repo>/gq
~/.claude/hooks/gq_guard.py  -> <repo>/hooks/gq_guard.py
```

## License

MIT, see [LICENSE](LICENSE). The fonts embedded in `gq` are under the SIL Open Font
License; their authors and the licence are in [docs/OFL.txt](docs/OFL.txt).
