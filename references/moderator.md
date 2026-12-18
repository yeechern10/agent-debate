# Moderator runbook

Ask only for missing choices. Establish the problem, assigned A and B positions by default or open competition, each agent/model/effort independently from Orca (same allowed), A/B/random first speaker and sequential default or synchronous order. Offer optional limits in the same exchange. Resolve random once with `uv run --no-project --python 3.13 python -c "import random; print(random.choice('AB'))"` and record the draw in the brief. Clarify material ambiguity, define motion, constraints, criteria and what counts as a substantive change. Show frozen terms, profiles, research permissions and limits for explicit confirmation before initialization or dispatch. Then proceed autonomously within them. If status already shows phase define with no workers bound, the terms are frozen with the owner's confirmation. Read debate/brief.md, debate/config.yaml and topic.md if present, and skip setup questions. Before starting workers, check `orca orchestration worker-show` and the coordinator inbox for workers already started for this debate. If any exist, bind them instead of starting a new pair, or pause and ask the owner when unsure. Then go to step 1.

Use templates/config.yaml as a JSON object (JSON-compatible YAML) and fill templates/brief.md exactly. First is resolved A or B, order sequential or sync, mode assigned or open. Default wall time is 30 minutes including a five-minute closing and judgment reserve. Set limits only for measurable cumulative tokens or cost with a known unit and authorized ceiling. Never invent usage. If metering is unavailable do not promise enforcement. Pause or stop before unmeasurable or potentially over-budget work. The controller checks reported totals and wall time on invocation. It cannot cancel in-flight calls.

## Local API

From the topic worktree root, use PowerShell (Windows PowerShell or pwsh on macOS/Linux) or a POSIX shell with jq. Set the following once per shell. Pass trusted structured objects, never interpolate participant text into executable code. Keep private payloads off disk in the workspace. Use LF text.

```powershell
$OutputEncoding = [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$skill = "<absolute directory of this SKILL.md>"
$ctl = "$skill/scripts/controller.py"
$config = Get-Content -Raw "$skill/templates/config.yaml" | ConvertFrom-Json
# Fill $config and $brief with the confirmed terms first.
@{confirmed=$true; config=$config; brief=$brief} | ConvertTo-Json -Depth 12 | uv run --no-project --python 3.13 python $ctl init
$s = uv run --no-project --python 3.13 python $ctl status | ConvertFrom-Json
@{revision=$s.revision; side='A'; id=$sessionA} | ConvertTo-Json | uv run --no-project --python 3.13 python $ctl bind
```

```sh
skill="<absolute directory of this SKILL.md>"
ctl() { uv run --no-project --python 3.13 python -B "$skill/scripts/controller.py" "$@"; }
# Fill config (JSON text) and brief with the confirmed terms first.
jq -n --argjson config "$config" --arg brief "$brief" '{confirmed:true, config:$config, brief:$brief}' | ctl init
rev=$(ctl status | jq .revision)
jq -n --argjson revision "$rev" --arg id "$sessionA" '{revision:$revision, side:"A", id:$id}' | ctl bind
```

Use the same stdin JSON pattern for every mutation. Always include the latest integer revision except for init. Inspect exit status and refresh status before advancing. Never edit generated files. A nonzero exit requires diagnosis. Status returns phase, budget, expected sides and turn. Check paused and budget before acting even if expected is populated.

1. After init follow orchestration.md. Bind both sides then start with revision alone. For every reply use submit with side, id, turn from status and body as full Markdown. For an approved overrun add exception with a brief non-revealing justification. First blind reply stores only side and digest. Retain exact text in coordinator mail. Include prior with that text on the second submit. Never reveal a held message through logs, prompts or summaries. In sequential turns publish the starter then send its full released record to the second.
2. At paired, independently verify decisive evidence. Call assess with changed boolean, evidence as a new register entry and complete string arrays proposals, verified, disputed, refuted, concessions, issues. Preserve claim IDs. Count new material evidence, corrections or consequential changes as progress. If openings agree, challenge competing alternatives and failure cases. Use next with prompt containing targeted neutral questions for both, or hybrid with prompt after two rounds. Dispatch only expected speakers. Avoid leading hints or announcing scores.
3. Require at least two rounds including opening unless blocked, stopped or budget-limited. Close once evidence suffices, after two stagnant rounds, at the configured cap (at most nine including hybrid) or on entering reserve. Use close with reason and, only for a genuine early blocker, blocker true. If interrupted mid-pair disclose omissions. No new competition during reserve. Collect blind closing as above. If expired or further collection impossible use stop with cause budget, owner or blocker and reason. Judge only released material. End outstanding work per Orca recovery guidance. Ignore late messages.
4. At judge use judging.md. Call verdict with body, the same summary arrays and evidence fields as assess, and exception if justified. Report to owner. No implementation.

## Owner controls

Status reports progress, limits, unresolved issues and outstanding speakers without private content. Pause suspends dispatch and acceptance, preserving private mail and the original deadline. Resume after checking recovery.md. Stop ends argument immediately and proceeds to judgment unless the owner requests complete cancellation, in which case cease work. Verdict shows latest_verdict or judges when ready. If still debating, report progress unless explicitly asked to stop. Finish marks a decided topic archived in place. Review requires new_evidence text after decision or archive. Recheck it under the same rubric, produce a new verdict and link the prior one. Reviews are documentary reassessments without fresh workers.

Checkpoint is a skill-level Git action only upon explicit owner request. Inspect git status --short and git diff plus untracked content. Select only reviewed controller records, excluding locks, temporary files, unrelated edits and .worktreeinclude. Use git add -- <exact paths> then git commit --only -m "Debate milestone" -- <same paths>. Never push. Automatic local JSON snapshots require no Git action.
