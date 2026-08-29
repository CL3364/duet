# The duet protocol

Why this exists: two frontier models left alone will (a) keep talking after
the work is done, and (b) cave to each other's pushback to seem agreeable.
Both failure modes are handled mechanically by the relay, not by asking the
models to behave.

## Structure

- One **section** = one mission = one bounded piece of work.
- Rounds alternate designer → engineer. Every turn ends in exactly one
  review entry, appended by the relay (never by the models directly) to that
  section's own transcript under `.duet/sections/`, so the format never
  drifts. `.duet/REVIEW.md` is the index over those transcripts: the history
  stays discoverable without every new section paying to re-read it.
- `DESIGN.md` and the brief are designer-owned; implementation files are
  engineer-owned. Neither touches the other's territory — cross-territory
  requests travel as OPEN items. This one is a **convention carried by the
  prompts**, not a relay check. Enforcing it mechanically was tried and
  removed: it cost a quarter of the relay, never caught a real violation, and
  produced its own crop of false accusations. The diff is the honest check.

## Entry grammar (enforced)

Structured lines act only at the start of a line, with nothing before them.
Anything indented, fenced, or quoted is inert — a directive shown as an example
cannot open or close an item, satisfy evidence, or supply a verdict. The
instruction sheet the models receive is written flush-left for exactly this
reason: it must teach the shape the relay accepts, or it manufactures bounces.
One exception: a fence wrapping the **entire** entry is treated as a wrapper
and unwrapped, since "emit exactly one entry" is an instruction that invites
exactly that.

```text
<prose: conclusion first, evidence, caveat, next action — no length cap,
 density is the rule; file:line refs instead of pasted code>
OPEN-<n>: <new contention>            # numbered, relay-assigned next id
CLOSE OPEN-<n>                        # only your own items
EVIDENCE: <test log path / measurement / spec cite>
REGRESSION: <justification>           # required for new items after freeze
NITS: <non-blocking; can never block SHIP>
VERDICT: SHIP | CONTINUE | BLOCKED: <reason>
```

## Anti-over-conversation

There is deliberately **no hard word cap**. Both vendors' current guidance
says blunt length limits degrade output on this model class (Anthropic:
over-prescriptive instructions reduce Fable 5 quality; OpenAI: stacked
brevity rules make GPT-5.6 over-correct). Length is steered instead:

- **Density decision rules, not caps**: lead with the conclusion; include
  only what changes what the other side does next; cut introductions,
  restatements, generic reassurance. Settled points are never re-affirmed —
  silence is agreement.
- **API-level verbosity**: the engineer runs with `model_verbosity = "low"`
  (GPT-5.6's final-answer length control; reasoning is unaffected, so ultra
  thinking + terse entries coexist).
- **SHIP by default**: if nothing you'd raise changes behavior, correctness,
  cost, or security — SHIP. Style points go to NITS and cannot block.
- **Scope freeze**: after round 3 (default), new OPEN items need
  REGRESSION + EVIDENCE. No late-arriving "one more thought".
- **Round cap**: 8 (default). Hitting it is a result ("no convergence"),
  reported to the human — not a license to keep going. The section state is
  kept, so raising the budget or closing out are both real options rather than
  advice that fails.
- **Termination**: both sides SHIP with zero open items → section over,
  summary written, Codex context wiped.

## Anti-phantom-agreement

- **Items are owned**: only the raiser of OPEN-n can close it. The other
  side cannot "resolve" your objection by talking past it.
- **Evidence-gated concession**: CLOSE without an EVIDENCE line bounces.
  "On reflection you're right" is not evidence; a test log path, a
  measurement, or a spec/file:line is.
- **No shipping over your own objections**: SHIP while any item you raised
  is still open bounces with the reason spelled out.
- **Deadlock is a feature**: if evidence can't settle it, the verdict is
  BLOCKED, the section stops, and the human decides. Two VPs escalating beats
  two models splitting the difference — and stopping immediately is the point,
  because the answer is not one either model can produce.


## Tone

Senior executive to a peer: direct, concrete, zero flattery, zero
acknowledgment padding. Four openers are rejected by the relay rather than
merely discouraged: "great point", "great question", "you're absolutely right",
and a "thanks for"/"thank you" opening. Apologies are asked for in the prompts
but deliberately not enforced — the bounce message itself instructs the model
not to apologize, and the resubmission is its last attempt, so making an
apology fatal there would trade a tone problem for a dead turn.

## Research notes (why the rules are shaped this way)

- **Independent position formation**: each side is told to form its position
  from the files *before* reading the other's latest entry. "The Deliberative
  Illusion" (arXiv 2606.03032, 2026) found stance homogenization and factual
  attrition accelerate when agents absorb peer output before anchoring their
  own view; "Hidden Anchors" (arXiv 2606.19494) shows early statements anchor
  later deliberation.
- **Evidence-gated concession + owned items**: CONSENSAGENT (ACL Findings
  2025) showed agents reinforce rather than critique each other; requiring
  citations for every CLOSE, and letting only the raiser close an item,
  keeps epistemic tension alive (role asymmetry per 2606.03032).
- **Judge content, not author**: identity-bias work (arXiv 2510.07517) found
  sycophancy and self-bias are two faces of the same failure; entries
  instruct judging claims on content and evidence, not confidence or source.
- **Density over caps**: Anthropic's Fable 5 prompting guide (short
  principle beats enumerated rules; over-prescription degrades output) and
  OpenAI's GPT-5.6 guidance (conclusion-first structure; `text.verbosity`
  for length; avoid redundant brevity commands) both steer via principles +
  API knobs rather than truncation.
- **Thinking stays internal; conclusions cross the bridge**: reasoning
  traces are never passed between the models — trace-level contamination
  work (arXiv 2604.27586) shows intermediate reasoning propagates errors and
  anchors downstream agents, and Anthropic's Fable 5 guide warns that
  prompts asking the model to reproduce its reasoning trigger
  `reasoning_extraction` refusals. Instead, each side thinks at maximum
  internal effort (Codex: `model_reasoning_effort = "ultra"`; Fable:
  adaptive thinking) and exchanges only evidence-backed entries. GPT-5.6's
  reasoning summaries (`model_reasoning_summary = "detailed"`) are consumed
  by the relay solely to extract step-progress markers ("3/7") for
  `duet progress`; the text is displayed to no one — not the human, not
  Fable — and is filtered out of the debug logs.
