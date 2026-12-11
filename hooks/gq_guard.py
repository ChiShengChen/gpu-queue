#!/usr/bin/env python3
"""PreToolUse guard: nudge heavy Bash commands into the gq queue.

Reads the hook payload on stdin and asks for confirmation when a session is
about to grab the GPU directly instead of going through the scheduler.
Escape hatches: prefix the command with `GQ_BYPASS=1`, or append `# nogq`.
"""
import json, os, re, sys

# Commands that mean "this is going to sit on the GPU for a while".
HEAVY = [
    r"\btorchrun\b",
    r"\bdeepspeed\b",
    r"\baccelerate\s+launch\b",
    r"\bCUDA_VISIBLE_DEVICES\s*=",
    r"\bpython3?\b[^|;&]*\.py\b",
    r"\bpython3?\s+-m\s+(?!pip\b|venv\b|json\.tool\b|http\.server\b|site\b|ensurepip\b)",
    r"/(?:env|envs)/[^/\s]+/bin/python3?\b[^|;&]*\.py\b",
    r"\bipython\b[^|;&]*\.py\b",
]
# ...unless it is plainly a quick check.
LIGHT = [
    r"^\s*gq\b", r"\bgq\s+(run|submit)\b",
    r"\bGQ_BYPASS\s*=\s*1\b", r"#\s*nogq\b",
    r"\bpython3?\s+-c\b",
    r"--help\b", r"(^|\s)-h(\s|$)", r"--version\b",
    r"\bpip\b", r"\bconda\s+(list|info|env)\b",
    r"\bpython3?\s+setup\.py\b",
    r"--dry[-_]run\b",
]


def decide(cmd):
    for pat in LIGHT:
        if re.search(pat, cmd):
            return None
    for pat in HEAVY:
        if re.search(pat, cmd, re.IGNORECASE):
            return pat
    return None


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0
    if payload.get("tool_name") != "Bash":
        return 0
    cmd = (payload.get("tool_input") or {}).get("command", "")
    if not cmd.strip() or not decide(cmd):
        return 0

    # Keep the suggestion copy-pasteable: single-quote the whole thing for `bash -c`.
    quoted = cmd.replace("'", "'\\''")
    suggestion = f"gq run -g 8G -- bash -c '{quoted}'"

    reason = (
        "This machine's GPU is shared by many agent sessions, so GPU work goes "
        "through the gq scheduler instead of starting directly.\n\n"
        "Claude: re-run it as a scheduled job instead, adjusting -g to the VRAM this "
        "actually needs (-g 4G small model, -g 12G big; --cpu-only if it never touches "
        "the GPU, -x if it needs the whole card):\n\n"
        f"  {suggestion}\n\n"
        "`gq run` blocks and streams output exactly like the plain command, it just waits "
        "for the VRAM to be free first. Use `gq submit` instead to queue it and move on.\n\n"
        "Approve this prompt to run it unscheduled anyway (or add `# nogq` to the command "
        "to skip this check next time)."
    )
    json.dump({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "ask",
        "permissionDecisionReason": reason,
    }}, sys.stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
