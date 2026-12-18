# Local Orca transport

Read the installed orchestration skill and resolve the session executable as directed (shown as orca here). Load its version-matched guide. On Windows retry sandbox access denial with approved elevation. Do not switch binaries. Use only local metadata discovery.

```text
orca skills get orchestration
orca agent installed --environment local --json
orca agent models --environment local --worktree current --agent claude --json
orca agent models --environment local --worktree current --agent codex --json
orca agent models --environment local --worktree current --agent antigravity --json
orca orchestration worker-start --help
orca skills get orchestration --reference references/parallel-start.md
```

AGY uses antigravity. Offer result.models[].id and that model's efforts[].value. Indicate defaultEffort where reported. Omit --effort for provider default and store "default". Never guess unavailable values, use chat-only flags or allow options enabling automatic delegation. Discovery can open temporary provider sessions. A catalog does not prove launch readiness.

Start both after confirmed init using the guide's parallel pattern, one per side. Supply a self-contained single-line spec naming the absolute skill path, role, frozen motion and position, read-only rules, no delegation, blind R1 assignment and private status plus worker_done delivery. Bind each returned stable Orca session ID and retain its run/task/dispatch routing in coordinator mail. Record bind and start before accepting replies. Respect receipt next steps.

```text
orca orchestration worker-start --environment local --worktree current --agent <agent> --model <model> --effort <effort> --spec "<spec>" --json
orca orchestration send --to dispatch:<dispatch_id> --subject "<turn>" --body "<side and authorized prompt>" --json
orca orchestration inbox --terminal run:<run_id> --limit 50
```

Reuse the same worker by dispatch follow-up after settlement. Track updated IDs from receipts and verify continuity. Do not create a fresh pair each round. End turns for event-driven wakes, never poll. Status alone may be passive. Match private mail to worker_done, recovering handled mail via inbox if necessary. Verify sender, task, dispatch and turn before accepting. Follow the CLI's exact recovery instructions on failed sends or starts. Never resend on silence. No wake timer is implied. Check deadline on every wake and before dispatch.
