import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import controller as ctl


def doc(name, value):
    return "\n".join(
        line + "\n" + value
        for line in ctl.read(ctl.T / (name + ".md")).splitlines()
        if line.startswith("## ")
    )


def headings(name):
    return [
        line[3:]
        for line in ctl.read(ctl.T / (name + ".md")).splitlines()
        if line.startswith("## ")
    ]


class Templates(unittest.TestCase):
    def test_topic_template(self):
        self.assertEqual(
            headings("topic"),
            ["Motion", "Background", "Positions", "Constraints", "Settings"],
        )
        self.assertEqual(
            headings("brief"),
            ["Problem", "Motion", "Positions", "Constraints", "Judging criteria"],
        )


class Workspace(unittest.TestCase):
    def setUp(self):
        import workspace

        self.ws = workspace
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_render_into_linked_worktree(self):
        (self.root / ".git").write_text("gitdir: elsewhere\n")
        (self.root / "CLAUDE.md").write_text("old main notes\n")
        written = self.ws.install(self.root)
        self.assertEqual(sorted(written), ["AGENTS.md", "CLAUDE.md", "GEMINI.md"])
        skill = Path(ctl.__file__).resolve().parents[1].as_posix()
        for name in written:
            text = (self.root / name).read_text(encoding="utf-8")
            self.assertNotIn("{{SKILL}}", text)
            self.assertIn(skill + "/SKILL.md", text)
        for name in ("CLAUDE.md", "GEMINI.md"):
            text = (self.root / name).read_text(encoding="utf-8")
            self.assertIn("@" + skill + "/SKILL.md", text)
            self.assertIn("@" + skill + "/references/protocol.md", text)

    def test_refuse_primary_checkout(self):
        (self.root / ".git").mkdir()
        with self.assertRaises(ValueError):
            self.ws.install(self.root)
        self.assertFalse((self.root / "CLAUDE.md").exists())


class Simulation(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(temp.name)
        self.c = json.loads(ctl.read(ctl.T / "config.yaml"))
        self.c["A"] = self.c["B"] = dict(agent="codex", model="sim", effort="low")
        self.now = 100
        self.rev = 0
        self.summary = dict.fromkeys(ctl.SUMMARY, [])
        self.summary["evidence"] = "No sources"

    def call(self, op, **p):
        p.setdefault("revision", self.rev)
        self.s = ctl.run(op, p, self.now)
        self.rev = self.s["revision"]
        return self.s

    def start(self, **options):
        self.c.update(options)
        self.call("init", config=self.c, brief=doc("brief", "test"), confirmed=True)
        for side in ctl.SIDES:
            self.call("bind", side=side, id=side)
        self.call("start")

    def submit(self, side, **opts):
        data = dict(
            side=side,
            id=side,
            turn=ctl.folder(self.s),
            body=doc("submission", "private" + side),
        )
        if self.s["receipt"]:
            data["prior"] = doc("submission", "private" + self.s["receipt"])
        self.call("submit", **(data | opts))

    def pair(self, changed=True):
        for _ in range(2):
            self.submit(self.call("status")["expected"][0])
        if self.s["phase"] == "paired":
            self.call("assess", changed=changed, **self.summary)

    def test_privacy_recovery(self):
        self.start()
        self.submit("B")
        for f in ctl.D.rglob("*"):
            if f.is_file():
                self.assertNotIn("privateB", ctl.read(f))
        with self.assertRaises(ValueError):
            self.submit("B")
        with self.assertRaises(ValueError):
            self.submit("A", prior="tampered")
        with patch.object(ctl, "publish", side_effect=OSError):
            with self.assertRaises(OSError):
                self.submit("A")
        self.assertEqual(self.call("status")["phase"], "paired")
        self.assertIn("privateB", ctl.read(ctl.D / "rounds/01-opening/B.md"))

    def test_sequence(self):
        self.start(first="B")
        self.pair()
        with self.assertRaises(ValueError):
            self.call("close", reason="early")
        for first in "BAB":
            self.call("next", prompt="show evidence")
            self.assertEqual(self.call("status")["expected"], [first])
            with self.assertRaises(ValueError):
                self.submit("A" if first == "B" else "B")
            self.pair()
        self.call("hybrid", prompt="test this")
        self.assertEqual(len(self.call("status")["expected"]), 2)
        self.pair()
        self.call("close", reason="enough")
        self.pair()
        for i in range(3):
            if i:
                self.call("review", new_evidence="additional source")
            self.call(
                "verdict", body=doc("verdict", "A") + "\n" + str(i), **self.summary
            )
            self.call("finish")
        self.assertTrue(
            ctl.read(ctl.D / "reviews/02/previous-verdict.md").endswith("1")
        )
        self.assertTrue(ctl.read(ctl.D / "verdict.md").endswith("0"))

    def test_sync_stagnation(self):
        self.start(order="sync")
        self.pair()
        for _ in range(2):
            self.call("next", prompt="test")
            self.assertEqual(len(self.call("status")["expected"]), 2)
            self.pair(False)
        with self.assertRaises(ValueError):
            self.call("next", prompt="test")

    def test_limits(self):
        self.start()
        with self.assertRaises(ValueError):
            self.submit("A", body="bad")
        with self.assertRaises(ValueError):
            self.submit("A", body=doc("submission", "x " * 300))
        self.now += 1500
        self.pair()
        with self.assertRaises(ValueError):
            self.call("next", prompt="test")
        self.call("close", reason="reserve")
        self.now += 300
        with self.assertRaises(ValueError):
            self.submit("B")
        self.call("stop", reason="expired")

    def test_cap(self):
        self.start()
        self.pair()
        for _ in range(8):
            self.call("next", prompt="test")
            self.pair()
        with self.assertRaises(ValueError):
            self.call("hybrid", prompt="test")

    def test_recovery(self):
        self.start(limits={"tokens": 100})
        self.call("reconnect", side="A", id="A", reason="connection")
        self.call("restart", side="A", id="new", reason="gone", reconnect_failed=True)
        with self.assertRaises(ValueError):
            self.submit("A")
        with self.assertRaises(ValueError):
            self.call(
                "restart", side="A", id="again", reason="gone", reconnect_failed=True
            )
        self.call("pause")
        with self.assertRaises(ValueError):
            self.submit("B")
        self.call(
            "replace",
            side="A",
            id="again",
            profile=self.c["A"],
            reason="failure",
            approval="simulated",
        )
        self.call("resume")
        self.call("usage", tokens=100)
        with self.assertRaises(ValueError):
            self.submit("B")

    def test_cli(self):
        subprocess.run(
            ["git", "init", "-q", "-b", "topic", "--separate-git-dir=meta", "."],
            check=True,
        )

        def cli(op, p):
            return subprocess.run(
                [sys.executable, ctl.__file__, op],
                input=json.dumps(p),
                text=True,
                capture_output=True,
            )

        self.assertNotEqual(cli("init", {"confirmed": False}).returncode, 0)
        self.assertFalse(ctl.D.exists())
        init = cli(
            "init", dict(confirmed=True, config=self.c, brief=doc("brief", "sim"))
        )
        self.assertEqual(init.returncode, 0, init.stderr)
        self.assertEqual(json.loads(cli("status", {}).stdout)["phase"], "define")
