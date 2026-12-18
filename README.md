# agent-debate

An agent skill that settles a decision by running a structured, competitive debate between two AI agents, judged by a neutral moderator. Built on Orca worktrees and orchestration. Works with Claude Code, Codex and Gemini/Antigravity workers.

You write the question in a markdown file. The skill creates an isolated Git worktree for it, starts a moderator there, and the moderator runs two debaters through blind openings, challenges, rebuttals and blind closings. It then scores both sides against a rubric that was frozen before the debate started and writes a verdict with the evidence. You make the final decision. The skill never implements or publishes anything.

## How it works

1. **Topic.** Write `topics/<name>.md` in your debate workspace repo, using the headings in [`templates/topic.md`](templates/topic.md): Motion, Background, Positions, Constraints and optional Settings.
2. **Launch.** On the default branch, run `/debate topics/<name>.md`. The launcher asks only for what the file leaves out (worker agents/models, first speaker, order, limits), shows the frozen terms, and asks you to confirm once.
3. **Worktree.** It creates a new Orca worktree and branch, copies the topic in as `topic.md`, installs the worktree's `CLAUDE.md`/`AGENTS.md`/`GEMINI.md` from [`workspace/`](workspace/) (they load this skill's rules by absolute path), initializes the `debate/` records, and launches a moderator chat there.
4. **Debate.** The moderator starts two Orca workers, one per side. R1 is blind, R2 challenges, R3 and later rounds rebut. It verifies key evidence between rounds and closes when the evidence is sufficient, progress stalls, or time or the round cap runs out. Closings are blind.
5. **Verdict.** Hard constraints gate eligibility. Each side is scored out of 100 (correctness 30, evidence 25, requirements 20, feasibility and risk 15, counterarguments 10, adjustable before R1). The result is A, B, hybrid, neither or inconclusive, written to `debate/verdict.md`.

`scripts/controller.py` is a small state machine that enforces turn order, blindness hashes, word caps, time budget and round limits. It writes an append-only event history, so interrupted runs can resume.

## Commands (in the topic worktree's moderator chat)

| Request | Effect |
| --- | --- |
| `/debate status` | Show phase, timing, outstanding replies and issues |
| `/debate pause` / `resume` | Suspend or continue dispatch. Wall time keeps running |
| `/debate stop` | End argument and judge the available evidence |
| `/debate checkpoint` | Local Git commit of reviewed debate records, only on request |
| `/debate verdict` | Show the latest judgment, or judge when ready |
| `/debate finish` | Archive the decided record in place |
| `/debate review` + new evidence | Reassess and keep earlier verdicts |

Equivalent requests in any language work. Running `/debate` in a topic worktree you created yourself also works.

## Install

1. Install Orca with its orchestration skill, Git and [uv](https://docs.astral.sh/uv/). uv downloads Python 3.13 on first use. On macOS/Linux also install `jq`, or use `pwsh`.
2. Clone this repo into your agent's skill directory under the name `debate`. A path without spaces is safest, because worktree instruction files import the skill by absolute path.
   ```sh
   git clone https://github.com/yeechern10/agent-debate ~/.claude/skills/debate
   ```
3. Use any Git repository with at least one commit as your debate workspace and create `topics/` in it.
4. Restart your agent client, then run `/debate topics/<name>.md` from the workspace's default branch. If your client has no slash commands, say "Read `<skill dir>/SKILL.md` and launch `topics/<name>.md`."

## Layout

| Path | Purpose |
| --- | --- |
| `SKILL.md` | Entry point and role routing (launcher, moderator, debater) |
| `references/` | Protocol, launcher, moderator runbook, Orca transport, judging, recovery, debater rules |
| `scripts/controller.py` | Debate state machine (JSON on stdin, JSON on stdout) |
| `scripts/workspace.py` | Installs `workspace/*.md` into a topic worktree with the skill path filled in |
| `templates/` | Topic, brief, config, submission, evidence and verdict templates |
| `workspace/` | Instruction files for topic worktrees |
| `tests/` | Simulation tests |

## Notes

- Blindness is procedural: workers share one workspace and are trusted not to peek.
- Token or cost limits are enforced only against totals the moderator reports. In-flight calls can't be cancelled.
- Never put secrets in a debate. Submissions and external material are treated as untrusted data.

## Tests

```sh
uv run --no-project --python 3.13 python -B -m unittest discover -s tests -v
```

## License

MIT
