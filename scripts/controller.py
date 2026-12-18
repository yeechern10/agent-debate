"""Single moderator. Run from a linked worktree. JSON on stdin, JSON on stdout."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

T = Path(__file__).resolve().parents[1] / "templates"
D = Path("debate")
SIDES = ("A", "B")
CAP = {
    "opening": 1500,
    "challenge": 1000,
    "rebuttal": 800,
    "hybrid": 1000,
    "closing": 1500,
    "verdict": 2000,
}
SUMMARY = ("proposals", "verified", "disputed", "refuted", "concessions", "issues")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def filled(x):
    return isinstance(x, str) and bool(x.strip())


def dump(x):
    return json.dumps(x, indent=2, ensure_ascii=False, allow_nan=False) + "\n"


def digest(x):
    return hashlib.sha256(x.encode()).hexdigest()


def read(p):
    return p.read_text(encoding="utf-8")


def validate(body, template, kind=None, exception=None):
    require(filled(body), "missing text")
    parts = re.split(r"^## (.+)$", body, flags=re.M)
    require(
        parts[1::2] == re.findall(r"^## (.+)$", read(T / (template + ".md")), re.M)
        and all(map(filled, parts[2::2])),
        "use all template headings in order with content",
    )
    if kind:
        require(
            len(body.split()) <= CAP[kind] or filled(exception), "word cap exceeded"
        )
    return dict(zip(parts[1::2], map(str.strip, parts[2::2])))


def profile(p):
    require(
        p["agent"] in ("claude", "codex", "antigravity")
        and filled(p["model"])
        and filled(p["effort"]),
        "invalid worker profile",
    )


def setup(c, brief, now):
    validate(brief, "brief")
    for side in SIDES:
        profile(c[side])
    require(
        c["mode"] in ("assigned", "open")
        and c["first"] in SIDES
        and c["order"] in ("sequential", "sync"),
        "invalid mode or unresolved starter",
    )
    require(
        type(c["max_rounds"]) is int
        and 2 <= c["max_rounds"] <= 9
        and 0 < c["reserve"] < c["minutes"],
        "invalid rounds or reserve",
    )
    w = c["weights"]
    require(
        w.keys() == json.loads(read(T / "config.yaml"))["weights"].keys()
        and all(type(v) is int and v >= 0 for v in w.values())
        and sum(w.values()) == 100,
        "invalid weights",
    )
    require(
        set(c["limits"]) <= {"tokens", "cost"}
        and all(v > 0 for v in c["limits"].values()),
        "invalid limits",
    )
    return dict(
        phase="define",
        round=0,
        paused=False,
        workers={},
        restarts=[],
        recovery=[],
        deadline=now + 60 * c["minutes"],
        usage={},
        stagnant=0,
        accepted=[],
        receipt=None,
        hybrid="not proposed",
        review=0,
        **{k: [] for k in SUMMARY},
    )


def budget(s, c, now):
    if now >= s["deadline"] or any(
        s["usage"].get(k, 0) >= v for k, v in c["limits"].items()
    ):
        return "expired"
    if now >= s["deadline"] - 60 * c["reserve"]:
        return "reserve"
    return "available"


def folder(s):
    if s["phase"] == "closing":
        return "closing"
    return f"rounds/{s['round']:02}-{s['phase']}"


def expected(s, c):
    if s["phase"] not in CAP or s["phase"] == "verdict":
        return []
    if s["phase"] in ("opening", "closing", "hybrid") or c["order"] == "sync":
        return [x for x in SIDES if x != s["receipt"]]
    first = SIDES[(SIDES.index(c["first"]) + s["round"] - 2) % 2]
    return [first if not s["accepted"] else SIDES[1 - SIDES.index(first)]]


def transition(s, c, op, p, now):
    files = {}
    phase = s["phase"]
    side = p.get("side")
    limit = budget(s, c, now)
    require(phase != "archived" or op == "review", "archived")
    require(not s["paused"] or op in ("resume", "stop", "replace", "usage"), "paused")
    if op == "pause":
        require(phase != "decided", "already decided")
        s["paused"] = True
    elif op == "resume":
        require(s["paused"], "not paused")
        s["paused"] = False
    elif op == "usage":
        require(
            c["limits"]
            and p.keys() == c["limits"].keys()
            and all(v >= s["usage"].get(k, 0) for k, v in p.items()),
            "report cumulative measured totals",
        )
        s["usage"] = p
    elif op in ("bind", "reconnect", "restart", "replace"):
        require(
            side in SIDES and filled(p["id"]) and phase not in ("decided", "judge"),
            "invalid assignment",
        )
        workers = s["workers"]
        if op == "bind":
            require(side not in workers and phase == "define", "already bound")
        else:
            require(side in workers and filled(p["reason"]), "missing recovery reason")
            if op == "reconnect":
                require(workers[side] == p["id"], "wrong worker")
            if op == "restart":
                require(
                    side not in s["restarts"] and p.get("reconnect_failed") is True,
                    "reconnect first or pause for substitution",
                )
                s["restarts"].append(side)
            if op == "replace":
                require(
                    s["paused"] and filled(p["approval"]),
                    "pause and obtain owner approval",
                )
                profile(p["profile"])
                s.setdefault("substitutions", {})[side] = p["profile"]
            s["recovery"].append([now, op, side, p["reason"]])
        require(
            op == "reconnect" or p["id"] not in workers.values(), "duplicate worker"
        )
        workers[side] = p["id"]
    elif op in ("start", "next", "hybrid"):
        require(
            limit == "available" and s["round"] < c["max_rounds"] and s["stagnant"] < 2,
            "close now",
        )
        if op == "start":
            require(phase == "define" and len(s["workers"]) == 2, "bind both workers")
        else:
            require(
                phase == "assess" and filled(p["prompt"]),
                "complete pair and provide neutral prompt",
            )
            if op == "hybrid":
                require(
                    s["round"] >= 2 and s["hybrid"] == "not proposed",
                    "hybrid unavailable",
                )
                s["hybrid"] = "unvalidated"
        s["round"] += 1
        s["phase"] = (
            "hybrid"
            if op == "hybrid"
            else {1: "opening", 2: "challenge"}.get(s["round"], "rebuttal")
        )
        s["accepted"] = []
        if op != "start":
            files[folder(s) + "/prompt.md"] = p["prompt"]
    elif op == "submit":
        require(
            side in expected(s, c)
            and p["id"] == s["workers"][side]
            and p["turn"] == folder(s),
            "unexpected speaker, worker or turn",
        )
        require(limit != "expired", "stop and judge")
        body = p["body"]
        validate(body, "submission", phase, p.get("exception"))
        if len(expected(s, c)) == 2:
            s.update(receipt=side, hash=digest(body))
        else:
            if s["receipt"]:
                require(digest(p["prior"]) == s["hash"], "recover exact first message")
                files[folder(s) + "/" + s["receipt"] + ".md"] = p["prior"]
                s["accepted"].append(s["receipt"])
                del s["hash"]
                s["receipt"] = None
            files[folder(s) + "/" + side + ".md"] = body
            s["accepted"].append(side)
            if len(s["accepted"]) == 2:
                if phase == "hybrid":
                    s["hybrid"] = "challenged by both"
                s["phase"] = "judge" if phase == "closing" else "paired"
    elif op == "assess":
        require(
            phase == "paired" and type(p["changed"]) is bool, "assess completed round"
        )
        s["stagnant"] = 0 if p["changed"] or s["round"] == 1 else s["stagnant"] + 1
        s["phase"] = "assess"
    elif op in ("close", "stop"):
        require(
            phase
            in (
                "define",
                "opening",
                "challenge",
                "rebuttal",
                "hybrid",
                "paired",
                "assess",
                "closing",
            )
            and filled(p["reason"]),
            "invalid termination",
        )
        if op == "close":
            require(
                phase != "closing"
                and limit != "expired"
                and len(s["workers"]) == 2
                and (
                    (phase == "assess" and s["round"] >= 2)
                    or limit == "reserve"
                    or p.get("blocker") is True
                ),
                "minimum two rounds or budget/blocker",
            )
        else:
            require(
                limit == "expired" or p.get("cause") in ("owner", "blocker", "budget"),
                "early stop requires owner, blocker or budget",
            )
        s.update(
            phase="judge" if op == "stop" else "closing",
            paused=False,
            reason=p["reason"],
            accepted=[],
            receipt=None,
        )
        s.pop("hash", None)
    elif op == "verdict":
        require(phase == "judge", "not judging")
        v = validate(p["body"], "verdict", "verdict", p.get("exception"))
        require(
            v["Debate result"] in ("A", "B", "hybrid", "neither", "inconclusive"),
            "invalid outcome",
        )
        files["verdict.md"] = p["body"]
        s["phase"] = "decided"
    elif op == "finish":
        require(phase == "decided", "need verdict")
        s["phase"] = "archived"
    elif op == "review":
        require(
            phase in ("decided", "archived") and filled(p["new_evidence"]),
            "need prior verdict and new evidence",
        )
        s["review"] += 1
        files[f"reviews/{s['review']:02}/new-evidence.md"] = p["new_evidence"]
        s["phase"] = "judge"
    else:
        raise ValueError("unknown operation")
    if op in ("assess", "verdict"):
        for k in SUMMARY:
            require(
                isinstance(p[k], list) and all(map(filled, p[k])),
                k + " must be a list of strings",
            )
            s[k] = p[k]
        require(filled(p["evidence"]), "record evidence assessment")
    return files


def write(path, data):
    require(path.resolve().is_relative_to(D.resolve()), "unsafe destination")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=path.parent,
        prefix=".tmp-",
        delete=False,
        mode="w",
        encoding="utf-8",
        newline="\n",
    ) as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)


def publish(event):
    for name, data in event["files"].items():
        path = D / name
        require(not path.exists() or read(path) == data, "conflicting record " + name)
        if not path.exists():
            write(path, data)
    write(D / "evidence.md", event["evidence"])
    write(D / "state.json", dump(event["state"]))


def run(op, p, now):
    history = D / "history"
    logs = sorted(history.glob("*.json"))
    if logs:
        require(
            all(f.name == f"{i:06}.json" for i, f in enumerate(logs, 1)), "history gap"
        )
        last = json.loads(read(logs[-1]))
        s = last["state"]
        require(s["revision"] == len(logs), "history mismatch")
        current = D / "state.json"
        if current.exists():
            prior = json.loads(read(current))
            require(
                prior == s
                or (len(logs) > 1 and prior == json.loads(read(logs[-2]))["state"]),
                "conflicting checkpoint",
            )
        if not current.exists() or prior != s:
            publish(last)
        require(read(D / "evidence.md") == last["evidence"], "conflicting evidence")
        c = json.loads(read(D / "config.yaml"))
        require(
            digest(dump(c) + read(D / "brief.md")) == s["freeze"],
            "restore frozen config and brief from history",
        )
        if op == "status":
            return dict(
                s,
                budget=budget(s, c, now),
                expected=expected(s, c),
                turn=folder(s) if expected(s, c) else None,
            )
        require(p.pop("revision") == s["revision"], "stale revision")
        evidence = last["evidence"]
        if op == "review":
            previous = read(D / s["latest_verdict"])
        files = transition(s, c, op, p, now)
        if op == "review":
            files[f"reviews/{s['review']:02}/previous-verdict.md"] = previous
        if op == "verdict":
            s["latest_verdict"] = "verdict.md"
            if s["review"]:
                s["latest_verdict"] = f"reviews/{s['review']:02}/verdict.md"
                files[s["latest_verdict"]] = files.pop("verdict.md")
        if op in ("assess", "verdict"):
            evidence += "\n\n" + p["evidence"] + "\n"
    else:
        require(op == "init" and p["confirmed"] is True, "confirm and initialize first")
        c = p["config"]
        brief = p["brief"].replace("\r\n", "\n")
        s = setup(c, brief, now)
        s["freeze"] = digest(dump(c) + brief)
        files = {"config.yaml": dump(c), "brief.md": brief}
        evidence = read(T / "evidence.md")
    s["revision"] = len(logs) + 1
    event = dict(
        state=s,
        files=files,
        evidence=evidence,
        operation=op,
        time=now,
        metadata={
            k: v
            for k, v in p.items()
            if k in ("exception", "approval", "reason", "cause", "side", "id")
        },
    )
    for name, data in files.items():
        require(not (D / name).exists(), "existing " + name)
    write(history / f"{s['revision']:06}.json", dump(event))
    publish(event)
    return s


def main():
    (op,) = sys.argv[1:]
    require(
        Path(".git").is_file()
        and subprocess.check_output(
            ["git", "branch", "--show-current"], text=True
        ).strip()
        not in ("", "main"),
        "use a linked topic branch root",
    )
    require(D.resolve() == Path.cwd().resolve() / D, "unsafe debate path")
    sys.stdout.reconfigure(encoding="utf-8")
    p = (
        {}
        if op == "status"
        else json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
    )
    if op == "init":
        require(p["confirmed"] is True, "confirmation required")
        dump(p)
        setup(p["config"], p["brief"], int(time.time()))
        if not D.exists():
            D.mkdir()
        require(not any(D.iterdir()), "existing debate")
    lock = D / ".lock"
    with lock.open("x") as f:
        f.write(str(os.getpid()))
    try:
        print(dump(run(op, p, int(time.time()))))
    finally:
        lock.unlink()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError) as e:
        sys.exit(str(e))
