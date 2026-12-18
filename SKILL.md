---
name: debate
description: Moderate a two-worker competitive decision debate in an Orca topic worktree, or launch one from main with /debate topics/<topic>.md. Use for /debate, its lifecycle commands, or equivalent requests to run, manage or review a decision debate.
---

# Competitive Adversarial Debate with Blind Opening and Neutral Arbitration

Read references/protocol.md. If dispatched, read references/debater.md and obey only your assigned role. Never act as moderator or delegate as a worker.

If you are in the repository's primary checkout (its .git is a directory, not a file) on its default branch, called main below, read references/launcher.md, references/moderator.md, references/orchestration.md and references/judging.md and act only as launcher: confirm the topic file's terms once, create the topic worktree with orca worktree create, initialize it and launch its moderator. Only the launcher creates worktrees. Never write debate/ on main.

Otherwise the current top-level agent remains neutral and alone creates workers and writes shared records through scripts/controller.py. Read references/moderator.md, references/orchestration.md and references/judging.md before a new run. Read references/recovery.md for interruption, resumption or substitution. Resolve all paths here relative to this skill, run commands from the topic root. Never create a worktree as moderator.

Interpret /debate status, pause, resume, stop, checkpoint, verdict, finish and review and equivalent natural language using references/moderator.md. Resume an existing topic from status. Never initialize over it. No development routing, memory or writer cycles. Owner decides. Never implement or publish automatically.
