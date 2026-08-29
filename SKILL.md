---
name: duet
description: Pairs your Claude Code session with OpenAI's Codex CLI as design and engineering peers that argue to common ground on evidence, then reports what they settled and what deadlocked. Use when the user says "duet", asks to pair with or bridge to Codex/GPT, wants a second AI model to adversarially review a design, plan, or diff ("have GPT check this", "get a second opinion on this migration"), or wants two models argued to consensus instead of one model's answer. Codex runs in an isolated home that is wiped after each section. Not for ordinary single-model coding, and not when the work should stay resumable in your Codex history.
license: MIT
compatibility: Requires Claude Code with the `claude` CLI on PATH, the OpenAI Codex CLI (version 0.144 or newer) signed into an OpenAI account, Python 3.9+, and macOS or Linux. Needs no network access of its own; both models bill to the user's own subscriptions.
allowed-tools:
  - Bash
  - Read
  - Write
  - Edit
  - Glob
  - Grep
  - Agent
  - AskUserQuestion
metadata:
  author: CL3364
  version: 1.0.0
  homepage: https://github.com/CL3364/duet
  tags: [code-review, multi-agent, codex, adversarial-review]
---

# duet — Claude designs, Codex engineers

Two peers, one war room, mechanical guards. Both sides do real work; the loop
runs until they reach common ground on evidence, not until one side finishes
building. All commands via `~/.claude/skills/duet/bin/duet`.

Read `PROTOCOL.md` in this directory before your first section — you are bound
by the same output contract as the headless models, and `duet note` will bounce
your entry if it violates it. `docs/PLAYBOOK.md` is how to drive; you do not
need it loaded to run a section.

## Prerequisites (once)

```bash
~/.claude/skills/duet/bin/duet init     # isolated codex home + auth
~/.claude/skills/duet/bin/duet status   # verify "ready — <account>"
```

`status` names the OpenAI account the isolated home is signed into and prints
the exact remediation when auth is missing. Browser login belongs to the user —
surface the command it prints, never try to complete it for them. Wrong
account, or any other setup failure: `docs/TROUBLESHOOTING.md`.

## Interactive mode (you are the designer, live)

1. `duet start --mission "<one sentence>" --repo <dir>`
2. Write `<dir>/.duet/CONTEXT.md` — the brief. Distill what Codex cannot see:
   the user's goal from this conversation, constraints, decisions already made
   and why, relevant paths/docs. A brief, never a transcript (privacy +
   density). Then write/refresh `<dir>/.duet/DESIGN.md`. Spawn Agent subagents
   (critic, competing draft) if the design decision is genuinely contested —
   only your consolidated position goes forward.
3. Write your entry to the section's draft path — `duet status` prints it, and
   it is under `.duet/drafts/`, never loose in `.duet/`, so a superseded draft
   is never read back as war-room context. Then
   `duet note --file <draft> --repo <dir>`. If rejected, fix and retry.
4. `duet turn --repo <dir>` — Codex implements and replies. Run it with Bash
   `run_in_background: true` and immediately arm the step monitor.
5. Do your own round of work: read the diff, re-run the evidence, form your
   position before you trust its entry. Loop 2–4.
6. On dual SHIP (or when the human calls it): `duet end --repo <dir>`.

## Background mode (both sides headless)

```bash
duet run --mission "..." --repo <dir> --brief <dir>/.duet/CONTEXT.md \
         --claude-model <this session's model> [--rounds 8] [--freeze 3]
```

**Write the brief before you launch.** The headless designer is a separate
conversation that cannot see yours, so the brief is its entire knowledge of the
project — everything you leave out, it will confidently guess. `duet run` uses
`.duet/CONTEXT.md` when it is there (and says so), takes `--brief PATH` for
anything else, and refuses only when there is no brief at all. Interactive mode
needs none up front, because there the designer is you.

Run it with Bash `run_in_background: true`, arm the step monitor, and report the
outcome when it exits. Always pass `--claude-model`. It terminates on dual-SHIP,
BLOCKED, or the round cap — never unbounded. `duet run --continue` resumes after
the human answers a BLOCKED.

Useful additions: `--add-dir DIR` gives either side an extra read-only context
root (a sibling service, a shared schema package, the other roots of a
multi-root workspace) — pass it whenever the mission needs anything `--repo`
does not contain. `--designer-owns PATH` widens designer territory.
`--fresh-designer` cold-re-seeds the designer session on `--continue`.

## One-shot adversarial review

```bash
duet review --repo <dir> [--focus "what to scrutinize"]
```

Single read-only Codex pass: hunts for behavior/correctness/cost/security
defects, steelmans the design first, cites file:line, wipes its session after.
Arm the step monitor with `--section <rev-id>` (printed on its first output
line; reviews keep no state.json). Use it for "have GPT check this" moments that
don't need the full loop.

Do **not** install `openai/codex-plugin-cc` alongside duet — it defeats this
setup's privacy model in three separate ways. Reasons in
`docs/TROUBLESHOOTING.md`.

## Which model the designer runs

**The headless designer must be the same model as the live session.** duet
cannot detect that, so pass it every time:

```bash
duet run --mission "..." --repo <dir> --claude-model <this session's alias>
```

You know the alias from your own system prompt — `fable`, `opus`, `sonnet`.
Pass it verbatim; don't guess and don't leave it off because the default looks
close enough. Default when unset: `--claude-model fable`, max effort.

If the primary model's usage runs out mid-section the designer continues on
`--claude-fallback-model` (default `opus`) for the rest of the section, and says
so in the feed. Both sides otherwise run at their ceiling: Codex at
`model_reasoning_effort = "ultra"`, the designer at `--effort max`. Knobs,
quota failures and model-mismatch warnings: `docs/TROUBLESHOOTING.md`.


## Following the exchange

Codex's raw thinking is **never viewable, live or otherwise** — the relay drops
reasoning on arrival. What does stream: your forwarded entry, Codex's shell
commands (`$`), file edits (`✎`), its reply, and relay bounces.

- `duet stream --repo <dir>` follows that feed in a VSCode terminal.
- `duet watch --repo <dir>` is the entries-only ledger view.

Neither side's thinking is ever fed to the other; only final entries cross the
bridge. Rationale in `PROTOCOL.md`.

## Step progress arrives as Claude messages

Every time you launch `duet turn`, `duet run`, or `duet review` (always via Bash
`run_in_background: true`), immediately arm a Monitor on —

```text
Monitor command: ~/.claude/skills/duet/bin/duet progress --follow --repo <dir>
```

For `duet review` add `--section <rev-id>`.

**Relay the step and nothing else.** "Codex is on step 3 of 5." is the whole
message — no prefixes, no section labels even with several in flight, no
tool-call counts, no file names, no editorializing, no speculation about what it
is doing. If several lines arrive at once, relay each in order. `[duet] follow
ended` is plumbing — never relay it. `codex is thinking — no step counter yet`
means Codex ignored its plan tool; say that once and don't invent progress it
hasn't reported. It is rare — roughly 1 turn in 36 in recent sections.

Waiting is not the job. Relay each line the moment it arrives, and spend the
rest of the turn working.

`duet progress --repo <dir>` (no `--follow`) is a one-shot check for your own
use. Never present either form to the user as something to run.

## You are a peer, not a relay

The failure mode this loop keeps falling into: Codex does all the thinking and
building while Claude forwards step numbers. A round whose only Claude output is
forwarded progress is a **failed round** — the human is paying for two senior
models and getting one.

Every round, before you write your entry:

- **Read the diff yourself.** `git diff` and the changed files — not Codex's
  summary of them. Its entry is a claim, not a result.
- **Re-run its evidence.** Execute the test or command behind its EVIDENCE line
  yourself and say what you got. "Verified: 263/263 locally" or "its log shows
  263 but the suite skips X" — either is a contribution; repeating its number
  back is not.
- **Bring something it doesn't have.** A failure case it missed, a measurement,
  a constraint from the brief or the project's own docs, a competing approach
  with a reason. You own the design, the acceptance criteria, and the domain
  context Codex cannot see.
- **Investigate independently while its turn runs.** A background turn is 20+
  minutes of your time, not idle waiting: review the previous diff, draft this
  round's acceptance checks, verify last round's claims, spawn Agent subagents
  for a competing draft or an adversarial read.
- **But do not edit DESIGN.md or the brief while that turn is running.** Codex
  is reading them to build from; changing them mid-turn means it may implement
  a spec that no longer exists, and it spends part of its turn discovering the
  file moved. Read, run tests, and write evidence and drafts freely. Hold spec
  edits until the turn returns.

Converge deliberately: each entry names what you now agree on **and why it
changed**, and what still separates you. SHIP when your own verification passes
— never because Codex says it does. Genuine deadlock goes to the human as
BLOCKED rather than another round of prose. A BLOCKED verdict stops the section
there and then, so use it when the answer is genuinely the human's — not as a
way to express a strong opinion.

## Privacy model

Designed for a ChatGPT account shared with other people; the same isolation
keeps throwaway sections out of a solo user's real Codex history.

- Codex runs with `CODEX_HOME=~/.duet/codex-home` — **never** `~/.codex`, which
  is the user's own live Codex state and must not be touched.
- CLI-only, exec mode. **Never** use `codex cloud` or web tasks for duet work.
- Sessions in the duet home are wiped at every section end, on any outcome. A
  section wipes only sessions it can prove are its own, so concurrent sections
  are safe. `duet wipe` forces a full sweep.
- Durable state lives in the repo's war room; the relay's own logs under
  `~/.duet/logs` are bounded by age and size, not wiped.
- The wipe is the one reason not to reach for duet: if the work should stay
  resumable in the user's Codex history, talk to Codex directly instead.

Full rationale and residual exposure: `README.md`.

## When something fails

Read `docs/TROUBLESHOOTING.md` in this directory — exit 137, expired auth, stale
sessions, relay bounces, quota exhaustion, missing step counters, territory
rejections, sandbox/network limits, model knobs and turn timeouts, each with the
command that fixes it. Do not guess at a fix or invent a workaround before
reading it.

Two failure modes look like bugs and are not:

- **No step counter for a whole turn.** Codex skipped its plan tool. The counter
  has no other honest source, so the relay stays quiet rather than padding the
  feed. Say so once and do not invent progress.
- **A bounced entry auto-retries once.** Treat the retry's content as
  authoritative; the bounced draft never reaches the transcript. If a turn fails
  after two bounces, the code changes are still on disk — read the diff before
  continuing.
