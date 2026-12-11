#!/usr/bin/env python3
"""Generate publishable screenshots from synthetic data.

The real dashboard is full of private project names and paths. This spins up the
same UI against a scratch GQ_DIR seeded with invented jobs, stubs the hardware
probes so the numbers are reproducible, and serves it for a screenshot pass.

    python3 docs/make_demo.py            # serve on http://127.0.0.1:8899
    python3 docs/make_demo.py --shoot    # ...and capture docs/images
    python3 docs/make_demo.py --gifs     # ...and film every theme's alert scenes into docs/images/scenes
    python3 docs/make_demo.py --gifs cat eva     # only those themes
    python3 docs/make_demo.py --hero     # ...and film the page in every look, one wiped in over another
    python3 docs/make_demo.py --cards 4  # serve it as a machine of four GPUs

Nothing here touches the live queue: it never starts the scheduler loop, so the
invented commands are never executed.
"""
import argparse, base64, html, importlib.util, json, math, os, random, re, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
PORT = 8899
random.seed(7)

ap = argparse.ArgumentParser()
ap.add_argument("--shoot", action="store_true", help="capture docs/images and exit")
ap.add_argument("--gifs", nargs="*", metavar="THEME",
                help="film the alert scenes of every theme, or of those named, into docs/images/scenes and exit")
ap.add_argument("--hero", action="store_true",
                help="film the page in every look, one after another, into docs/images/hero.gif and exit")
ap.add_argument("--cards", type=int, default=1, metavar="N",
                help="invent a machine of N GPUs; the pictures of the README are of a machine of one")
a = ap.parse_args()
CARDS = max(1, a.cards)

demo_state = tempfile.TemporaryDirectory(prefix="gq-demo-")
DEMO_DIR = demo_state.name
os.makedirs(os.path.join(DEMO_DIR, "logs"), exist_ok=True)
os.environ["GQ_DIR"] = DEMO_DIR
with open(os.path.join(DEMO_DIR, "config.json"), "w") as f:
    json.dump({"http_port": PORT, "max_running": 8}, f)

from importlib.machinery import SourceFileLoader   # `gq` has no .py suffix to infer from
_loader = SourceFileLoader("gqmod", os.path.join(REPO, "gq"))
gq = importlib.util.module_from_spec(importlib.util.spec_from_loader("gqmod", _loader))
_loader.exec_module(gq)                          # __main__ guard keeps the CLI dormant

# ---------------------------------------------------------------- fake hardware
# Numbers are chosen so the whole page stays self-consistent: declared totals fit
# inside the card, reclaim leaves a visible idle-reservation band, and cores do
# not go negative.
TOTAL = 24576
EXTERNAL = 2100
FAKE_PROCS = {}          # pid -> (pgid, vram_mb), and the card where that is not its job's first
CARD_OF = {}             # pgid -> the card its job was put on; with one card, that one
UTIL, TEMP = (71, 96, 38, 12), (74, 79, 63, 52)
WATTS, FAN = (318.4, 431.7, 176.2, 71.3), (62, 84, 41, 30)     # of 450 W, and % of full speed
def _card(pid):
    pgid, _, *card = FAKE_PROCS[pid]
    return card[0] if card else CARD_OF.get(pgid, 0)
gq.gpu_info = lambda: [{"index": i, "uuid": f"GPU-demo-{i}", "name": "NVIDIA GeForce RTX 4090", "total": TOTAL,
                        "used": sum(v[1] for p, v in FAKE_PROCS.items() if _card(p) == i) + EXTERNAL * (i == 0),
                        "util": UTIL[i % 4], "temp": TEMP[i % 4], "power": WATTS[i % 4], "power_limit": 450.0,
                        "fan": float(FAN[i % 4])} for i in range(CARDS)]
def _fake_gpu_procs(gpus):
    procs = {pid: {_card(pid): mb} for pid, (_, mb, *_) in FAKE_PROCS.items()}
    procs[4242] = {0: EXTERNAL}  # a process outside the queue, as on a real desktop
    return procs
gq.gpu_procs = _fake_gpu_procs
gq.pgid_of = lambda pid: FAKE_PROCS.get(pid, (None, 0))[0]
gq.gpu_proc_util = lambda: {7101: 92, 7102: 71, 7103: 6, 7104: 64, 7105: 88, 7106: 84}   # 7103 holds VRAM but barely computes
gq.sys_info = lambda: {"cores": 32, "load1": 29.4, "mem_avail_gb": 148.0,
                       "mem_total_gb": 256.0, "swap_free_gb": 27.5, "swap_total_gb": 32.0}
gq.cpu_model = lambda: "Intel Core i9-14900K"   # 8 P-cores of two threads + 16 E-cores = the 32 above
P_LOADS = [97, 34, 100, 58, 92, 12, 88, 41, 100, 66, 73, 29, 95, 8, 61, 37]
E_LOADS = [100, 84, 96, 100, 71, 62, 90, 55, 43, 78, 24, 67, 12, 38, 81, 5]
gq.cpu_info = lambda: {
    "busy": sum(P_LOADS + E_LOADS) / 32, "temp": 71.0, "throttled": False,
    "cores": [{"cpu": i, "core": i // 2, "kind": "P", "busy": b, "mhz": 5400 + 50 * (i // 4), "temp": 58.0 + i}
              for i, b in enumerate(P_LOADS)] +
             [{"cpu": 16 + i, "core": i, "kind": "E", "busy": b, "mhz": 4300, "temp": 60.0 + i // 4}
              for i, b in enumerate(E_LOADS)]}
CPU_NOW = {}
gq.cpu_cores_by_pgid = lambda pgids, min_interval=2.0: dict(CPU_NOW)
gq.daemon_pid = os.getpid                        # so the header shows the daemon as up

# --------------------------------------------------------------------- job data
NOW = time.time()
PY = "python train.py"

con = gq.db()
jid = 0
def add(project, name, state, *, vram=0, cpus=2, ram=8, peak_v=None, peak_r=None,
        started=None, finished=None, submitted=None, prio=0, pgid=None, exit_code=None,
        note=None, cmd=None, log=None, whole_card=0, expect=None, cards=None):
    global jid
    jid += 1
    if cards is None:               # one card, or the cards of the machine in turn
        cards = [jid % CARDS] if vram else []
    if pgid:
        CARD_OF[pgid] = cards[0] if cards else 0
    if submitted is None:           # sent in a while before it started, or two hours ago
        submitted = started - (3 + jid * 977 % (2400 if vram else 30)) if started else NOW - 7200
    con.execute(
        "INSERT INTO jobs (id,name,cmd,cwd,vram_mb,cpus,ram_gb,gpu_exclusive,priority,project,"
        "session,state,pid,pgid,gpu_index,exit_code,submitted_at,started_at,finished_at,"
        "log_path,note,peak_rss_mb,peak_vram_mb,expect_sec) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,'demo',?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (jid, name, cmd or f"{PY} --config configs/{name}.yaml", f"/work/{project}",
         vram, cpus, ram, whole_card, prio, project, state, pgid, pgid, cards[0] if cards else None,
         exit_code, submitted, started, finished,
         os.path.join(DEMO_DIR, "logs", f"{jid}.log") if log is not None else None,
         note, peak_r, peak_v, expect))
    if len(cards) > 1:
        con.execute("UPDATE jobs SET n_gpus=?, gpu_ids=? WHERE id=?",
                    (len(cards), ",".join(map(str, cards)), jid))
    if log is not None:
        with open(os.path.join(DEMO_DIR, "logs", f"{jid}.log"), "w") as f:
            f.write(log)
    return jid

LEAK = ("".join(f"step {i * 500:6d}  loss={2.4 - i * .06:.3f}  batches kept in memory: {i * 500}\n"
                for i in range(1, 25)) + "Killed\n")
TRACE = ("Traceback (most recent call last):\n"
         '  File "train.py", line 214, in <module>\n    main()\n'
         '  File "train.py", line 168, in main\n    loss = model(x, y)\n'
         "RuntimeError: mat1 and mat2 shapes cannot be multiplied (64x22 and 253x128)\n")

# ------------------------------------------------------------------ six weeks of history
# What the charts of a period are drawn from: when work came in, how long it queued and ran, how
# it ended, and what it used of what it asked for. It stops a day short of now, where the jobs
# written out by hand below take over.
#        project            names                                     -g MiB  -c  -m  a day  minutes  of -g  of -m
PAST = [("vision-pretrain", ("vit-base-in1k", "vit-small-aug", "vit-probe"), 6144, 4, 24, 5, 95, .84, .72),
        ("speech-finetune", ("w2v2-large-ft", "w2v2-base-ft", "asr-eval"), 8192, 3, 32, 3, 150, .12, .30),
        ("graph-nas", ("gnn-search", "gnn-pilot"), 3072, 3, 12, 7, 40, .85, .50),
        ("tabular-bench", ("gbdt-sweep", "gbdt-ablate", "tabnet-cmp"), 4096, 3, 16, 6, 16, .07, .31),
        ("rl-sweep", ("ppo-humanoid", "ppo-ant", "ppo-walker", "ppo-hopper"), 0, 6, 12, 9, 55, 0, .74),
        ("protein-lm", ("esm-ft", "esm-eval"), 16384, 6, 48, .8, 300, .93, .88),
        ("diffusion-xl", ("sdxl-lora",), TOTAL, 8, 64, .35, 420, .9, .8),          # asks for the whole card
        ("data-prep", ("shard-audio", "resize-in1k", "tokenize"), 0, 8, 24, 2, 25, 0, .55)]
QUEUED_MIN = {0: 4, 3072: 6, 4096: 9, 6144: 28, 8192: 75, 16384: 190, TOTAL: 320}   # the median wait by -g
BUSY = (1.0, 1.15, 1.25, 1.1, .95, .45, .3)                                          # Monday first
HOURS = (9, 10, 10, 11, 11, 13, 14, 14, 15, 16, 16, 17, 20, 21, 22, 22, 23, 23, 1)   # when work is sent in
MIDNIGHT = time.mktime(time.localtime(NOW)[:3] + (0, 0, 0, 0, 0, -1))
REBOOT = MIDNIGHT - 23 * 86400 + 15.7 * 3600
lognorm = lambda median, sigma: median * math.exp(random.gauss(0, sigma))
serial, card = {}, []                    # card: (start, end, MiB) of everything given room on it
def room(start, run, mb):
    """The first moment from `start` on when the card has `mb` free for the whole of `run`."""
    card[:] = [c for c in card if c[1] > start - 86400]
    while True:
        for t in [start] + [c[0] for c in card if start < c[0] < start + run]:
            live = [c for c in card if c[0] <= t < c[1]]
            if sum(c[2] for c in live) + mb > TOTAL:
                start = min(c[1] for c in live)
                break
        else:
            return start
for back in range(44, 1, -1):                                   # the oldest day first: ids run with time
    day = MIDNIGHT - back * 86400
    busy = BUSY[time.localtime(day + 43200).tm_wday] * (1.7 if back in (31, 30, 17, 9) else 1)
    sent = []
    for kind in PAST:
        for _ in range(int(kind[5] * busy + random.random())):
            sent.append((day + random.choice(HOURS) * 3600 + random.random() * 3600, kind))
    if back in (26, 12):                 # a sweep sent in and mostly withdrawn twenty minutes later
        sent += [(day + 21.2 * 3600 + i * 2, PAST[4] + ("withdrawn",) * (i >= 6)) for i in range(34)]
    for sub, (project, names, vram, cpus, ram, _, minutes, of_g, of_m, *withdrawn) in sorted(sent, key=lambda s: s[0]):
        stem = random.choice(names)
        serial[stem] = serial.get(stem, 0) + 1
        common = dict(vram=vram, cpus=cpus, ram=ram, submitted=sub, whole_card=int(vram == TOTAL))
        wait = (random.uniform(.3, 6) if not vram and random.random() < .8
                else lognorm(QUEUED_MIN[vram] * 60, 1.3))
        run = lognorm(minutes * 60, .55)
        start = room(sub + wait, run, vram) if vram else sub + wait
        if random.random() < .85:        # most say how long they expect to take, and most guess high
            common["expect"] = max(60, int(run * lognorm(1.45, .45) / 300 + 1) * 300)
        if start + run > NOW - 92000:
            continue
        r, how = random.random(), "done"
        if withdrawn or r < .02:
            add(project, f"{stem}-{serial[stem]}", "cancelled", note="cancelled while queued",
                finished=sub + (1200 if withdrawn else min(wait * .9, lognorm(1500, 1))), **common)
            continue
        if r < .032:
            add(project, f"{stem}-{serial[stem]}", "failed", exit_code=-1, finished=start,
                note=f"spawn failed: [Errno 2] No such file or directory: '/work/{project}/runs'", **common)
            continue
        if start < REBOOT < start + run:
            how, run = "reboot", REBOOT - start
        elif r < .055:
            how, run = "cancelled", run * random.uniform(.05, .6)
        elif r < .055 + (.24 if project == "tabular-bench" else .045):
            how, run = "error", min(run, lognorm(100, 1))
        elif project == "speech-finetune" and back in (33, 14):
            how, run = "watchdog", run * .4
        elif project == "data-prep" and back == 20:
            how = "vanished"
        if vram:
            card.append((start, start + run, vram))
        over_g, over_m = random.random() < .04, how == "watchdog" or random.random() < .04
        peak_v = min(TOTAL - 400, int(vram * max(.03, random.gauss(of_g, .05)) * (random.uniform(1.2, 1.9) if over_g and of_g < .5 else random.uniform(1.03, 1.2) if over_g else 1)))
        peak_r = int(ram * 1024 * max(.05, random.gauss(of_m, .09)) * (random.uniform(1.35, 1.6) if over_m else 1))
        if how == "watchdog":            # the one that had gone furthest past what it asked for
            peak_r = int(ram * 1024 * (1.2 + peak_r % 500 / 1000))
        if how in ("error", "cancelled"):
            peak_v, peak_r = int(peak_v * .6), int(peak_r * .5)
        add(project, f"{stem}-{serial[stem]}", {"done": "done", "cancelled": "cancelled"}.get(how, "failed"),
            started=start, finished=start + run, peak_v=peak_v or None, peak_r=peak_r,
            exit_code={"done": 0, "error": 1, "watchdog": -9}.get(how),
            log=TRACE if how == "error" else LEAK if how == "watchdog" else None,
            note={"cancelled": "cancelled by user", "vanished": "process vanished without an exit status",
                  "reboot": f"killed by a reboot; resubmitted as #{jid + 2}",
                  "watchdog": f"killed by watchdog: system RAM fell to 5.2G; used {peak_r / 1024:.1f}G "
                              f"against {ram:.1f}G declared. Re-declare and `gq retry {jid + 1}`."}.get(how),
            **common)

# running: two honest GPU jobs, two that declared far more than they touch,
# four CPU-only. Declared 21.5G, actually using 8.9G -- the gap is the point.
add("vision-pretrain", "vit-base-in1k-s1", "running", vram=6144, cpus=4, ram=24,
    peak_v=5200, peak_r=19000, started=NOW - 11200, pgid=9001,
    log="".join(f"Epoch {i}/60 loss={2.9-i*0.03:.3f} acc={0.31+i*0.009:.3f}\n" for i in range(1, 27)))
add("speech-finetune", "w2v2-large-ft", "running", vram=8192, cpus=3, ram=32,
    peak_v=980, peak_r=9800, started=NOW - 20400, pgid=9002,
    log="".join(f"[{i:3d}/416] conformer  libri  seed=42  WER=0.081  {2900+i*7:.1f}s\n"
                for i in range(390, 404)))
add("graph-nas", "gnn-search-w4", "running", vram=3072, cpus=3, ram=12,
    peak_v=2600, peak_r=6100, started=NOW - 7200, pgid=9003,
    log="".join(f"trial {i}/120 val_acc=0.7{i%9}\n" for i in range(1, 44)))
add("tabular-bench", "gbdt-sweep-a", "running", vram=4096, cpus=3, ram=16,
    peak_v=300, peak_r=5200, started=NOW - 5400, pgid=9004,
    log="".join(f"fold {i}/10 auc=0.7{i}1\n" for i in range(1, 7)))
add("rl-sweep", "ppo-humanoid-s0", "running", cpus=6, ram=12, peak_r=9100,
    started=NOW - 16200, pgid=9005,
    log="".join(f"[{i}/45] humanoid  ppo  s{i%5}  return={-40+i*1.6:.1f}\n" for i in range(1, 32)))
add("rl-sweep", "ppo-ant-s0", "running", cpus=5, ram=12, peak_r=7300,
    started=NOW - 3600, pgid=9006,
    log="".join(f"[{i}/45] ant  ppo  s{i%5}  return={12+i*2.1:.1f}\n" for i in range(1, 12)))
add("vision-pretrain", "vit-eval-harness", "running", cpus=3, ram=10, peak_r=4200,
    started=NOW - 2400, pgid=9007,
    log="".join(f"[{i}/220] eval shard {i}\n" for i in range(1, 61)))
add("speech-finetune", "asr-decode-dev", "running", cpus=2, ram=8, peak_r=3100,
    started=NOW - 1500, pgid=9008,
    log="".join(f"decoding {i}/3200 utts\n" for i in range(200, 1400, 100)))

FAKE_PROCS.update({7101: (9001, 5200), 7102: (9002, 980),
                   7103: (9003, 2600), 7104: (9004, 300)})
CPU_NOW.update({9001: 3.6, 9002: 2.1, 9003: 1.8, 9004: 1.2,
                9005: 5.4, 9006: 4.4, 9007: 2.6, 9008: 1.1})
if CARDS > 1:                        # and one that trains on two cards at once
    add("protein-lm", "esm-ft-ddp", "running", vram=8192, cpus=2, ram=48, peak_v=7400, peak_r=30100,
        started=NOW - 9000, pgid=9009, cards=[0, 1],
        log="".join(f"Epoch {i}/40 rank0 loss={1.9-i*0.02:.3f}\n" for i in range(1, 15)))
    FAKE_PROCS.update({7105: (9009, 7400, 0), 7106: (9009, 6900, 1)})
    CPU_NOW[9009] = 1.6

# finished work, including one project stuck on the same bug
for i in range(9):
    add("tabular-bench", f"gbdt-ablate-{i}", "failed", vram=4096, cpus=3, ram=16,
        peak_v=280, peak_r=4800, exit_code=1,
        started=NOW - 30000 + i * 900, finished=NOW - 29400 + i * 900, log=TRACE)
for i in range(14):
    add("vision-pretrain", f"vit-probe-{i}", "done", vram=6144, cpus=4, ram=24,
        peak_v=5100 + i * 20, peak_r=17000, exit_code=0, expect=5400,
        started=NOW - 90000 + i * 3000, finished=NOW - 86000 + i * 3000)
for i in range(6):
    add("speech-finetune", f"w2v2-probe-{i}", "done", vram=8192, cpus=3, ram=32,
        peak_v=940 + i * 30, peak_r=9400, exit_code=0, expect=7200,
        started=NOW - 70000 + i * 4000, finished=NOW - 64000 + i * 4000)
for i in range(4):
    add("rl-sweep", f"ppo-pilot-{i}", "done", cpus=8, ram=12, peak_r=8800, exit_code=0, expect=3600,
        started=NOW - 50000 + i * 2000, finished=NOW - 47000 + i * 2000)
for i in range(3):
    add("graph-nas", f"gnn-pilot-{i}", "done", vram=3072, cpus=3, ram=12,
        peak_v=2550, peak_r=5800, exit_code=0, expect=2700,
        started=NOW - 40000 + i * 2500, finished=NOW - 37000 + i * 2500)
for i in range(3):
    add("tabular-bench", f"gbdt-old-{i}", "cancelled", vram=4096, cpus=3, ram=16,
        started=NOW - 60000, finished=NOW - 59000, note="cancelled by user")
# the last few hours, which the timeline of the machine draws job by job
for i in range(6):
    add("vision-pretrain", f"vit-eval-{i}", "done", vram=6144, cpus=4, ram=24, peak_v=4900, peak_r=15000,
        exit_code=0, expect=2400, started=NOW - 21600 + i * 3300, finished=NOW - 19700 + i * 3300)
for i in range(5):
    add("speech-finetune", f"asr-score-{i}", "done", cpus=2, ram=8, peak_r=3300, exit_code=0, expect=3600,
        started=NOW - 20000 + i * 3900, finished=NOW - 17300 + i * 3900)
add("graph-nas", "gnn-search-w3", "cancelled", vram=3072, cpus=3, ram=12, peak_v=2500, peak_r=5600,
    started=NOW - 12600, finished=NOW - 9000, note="cancelled by user")
add("tabular-bench", "gbdt-sweep-0", "failed", vram=4096, cpus=3, ram=16, peak_v=290, peak_r=4700, exit_code=1,
    started=NOW - 7900, finished=NOW - 6500, log=TRACE)

# the queue: one big sweep plus stragglers
DAM = jid + 1
for i in range(34):
    add("rl-sweep", f"ppo-{['humanoid','ant','walker','hopper'][i%4]}-s{i}", "queued",
        cpus=6, ram=12, submitted=NOW - 5400 + i * 30,
        note=f"waiting for CPU (6 cores) · held so job #{DAM} can start")
for i in range(9):
    add("graph-nas", f"gnn-search-w{i+6}", "queued", vram=3072, cpus=3, ram=12,
        submitted=NOW - 3000 + i * 40,
        note="waiting for GPU (3072 MiB) · now holding resources for it")
for i in range(3):
    add("vision-pretrain", f"vit-base-in1k-s{i+3}", "queued", vram=6144, cpus=4, ram=24,
        prio=5, submitted=NOW - 1200 + i * 60, note="waiting for GPU (6144 MiB)")
QUEUED = 34 + 9 + 3
con.commit()

# what each job held as it ran: a curve to every job of the last two weeks, a point each half
# minute, shaped to reach the peaks written above. Memory climbs while the data loads and then
# breathes with the epochs, or keeps on climbing in a job that leaks; the card fills in one step.
def curve(job, start, end, peak_r, peak_v, leak):
    n, dice = max(1, int((end - start) // 30)), random.Random(job)
    load, beat = max(2, min(n // 3 + 1, int(4 + dice.random() * 16))), 6 + dice.random() * 30
    ram, card = [], []
    for i in range(n + 1):
        f, up = i / n, min(1.0, (i + 1) / load)
        ram.append(.25 + .75 * f ** 1.6 if leak else
                   .12 + up * (.74 + .08 * math.sin(i / beat) + .06 * f))
        card.append(min(1.0, .2 + up) * (.96 + .03 * math.sin(i / beat / .7) + .01 * f))
    return [(job, min(end, start + 2 + i * 30), int(peak_r * ram[i] / max(ram)),
             int((peak_v or 0) * card[i] / max(card))) for i in range(n + 1)]

for r in con.execute("SELECT id,note,started_at,finished_at,peak_rss_mb,peak_vram_mb FROM jobs "
                     "WHERE started_at >= ? AND peak_rss_mb IS NOT NULL", (NOW - 15 * 86400,)).fetchall():
    # (a day more than the two weeks, or the hour this is run at decides whether the job that leaked has a curve)
    con.executemany("INSERT OR REPLACE INTO job_samples VALUES (?,?,?,?)",
                    curve(r["id"], r["started_at"], r["finished_at"] or NOW, r["peak_rss_mb"],
                          r["peak_vram_mb"], (r["note"] or "").startswith("killed by watchdog")))
con.commit()
LEAKY = con.execute("SELECT max(id) FROM jobs WHERE note LIKE 'killed by watchdog%' AND id IN "
                    "(SELECT job_id FROM job_samples)").fetchone()[0]      # the curve that gets its picture

# utilisation history: a sweep lands, the queue spikes, then drains
for k in range(1500):
    ts = NOW - (1500 - k) * 15
    ph = k / 1500
    actual = 3000 + 6800 * ph + 500 * math.sin(k / 11)
    committed = actual + 3200 + 2600 * math.sin(k / 60) ** 2
    q = 4 + 52 * math.exp(-((k - 420) ** 2) / 2.2e5) if k > 180 else 3
    # a dataset conversion outside the queue hammers the disk for ~40 minutes
    io = 55 * math.exp(-((k - 1000) ** 2) / 8e3) + 2 + 1.5 * math.sin(k / 5)
    # the afternoon gets warm, and for a few minutes the CPU has to slow down to cool off
    heat = math.exp(-((k - 1150) ** 2) / 9e2)
    util, total = int(46 + 30 * ph + 14 * math.sin(k / 7)), TOTAL
    if CARDS > 1:                    # the same work shared out among the cards, card 1 the busiest
        share = [1.2 + math.sin(k / 90 + 2.1 * i) for i in range(CARDS)]
        by_card = [(ts, i, int(actual * w / sum(share)), int(committed * w / sum(share)), EXTERNAL * (i == 0),
                    TOTAL, int(min(100, 80 + 16 * ph + 4 * math.sin(k / 7)) if i == 1 else
                               max(0, 40 + 24 * ph * math.cos(i) + 16 * math.sin(k / 7 + 1.7 * i))),
                    round(57 + 15 * ph + 2 * math.sin(k / 13 + i) - 5 * (i != 1))) for i, w in enumerate(share)]
        con.executemany("INSERT OR REPLACE INTO gpu_samples VALUES (?,?,?,?,?,?,?,?)", by_card)
        UTIL = [c[6] for c in by_card]            # so each tile says what its curve ends at
        util, total = round(sum(c[6] for c in by_card) / CARDS), TOTAL * CARDS
    con.execute("INSERT OR REPLACE INTO samples (ts,gpu_actual,gpu_committed,gpu_external,"
                "gpu_total,gpu_util,cpu_committed,cpu_cap,load1,ram_avail,ram_committed,"
                "n_running,n_queued,cpu_busy,io_some,mem_some,swap_free,cpu_temp,gpu_temp,throttled) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (ts, int(actual), int(committed), EXTERNAL, total,
                 util, 26 + 3 * math.sin(k / 40), 30,
                 26 + 4 * math.sin(k / 33), 96 - 8 * ph, 140,
                 6 + (k > 300) + (k > 900),
                 int(QUEUED if k > 1440 else q),
                 round(74 + 20 * ph + 4 * math.sin(k / 9), 1),
                 round(max(0, io), 1), round(1.2 + math.sin(k / 50) ** 2, 1),
                 round(31 - 3.5 * ph - .4 * math.sin(k / 70), 2),
                 round(61 + 14 * ph + 3 * math.sin(k / 9) + 14 * heat, 1),
                 round(57 + 15 * ph + 2 * math.sin(k / 13)), round(46 * heat, 1) if heat > .05 else 0))
con.commit()
con.close()

# A scene started and stopped at once, so that it never plays by itself: `clock` then puts every one of its
# animations at the same moment. One moment makes its picture (#fx=done), one after another its film.
gq.DASH_HTML = gq.DASH_HTML.replace("</body>", """<script>
let cast=[];
async function hold(kind){
  playFx(kind,{kind,title:SAMPLE[kind][0],body:SAMPLE[kind][1],jobs:[]});clearTimeout(fxTimer);
  cast=document.getAnimations().filter(a=>fx.contains(a.effect.target));
  for(const a of cast)a.pause();
  while(fx.classList.contains("hold"))await new Promise(requestAnimationFrame)}   // the page shows it a few frames later
function clock(ms){
  for(const a of cast)a.currentTime=ms;
  return new Promise(drawn=>requestAnimationFrame(()=>requestAnimationFrame(drawn)))}
const pose=new URLSearchParams(location.hash.slice(1)).get("fx");
if(pose)setTimeout(()=>{hold(pose);clock(ALERTS[pose][1]*.6)},3000);
// where the parts of the page are, for whoever cuts the pictures
setTimeout(()=>{const span=e=>{const r=e.getBoundingClientRect();return [Math.round(r.top+scrollY),Math.round(r.bottom+scrollY)]};
  document.documentElement.dataset.parts=JSON.stringify({lists:span(document.querySelector(".jobnav")),drawer:span(document.querySelector(".dtools")),
    cards:[...document.querySelectorAll("#trends .card")].map(c=>[c.querySelector(".vztitle")?.textContent||"",...span(c)])})},6000)</script></body>""")

gq.start_http()
# start_http walks forward when the port is taken; screenshotting the configured
# port instead captured an unrelated service's directory listing.
for _ in range(50):
    try:
        with open(gq.PORT_PATH) as f:
            bound = int(f.read().strip())
        break
    except (OSError, ValueError):
        time.sleep(0.1)
else:
    sys.exit("dashboard did not come up")
url = f"http://127.0.0.1:{bound}/"
print(f"serving demo at {url}")
if not a.shoot and a.gifs is None and not a.hero:
    print(f"demo dashboard on {url}   (Ctrl-C to stop)")
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        sys.exit(0)

time.sleep(1.5)
CHROME = next((c for c in (shutil.which("google-chrome"), shutil.which("chromium"),
                           shutil.which("chromium-browser")) if c), None)
if not CHROME:
    sys.exit("no chrome binary found for --shoot, --gifs or --hero")
out = os.path.join(HERE, "images")
os.makedirs(out, exist_ok=True)
raw = {}
THEMES = [("control", "dark"), ("steam", "dark"), ("pc98", "dark"),
          ("expo", "light"), ("indigo", "dark"), ("eva", "dark"), ("fantasy", "dark"),
          ("ink", "light"), ("xianxia", "dark"), ("flap", "dark"), ("temple", "dark"),
          ("cat", "light"), ("cat", "dark")]
SCENES = [("control", "dark", "danger"), ("steam", "dark", "ram"), ("pc98", "dark", "done"),
          ("expo", "light", "done"), ("indigo", "dark", "danger"), ("eva", "dark", "failed"),
          ("fantasy", "dark", "queued"), ("ink", "light", "done"), ("xianxia", "dark", "danger"),
          ("flap", "dark", "queued"), ("temple", "dark", "done"), ("cat", "light", "failed")]

# ------------------------------------------------------------------ the alert scenes as films
# One Chrome is kept open and told what to do over the DevTools pipe: commands go in on its file 3 and
# answers come out on its file 4, each one JSON ended by a zero byte. A scene is started and stopped at
# once, then put a tenth of a second further for every frame, so a frame shows exactly its moment however
# busy the machine is. A film is a theme's five scenes one after another, with the plain page in between.
FILMS = [("default", "dark")] + [t for t in THEMES if t != ("cat", "dark")]
SHOT, FILM = (960, 540), (384, 216)      # the window the scenes play in, and the size the frames are kept at
STEP, REST, FUZZ = 100, 500, 12          # ms from frame to frame, ms more for the plain page; FUZZ: see gif()
class Browser:
    def __init__(self, tag):
        ask, mouth = os.pipe()
        ear, answer = os.pipe()
        self.proc = subprocess.Popen(
            ["bash", "-c", f'exec "$@" 3<&{ask} 4>&{answer}', "chrome", CHROME, "--headless", "--disable-gpu",
             "--no-sandbox", "--hide-scrollbars", "--disable-dev-shm-usage",
             f"--user-data-dir={DEMO_DIR}/chrome-{tag}", "--remote-debugging-pipe"],
            pass_fds=(ask, answer), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.close(ask)
        os.close(answer)
        self.mouth, self.ear, self.heard, self.asked, self.session = os.fdopen(mouth, "wb"), ear, b"", 0, None
        page = self.call("Target.createTarget", url="about:blank")["targetId"]
        self.session = self.call("Target.attachToTarget", targetId=page, flatten=True)["sessionId"]
        self.call("Emulation.setDeviceMetricsOverride", width=SHOT[0], height=SHOT[1], deviceScaleFactor=1, mobile=False)
    def call(self, method, **params):
        self.asked += 1
        self.mouth.write(json.dumps({"id": self.asked, "method": method, "params": params,
                                     **({"sessionId": self.session} if self.session else {})}).encode() + b"\0")
        self.mouth.flush()
        while True:                      # what it says unasked comes in between, and is let go
            while b"\0" not in self.heard:
                more = os.read(self.ear, 1 << 20)
                if not more:
                    sys.exit(f"chrome went away during {method}")
                self.heard += more
            said, self.heard = self.heard.split(b"\0", 1)
            said = json.loads(said)
            if said.get("id") == self.asked:
                if "error" in said:
                    sys.exit(f"{method}: {said['error']}")
                return said["result"]
    def js(self, code):
        """What that comes to in the page, waited for if it is a promise."""
        got = self.call("Runtime.evaluate", expression=code, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in got:
            sys.exit(f"the page threw at {code!r}: {json.dumps(got['exceptionDetails'])[:500]}")
        return got["result"].get("value")
    def close(self):
        self.call("Browser.close")
        self.proc.wait(timeout=30)

def show(browser, theme, scheme):
    """The demo page in that look, come to rest, with the bar of alert switches shut so more of it shows."""
    browser.call("Page.navigate", url="about:blank")     # or the page is only handed a new fragment
    browser.call("Page.navigate", url=f"{url}#scheme={scheme}" + f"&theme={theme}" * (theme != "default"))
    for _ in range(150):
        if browser.js("typeof state==='object'&&!!state&&document.readyState==='complete'&&document.fonts.status==='loaded'"):
            break
        time.sleep(.1)
    else:
        sys.exit(f"the demo page never came up for {theme}")
    browser.js("showAlerts(false)")
    time.sleep(1.5)                      # its pies and bars are drawn by now

def film(browser, theme, scheme):
    """Every frame of that theme's scenes, shrunk, and which of the frames open a scene."""
    show(browser, theme, scheme)
    frames, opens = [], []
    for kind in browser.js("Object.keys(ALERTS)"):
        opens.append(len(frames))
        browser.js(f"hold('{kind}')")
        for at in range(0, browser.js(f"ALERTS.{kind}[1]"), STEP):
            browser.js(f"clock({at})")
            shot = base64.b64decode(browser.call("Page.captureScreenshot", format="png")["data"])
            frames.append(Image.open(BytesIO(shot)).convert("RGB").resize(FILM, Image.BOX))
    browser.js("stopFx()")
    return frames, opens

def gif(frames, opens, path):
    """Frames to a GIF with one palette for the whole film, in which a frame holds only what changed.
    A pixel is drawn again once it lies more than FUZZ (of 255) from what is on the screen, or as soon as it
    has come to rest, so a slow fade costs little and nothing is left behind where it ends. The frame
    that opens a scene, which is the plain page, is drawn exactly and stays REST longer."""
    most = lambda one, other: (lambda r, g, b: ImageChops.lighter(ImageChops.lighter(r, g), b))(
        *ImageChops.difference(one, other).split())
    drawn = [frames[0]]
    for n in range(1, len(frames)):
        new = frames[n]
        if n not in opens:
            off = most(new, drawn[-1])
            at_rest = most(new, frames[n - 1]).point(lambda v: 255 * (v == 0))
            again = ImageChops.lighter(off.point(lambda v: 255 * (v > FUZZ)),
                                       ImageChops.darker(at_rest, off.point(lambda v: 255 * (v > 0))))
            new = Image.composite(new, drawn[-1], again)
        drawn.append(new)
    sheet = Image.new("RGB", (FILM[0] * 8, FILM[1] * 6))             # up to 48 frames from all over the film
    for n, im in enumerate(drawn[::-(-len(drawn) // 48)]):
        sheet.paste(im, (n % 8 * FILM[0], n // 8 * FILM[1]))
    palette = sheet.quantize(255, method=Image.Quantize.FASTOCTREE)  # the 256th colour means "as it was"
    flat = [im.quantize(palette=palette, dither=Image.Dither.NONE) for im in drawn]
    flat[0].save(path, save_all=True, append_images=flat[1:], loop=0, optimize=True, disposal=1,
                 duration=[STEP + REST * (n in opens) for n in range(len(flat))], palette=palette.getpalette()[:765])

# ------------------------------------------------------------------ every look in one film
# The page in the default look and in each theme, one wiped in over another, for the top of the README. A
# look is kept in 255 colours of its own, and a frame of a wipe holds only the band that has just been
# uncovered and leaves the rest of the screen as it was, so a look costs one picture however many steps
# bring it in. The last wipe brings the first look back, so the loop has no seam.
HERO, LEAN = (960, 600), 90              # the window the page is shown in; how far the edge of a wipe leans, px
WIPE, HOLD = 8, 1300                     # frames to a wipe, at 50 ms each; ms a look then stays
def hero(browser, path):
    browser.call("Emulation.setDeviceMetricsOverride", width=HERO[0], height=HERO[1], deviceScaleFactor=1, mobile=False)
    looks = []
    for theme, scheme in FILMS:
        show(browser, theme, scheme)
        shot = base64.b64decode(browser.call("Page.captureScreenshot", format="png")["data"])
        looks.append(Image.open(BytesIO(shot)).convert("RGB").quantize(255, dither=Image.Dither.NONE))
    (w, h), ease = HERO, lambda t: t * t * (3 - 2 * t)
    edge = [round(-LEAN + (w + 2 * LEAN) * ease(n / WIPE)) for n in range(WIPE + 1)]
    frames, held = [looks[0]], [HOLD]
    for look in looks[1:] + looks[:1]:
        for was, now in zip(edge, edge[1:]):
            band = Image.new("1", HERO, 0)
            ImageDraw.Draw(band).polygon([(was + LEAN, 0), (now + LEAN, 0), (now - LEAN, h), (was - LEAN, h)], fill=1)
            frame = Image.new("P", HERO, 255)            # 255: as it was
            frame.putpalette(look.getpalette())
            frame.paste(look, mask=band)
            frame.info["transparency"] = 255
            frames.append(frame)
            held.append(50)
        held[-1] = HOLD
    held[-1] = 50                        # the first look is back, and the first frame is what holds it
    frames[0].save(path, save_all=True, append_images=frames[1:], loop=0, disposal=1, duration=held)

if a.gifs is not None:
    unknown = sorted(set(a.gifs) - {theme for theme, _ in FILMS})
    if unknown:
        sys.exit(f"--gifs: no theme called {', '.join(unknown)}; there are {', '.join(theme for theme, _ in FILMS)}")
if a.gifs is not None or a.hero:
    from io import BytesIO
    from PIL import Image, ImageChops, ImageDraw
    browser = Browser("film")
if a.gifs is not None:                   # before the hero, which makes the window its own size
    os.makedirs(os.path.join(out, "scenes"), exist_ok=True)
    size = 0
    for theme, scheme in FILMS:
        if a.gifs and theme not in a.gifs:
            continue
        path = os.path.join(out, "scenes", f"{theme}.gif")
        gif(*film(browser, theme, scheme), path)
        size += os.path.getsize(path)
        print(f"  scenes/{theme}.gif  {os.path.getsize(path) / 1e6:.1f} MB", flush=True)
    print(f"wrote the films, {size / 1e6:.1f} MB in all, to {os.path.join(out, 'scenes')}")
if a.hero:
    hero(browser, os.path.join(out, "hero.gif"))
    print(f"  hero.gif  {os.path.getsize(os.path.join(out, 'hero.gif')) / 1e6:.1f} MB", flush=True)
if a.gifs is not None or a.hero:
    browser.close()
if not a.shoot:
    sys.exit(0)

def chrome(tag, scheme, fragment, height, how):
    return subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
                           "--disable-dev-shm-usage", f"--user-data-dir={DEMO_DIR}/chrome-{tag}",
                           f"--blink-settings=preferredColorScheme={scheme}",
                           f"--window-size=1440,{height}", "--virtual-time-budget=12000",
                           how, url + fragment], capture_output=True, check=True, text=True).stdout
def parts(fragment):
    """Where the parts of that page lie, as the page itself reports: nothing here knows its heights."""
    dom = chrome("parts", 0, fragment, 900, "--dump-dom")
    return json.loads(html.unescape(re.search(r'data-parts="([^"]*)"', dom).group(1)))
TRENDS, QUEUE, CURVE = "#view=running&trends=1", "#view=queued", f"#view=running&id={LEAKY}"
trend, queue, curve = parts(TRENDS), parts(QUEUE), parts(CURVE)
card = {name: (top, bottom) for name, top, bottom in trend["cards"]}
for scheme, tag, fragment, height in (
        (0, "dark", "", 900), (1, "light", "", 900),
        (0, "queued", QUEUE, queue["lists"][0] + 700),
        (0, "trends", TRENDS, max(b for _, b in card.values()) + 200),   # the window is some way taller than what it shows
        (0, "curve", CURVE, 900),
        *((0, t + s, f"#theme={t}&scheme={s}", 900) for t, s in THEMES),
        *((0, f"fx-{t}", f"#theme={t}&scheme={s}&fx={k}", 900) for t, s, k in SCENES)):
    raw[tag] = os.path.join(DEMO_DIR, f"{tag}.png")
    chrome(tag, scheme, fragment, height, f"--screenshot={raw[tag]}")
from PIL import Image
span = lambda first, last=None: (0, card[first][0] - 8, 1440, card[last or first][1] + 8)
CROPS = [("dark", (0, 0, 1440, 800), "dashboard.png"),
         ("trends", span("時序監控"), "timeseries.png"),
         ("trends", span("宣告 vs 實際"), "declared.png"),
         ("trends", span("各專案 GPU 佔用時數", "一週忙碌時段"), "charts.png"),
         ("trends", span("各專案完成度"), "completion.png"),
         ("curve", (512, 0, 1440, curve["drawer"][1] + 150), "curve.png"),
         ("queued", (0, queue["lists"][0] - 8, 1440, queue["lists"][0] + 600), "tables.png"),
         ("light", (0, 0, 1440, 800), "dashboard-light.png")]
for tag, box, name in CROPS:
    im = Image.open(raw[tag]).crop(box)
    if im.width > 1200:
        im = im.resize((1200, int(im.height * 1200 / im.width)), Image.LANCZOS)
    im.save(os.path.join(out, name), optimize=True)
    print(f"  {name}")
# one sheet of every theme, the default first, and one of an alert scene from each
for name, tags, cols in (("themes.jpg", ["dark", *map("".join, THEMES)], 2),
                         ("alerts.jpg", [f"fx-{t}" for t, _, _ in SCENES], 3)):
    w = (1200 - 12 * (cols - 1)) // cols
    h = w * 800 // 1440
    sheet = Image.new("RGB", (1200, -(-len(tags) // cols) * (h + 12) - 12), "#14161b")
    for n, tag in enumerate(tags):
        im = Image.open(raw[tag]).convert("RGB").crop((0, 0, 1440, 800))
        sheet.paste(im.resize((w, h), Image.LANCZOS), (n % cols * (w + 12), n // cols * (h + 12)))
    sheet.save(os.path.join(out, name), quality=88, optimize=True)
    print(f"  {name}")
print(f"wrote {len(CROPS) + 2} images to {out}")
