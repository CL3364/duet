"""Regressions for the 2026-08-28 review findings.

One named check per finding, in the same shape as codex_findings_test.py. Every
check fails on the pre-review relay and passes after it; none needs a network,
an OpenAI account, or a real model turn.

Finding ids match .duet/DESIGN.md:
  A3 territory enforcement          A4 duplicate OPEN ids
  A5 ROUND-CAP state lifecycle      A6 --continue budget
  B1 per-section transcript         B2 evidence/draft location
  B3 external log retention         B4 cold vs resumed prompt
  C2 filler guard vs quotation      C2b quotation must not launder structure
  C2c whole-entry fence             C4 codex session attribution
  D1 background needs a brief       D1b interactive must not require one
  E1 variadic --allowedTools        E3 indented structured lines
  P1 no placeholder reaches a model
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _duetpath

DUET = _duetpath.DUET
TMP = Path(tempfile.mkdtemp(prefix="duet-review-fixes-"))
os.environ["DUET_HOME"] = str(TMP)      # read at import time — must precede it
d = _duetpath.load_driver()

FAILS = []


def check(name, cond, detail=""):
    print(f"{'  ok  ' if cond else '  FAIL'} {name}"
          + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def state(**over):
    s = {"open_items": {}, "next_open_id": 1, "round": 1, "freeze_round": 4,
         "last_entry": {}, "last_verdict": {}}
    s.update(over)
    return s


def errs(text, role="designer", **over):
    return d.validate_entry(text, role, state(**over))


def git_repo(name, brief=True):
    r = TMP / name
    (r / ".duet" / "sections").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(r)], check=False)
    subprocess.run(["git", "-C", str(r), "config", "user.email", "t@e.st"],
                   check=False)
    subprocess.run(["git", "-C", str(r), "config", "user.name", "t"],
                   check=False)
    (r / "impl.py").write_text("x = 1\n")
    subprocess.run(["git", "-C", str(r), "add", "-A"], check=False)
    subprocess.run(["git", "-C", str(r), "commit", "-qm", "init"], check=False)
    if brief:
        (r / ".duet" / "CONTEXT.md").write_text("the brief\n")
    return r


def cli(*argv, repo=None, **env):
    a = [sys.executable, DUET] + list(argv)
    if repo is not None:
        a += ["--repo", str(repo)]
    e = dict(os.environ, DUET_HOME=str(TMP),
             DUET_CLAUDE_BIN="/nonexistent-claude",
             DUET_CODEX_BIN="/nonexistent-codex")
    e.update(env)
    return subprocess.run(a, capture_output=True, text=True, timeout=180, env=e)


# ── A4 — a duplicate OPEN id inside one entry must never be silent ─────────
print("\nA4 — duplicate OPEN ids inside one entry")
dup = ("OPEN-1: retry ceiling unspecified\n"
       "OPEN-1: idempotency broken on the batch endpoint\n"
       "EVIDENCE: src/x.py:10\nVERDICT: CONTINUE")
e = errs(dup)
check("an id reused inside one entry is rejected", bool(e))
check("the message names the duplicated id",
      any("OPEN-1" in x and "duplicate" in x.lower() for x in e), str(e))
check("a gap in the numbering is NOT an error",
      not errs("OPEN-1: a\nOPEN-3: b\nEVIDENCE: x\nVERDICT: CONTINUE"),
      "rejecting OPEN-1 + OPEN-3 costs a full max-effort turn to fix a "
      "cosmetic gap; only a repeated id loses information")
check("an id already in use is still rejected",
      bool(errs("OPEN-1: new\nEVIDENCE: x\nVERDICT: CONTINUE",
                open_items={"1": {"raiser": "designer", "status": "open",
                                  "text": "x"}}, next_open_id=2)))
check("a correctly numbered two-item entry passes",
      not errs("OPEN-1: a\nOPEN-2: b\nEVIDENCE: x\nVERDICT: CONTINUE"))
st = state()
d.apply_entry("OPEN-1: a\nOPEN-2: b\nEVIDENCE: x\nVERDICT: CONTINUE",
              "designer", st)
check("both contentions survive apply_entry", len(st["open_items"]) == 2,
      str(st["open_items"]))


# ── C2 / C2b / C2c / E3 — reading the grammar out of real prose ────────────
print("\nC2 — the filler guard must not fire on quotation")
check("a genuine filler opener still bounces",
      any("filler" in x for x in errs("Great point — I agree.\nVERDICT: SHIP")))
check("an entry that cites the banned list is accepted",
      not errs('PROTOCOL.md bans "great point" openers.\n'
               'EVIDENCE: PROTOCOL.md:61\nVERDICT: CONTINUE'))

print("\nC2b — quotation must not become a way to launder structure")
check("an entry whose only VERDICT sits in a mid-entry fence is rejected",
      bool(errs("Grammar:\n\n```\nVERDICT: SHIP\n```\n\ntrailing prose")))
check("a blockquoted VERDICT does not count",
      bool(errs("> VERDICT: SHIP\n\nprose")))
check("a fenced example plus a real verdict is accepted",
      not errs("Grammar:\n\n```\nVERDICT: SHIP\n```\n\nNot yet.\n"
               "VERDICT: CONTINUE"))
fenced_close = ("Do not do this:\n\n```\nCLOSE OPEN-1\n```\n\n"
                "EVIDENCE: d.md:1\nVERDICT: CONTINUE")
opened = {"1": {"raiser": "designer", "status": "open", "text": "x"}}
if not errs(fenced_close, open_items=dict(opened), next_open_id=2):
    st = state(open_items={"1": dict(opened["1"])}, next_open_id=2)
    d.apply_entry(fenced_close, "designer", st)
    check("a CLOSE shown inside a fence does not close the item",
          st["open_items"]["1"]["status"] == "open")

print("\nC2c — a fence wrapping the WHOLE entry is a wrapper, not a quotation")
# Asked for "exactly one review entry, nothing else" — and told on a bounce to
# "resubmit the corrected entry only" — a model reasonably emits one fenced
# block. Masking it blanks the verdict and kills the turn on its last attempt.
check("an entry wrapped entirely in one bare fence is read",
      not errs("```\nOPEN-1: a\nEVIDENCE: x\nVERDICT: CONTINUE\n```"))
check("a wrapper fence carrying an info string is read",
      not errs("```text\nEVIDENCE: x\nVERDICT: SHIP\n```"))
check("the wrapped entry's OPEN items are not silently dropped",
      d.parse_entry("```\nOPEN-1: a\nEVIDENCE: x\nVERDICT: CONTINUE\n```"
                    )["raised"] == [("1", "a")])
check("a fence that closes partway through is still a quotation",
      bool(errs("```\nVERDICT: SHIP\n```\nprose after the fence")))

print("\nE3 — the contract must teach exactly what the relay accepts")
# Structured lines act only at column 0, so indented material stays inert.
# An earlier attempt to make the relay tolerant of indentation instead broke
# that: an entry illustrating "you could write:\n    CLOSE OPEN-3" then really
# closed OPEN-3. The instruction sheet is de-indented instead.
check("OUTPUT_CONTRACT does not indent its structured lines",
      "\n    VERDICT: SHIP" not in d.OUTPUT_CONTRACT,
      "the relay would be teaching a shape it rejects")
check("the contract shows the verdict flush left",
      "\nVERDICT: SHIP" in d.OUTPUT_CONTRACT)
illustrated = ("You could write:\n\n    CLOSE OPEN-3\n\nbut I will not.\n"
               "EVIDENCE: a.py:1\nVERDICT: CONTINUE")
st_i = state(open_items={"3": {"raiser": "designer", "status": "open",
                               "text": "x"}}, next_open_id=4)
if not d.validate_entry(illustrated, "designer", st_i):
    st_j = state(open_items={"3": {"raiser": "designer", "status": "open",
                                   "text": "x"}}, next_open_id=4)
    d.apply_entry(illustrated, "designer", st_j)
    check("an indented illustration of a CLOSE does not close the item",
          st_j["open_items"]["3"]["status"] == "open",
          "quoted/indented material acted as a real command")
check("a multi-line OPEN continuation still joins",
      d.parse_entry("OPEN-1: first line\n  wraps here\nEVIDENCE: x\n"
                    "VERDICT: CONTINUE")["raised"] == [("1", "first line wraps here")])


# ── P1 / B4 — what actually reaches a model ───────────────────────────────
print("\nP1 / B4 — prompt rendering")
pr = git_repo("promptrepo")
args = types.SimpleNamespace(
    mission="m", rounds=12, freeze=4, brief=str(pr / ".duet" / "CONTEXT.md"),
    design=None, add_dir=[], designer_owns=[],
    allow_unenforced_territory=True, section=None, fresh_designer=False)
try:
    pstate = d.fresh_state(args, pr, mode="interactive")
except TypeError:
    pstate = d.fresh_state(args, pr)
pstate["next_open_id"] = 5
cold = d.build_prompt("engineer", pstate, cold=True)
warm = d.build_prompt("engineer", pstate, cold=False)
import re as _re
check("no {PLACEHOLDER} survives into the cold prompt",
      not _re.findall(r"\{[A-Z_]{3,}\}", cold),
      str(_re.findall(r"\{[A-Z_]{3,}\}", cold)))
check("no {PLACEHOLDER} survives into the resumed prompt",
      not _re.findall(r"\{[A-Z_]{3,}\}", warm),
      str(_re.findall(r"\{[A-Z_]{3,}\}", warm)))
if "must be consecutive" in Path(DUET).read_text():
    check("the contract names every id the relay will enforce",
          "OPEN-5" in cold and "OPEN-6" in cold,
          "the relay bounces non-consecutive ids but shows the model one id")
check("the cold prompt carries the role brief", "VP of Engineering" in cold)
check("the resumed prompt is materially smaller than the cold one",
      len(warm) * 2 < len(cold), f"cold={len(cold)} resumed={len(warm)}")
check("the resumed prompt does not repeat the role brief",
      "VP of Engineering" not in warm)
check("both prompts still name the section's own transcript",
      pstate["transcript"] in cold and pstate["transcript"] in warm)


# ── E1 — the prompt must never sit next to a variadic option ──────────────
print("\nE1 — variadic --allowedTools must not swallow the prompt")
captured = {}


class _R:
    returncode, stdout, stderr = 0, '{"result":"x","session_id":"s"}', ""


real_run = d.subprocess.run
d.subprocess.run = lambda cmd, **kw: (captured.update(cmd=cmd), _R())[1]
try:
    # every optional separator emptied — all three are documented as settable
    d.claude_once({"round": 1, "section": "e1", "repo": str(TMP)},
                  types.SimpleNamespace(claude_bin="claude", claude_model="",
                                        claude_fallback_model="",
                                        claude_effort="", turn_timeout=0),
                  "THE-PROMPT", "")
except Exception:                                    # noqa: BLE001
    pass
finally:
    d.subprocess.run = real_run
cmd = captured.get("cmd") or []
if "THE-PROMPT" in cmd and "--allowedTools" in cmd:
    check("the prompt is not the token right after --allowedTools",
          cmd.index("THE-PROMPT") - cmd.index("--allowedTools") != 2,
          f"...{cmd[cmd.index('--allowedTools'):]}")
else:
    check("the prompt is not passed as a bare trailing positional",
          "THE-PROMPT" not in cmd or cmd[-1] != "THE-PROMPT"
          or "--allowedTools" not in cmd, str(cmd[-4:]))


# ── D1 / D1b — the brief requirement must be mode-asymmetric ──────────────
print("\nD1 / D1b — background needs a brief, interactive must not")
nobrief = git_repo("nobrief-run", brief=False)
r = cli("run", "--mission", "x", repo=nobrief)
blob = r.stdout + r.stderr
check("duet run refuses without a brief", r.returncode != 0)
check("the refusal names the brief", "brief" in blob.lower() or "CONTEXT.md" in blob)
check("the refusal opens no section",
      not (nobrief / ".duet" / "state.json").exists())

istart = git_repo("nobrief-start", brief=False)
r = cli("start", "--mission", "x", repo=istart)
sblob = r.stdout + r.stderr
check("duet start still opens a section without a brief",
      (istart / ".duet" / "state.json").exists(),
      f"SKILL.md step 1 is `duet start`, step 2 is writing the brief: {sblob[:120]}")
check("no interactive command calls itself background mode",
      "background mode" not in sblob)


# ── B1 / B2 — the transcript and evidence are section-scoped ──────────────
print("\nB1 / B2 — per-section transcript, evidence and drafts")
sec = json.loads((istart / ".duet" / "state.json").read_text())
check("the transcript is scoped to this section, not one growing file",
      sec["section"] in sec["transcript"], sec["transcript"])
check("a review index exists at the historical REVIEW.md path",
      (istart / ".duet" / "REVIEW.md").exists())
idx = (istart / ".duet" / "REVIEW.md").read_text()
check("the index points at this section's transcript",
      sec["section"] in idx, idx[:200])
check("evidence has a declared home", bool(sec.get("evidence_dir")))
check("designer drafts have a home outside the war room's read surface",
      bool(sec.get("draft")))


# ── A5 / A6 — the section lifecycle ───────────────────────────────────────
print("\nA5 — ROUND-CAP must leave the section resumable")
cap = git_repo("caprepo")
cs = d.normalize_state({
    "section": "sCAP", "mission": "m", "round": 13, "rounds": 12,
    "freeze_round": 4, "open_items": {}, "next_open_id": 1, "last_entry": {},
    "last_verdict": {}, "repo": str(cap), "mode": "background"})
(cap / ".duet" / "state.json").write_text(json.dumps(cs))
d.finalize(cs, "ROUND-CAP (no convergence)", no_wipe=True)
check("state.json is kept after ROUND-CAP",
      (cap / ".duet" / "state.json").exists(),
      "both commands the ROUND-CAP message names die with 'no active section'")
r = cli("end", repo=cap)
check("`duet end` works after ROUND-CAP",
      "no active section" not in (r.stdout + r.stderr))

print("\nA6 — --continue must not silently reset or destroy the budget")
cont = git_repo("contrepo")
base_state = d.normalize_state({
    "section": "sC", "mission": "m", "round": 2, "rounds": 4, "freeze_round": 2,
    "open_items": {}, "next_open_id": 1, "last_entry": {}, "last_verdict": {},
    "repo": str(cont), "mode": "background"})
(cont / ".duet" / "state.json").write_text(json.dumps(base_state))
cli("run", "--continue", repo=cont)
after = json.loads((cont / ".duet" / "state.json").read_text())
check("--continue preserves the stored round budget", after["rounds"] == 4,
      f"4 became {after['rounds']}")

spent = dict(base_state, round=9, rounds=8)
(cont / ".duet" / "state.json").write_text(json.dumps(spent))
r = cli("run", "--continue", repo=cont)
check("a spent budget is reported, not silently re-finalized",
      (cont / ".duet" / "state.json").exists(),
      "continuing an exhausted section destroyed the state it was resuming")
check("the exhausted-budget message says how to resume",
      "--rounds" in (r.stdout + r.stderr))


# ── C4 — a section must only ever wipe sessions it owns ───────────────────
print("\nC4 — codex session attribution")
cs2 = {"section": "sOWN", "codex_owned_sessions": []}
MINE = "11111111-1111-4111-8111-111111111111"
THEIRS = "22222222-2222-4222-8222-222222222222"
check("a non-uuid session id is refused", not d.claim_codex_session(cs2, "newest"))
check("a real thread id is claimed", d.claim_codex_session(cs2, MINE))
check("the claim is recorded as owned", cs2["codex_owned_sessions"] == [MINE])
sess = d.CODEX_HOME / "sessions" / "2026" / "08" / "28"
sess.mkdir(parents=True, exist_ok=True)
mine = sess / f"rollout-2026-08-28T17-00-00-{MINE}.jsonl"
theirs = sess / f"rollout-2026-08-28T17-00-01-{THEIRS}.jsonl"
mine.write_text("{}\n")
theirs.write_text("{}\n")
d.emit = lambda *a, **k: None
d.wipe_for_section("sOWN", cs2["codex_owned_sessions"])
check("the section's own rollout is wiped", not mine.exists())
check("a concurrent section's rollout is untouched", theirs.exists(),
      "the surgical wipe deleted a session this section does not own")


# ── B3 — external logs are bounded, and never the repo's evidence ─────────
print("\nB3 — ~/.duet/logs retention")
old = TMP / "logs" / "s-ancient"
old.mkdir(parents=True, exist_ok=True)
(old / "live.txt").write_text("x")
ancient = 1
os.utime(old / "live.txt", (ancient, ancient))
os.utime(old, (ancient, ancient))
removed = d.prune_external_logs()
check("a long-dead log directory is pruned",
      not old.exists() or old.name in [Path(str(x)).name for x in removed],
      f"kept {old}")
live = TMP / "logs" / "s-live"
live.mkdir(parents=True, exist_ok=True)
(live / "live.txt").write_text("x")
d.prune_external_logs(protect=("s-live",))
check("a protected section's logs survive pruning", live.exists())


# ── F — fixes made after the engineer's turn, verified here ───────────────
print("\nF — a paused background section must accept the human's answer")
# BLOCKED means only a human can decide, so the section stops and waits. The
# command that records their decision must work on that paused section, or the
# loop asks a question it has no way to receive.
FAKE = TMP / "fake"; FAKE.mkdir(exist_ok=True)
(FAKE / "claude").write_text(
    "#!/usr/bin/env python3\n"
    "import sys, json\n"
    "sys.stdin.read()\n"
    "print(json.dumps({'result': 'Only you can decide.\\nVERDICT: BLOCKED: which UX',\n"
    "                  'session_id': 's', 'is_error': False}))\n")
(FAKE / "codex").write_text(
    "#!/usr/bin/env python3\n"
    "import sys, json, pathlib\n"
    "a = sys.argv\n"
    "pathlib.Path(a[a.index('--output-last-message') + 1]).write_text(\n"
    "    'ok\\nEVIDENCE: x\\nVERDICT: CONTINUE')\n"
    "print(json.dumps({'type': 'thread.started',\n"
    "                  'thread_id': '11111111-1111-4111-8111-111111111111'}))\n")
for _f in ("claude", "codex"):
    (FAKE / _f).chmod(0o755)
esc = git_repo("blocked-bg")
r = subprocess.run(
    [sys.executable, DUET, "run", "--mission", "m", "--brief", ".duet/CONTEXT.md",
     "--repo", str(esc), "--rounds", "8",
     "--claude-bin", str(FAKE / "claude"), "--codex-bin", str(FAKE / "codex")],
    capture_output=True, text=True, timeout=300,
    env=dict(os.environ, DUET_HOME=str(TMP)))
out = r.stdout + r.stderr
check("a BLOCKED verdict stops the section and hands it to the human",
      "OUTCOME: BLOCKED" in out, out.strip().splitlines()[-1:])
check("the outcome carries the question", "which UX" in out)
ans = TMP / "answer.md"
ans.write_text("Owner decision: layout B.\nEVIDENCE: owner decision\n"
               "VERDICT: CONTINUE\n")
r = subprocess.run([sys.executable, DUET, "note", "--file", str(ans),
                    "--repo", str(esc)], capture_output=True, text=True,
                   timeout=120, env=dict(os.environ, DUET_HOME=str(TMP)))
st_after = json.loads((esc / ".duet" / "state.json").read_text())
transcript = (esc / st_after["transcript"]).read_text()
check("`duet note` works on a paused background section",
      r.returncode == 0, (r.stdout + r.stderr).strip()[:120])
check("the human's decision lands in the transcript", "layout B" in transcript)
check("the engineer is up next, so `duet run --continue` resumes correctly",
      st_after.get("next_role") == "engineer", str(st_after.get("next_role")))

print("\nF — compatibility with commands that worked before this change")
compat = git_repo("compat")            # brief on disk, no --brief flag
r = subprocess.run([sys.executable, DUET, "run", "--mission", "m",
                    "--repo", str(compat), "--claude-bin", "/nonexistent"],
                   capture_output=True, text=True, timeout=120,
                   env=dict(os.environ, DUET_HOME=str(TMP)))
out = r.stdout + r.stderr
check("an existing war-room brief is used rather than refused",
      "using the existing brief" in out, out.strip().splitlines()[:1])
check("…and it says so, so an inherited brief is never silent",
      "CONTEXT.md" in out)
nobrief2 = git_repo("nobrief2", brief=False)
r = subprocess.run([sys.executable, DUET, "run", "--mission", "m",
                    "--repo", str(nobrief2), "--claude-bin", "/nonexistent"],
                   capture_output=True, text=True, timeout=120,
                   env=dict(os.environ, DUET_HOME=str(TMP)))
check("no brief anywhere still refuses",
      r.returncode != 0 and "no brief" in (r.stdout + r.stderr).lower())
nogit = TMP / "nogit"; (nogit / ".duet" / "sections").mkdir(parents=True)
(nogit / ".duet" / "CONTEXT.md").write_text("brief\n")
r = subprocess.run([sys.executable, DUET, "run", "--mission", "m",
                    "--repo", str(nogit), "--claude-bin", "/nonexistent"],
                   capture_output=True, text=True, timeout=120,
                   env=dict(os.environ, DUET_HOME=str(TMP)))
out = r.stdout + r.stderr
check("a non-git project warns and runs rather than refusing",
      "WARNING: not a git repo" in out and "state.json" not in out.lower()
      or (nogit / ".duet" / "state.json").exists(),
      out.strip().splitlines()[:2])

print("\nF — a section from before the registry existed is adopted on sight")
legacy = TMP / "legacyrepo"; (legacy / ".duet" / "sections").mkdir(parents=True)
(legacy / ".duet" / "state.json").write_text(json.dumps({
    "section": "s-legacy-paused", "mission": "m", "round": 2, "rounds": 8,
    "freeze_round": 3, "open_items": {}, "next_open_id": 1, "last_entry": {},
    "last_verdict": {}, "repo": str(legacy)}))
ldir = TMP / "logs" / "s-legacy-paused"; ldir.mkdir(parents=True, exist_ok=True)
(ldir / "live.txt").write_text("x")
old_ts = time.time() - 40 * 86400
os.utime(ldir / "live.txt", (old_ts, old_ts)); os.utime(ldir, (old_ts, old_ts))
d.load_state(legacy)
d.prune_external_logs()
check("its diagnostic logs survive retention once duet has seen it",
      ldir.exists(), "a paused pre-upgrade section lost its logs")


print("\nF — --no-wipe must preserve its own state, not disable housekeeping")
# A preserved marker never expires, so counting it as an "active section" made
# one --no-wipe run defer the global sweep forever: every later section's
# conversation-derived state then accumulated in the codex home until someone
# ran `duet wipe` by hand.
KEEP_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
OTHER_ID = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
sess_dir = d.CODEX_HOME / "sessions" / "2026"
sess_dir.mkdir(parents=True, exist_ok=True)
(sess_dir / f"rollout-x-{KEEP_ID}.jsonl").write_text("preserved work")
(sess_dir / f"rollout-x-{OTHER_ID}.jsonl").write_text("later section work")
(d.CODEX_HOME / "memories_1.sqlite").write_text("conversation-derived")
# earlier checks in this file left their own sections registered in the shared
# DUET_HOME; clear them so this measures the preserve marker and nothing else
for stale in d.active_dir().glob("*.json"):
    stale.unlink(missing_ok=True)
d.register_section({"section": "s-preserve", "repo": str(TMP),
                    "codex_owned_sessions": [KEEP_ID]})
d.wipe_for_section("s-preserve", [KEEP_ID], preserve=True)
check("a --no-wipe section does not defer the global sweep",
      "s-preserve" not in d.active_section_ids_locked(running_only=True),
      "one --no-wipe run suppresses automatic sweeps for every later section")
d.wipe_for_section("s-other", [OTHER_ID])
check("a later section still sweeps conversation-derived state",
      not (d.CODEX_HOME / "memories_1.sqlite").exists())
check("the --no-wipe section keeps its own rollout",
      (sess_dir / f"rollout-x-{KEEP_ID}.jsonl").exists())
check("an unrelated rollout is still swept",
      not (sess_dir / f"rollout-x-{OTHER_ID}.jsonl").exists())
check("the --no-wipe section keeps its log protection",
      "s-preserve" in d.active_section_ids())


# ── G — defects the independent Codex review found in the fixes ───────────
print("\nG — regressions the adversarial review caught")

# main matched a banned phrase anywhere in the entry; anchoring it to line
# starts let markdown emphasis walk straight past the ban.
# Emphasis is the model decorating its OWN words, so it must not evade the
# ban. A blockquote is attribution to someone else and stays inert — making
# that bounce would re-break the fix that lets an entry cite the rule.
for decorated in ("**Great point** — agreed.", "*great point* — agreed.",
                  "- **Thanks for** the catch.", "  ~~Great question~~ noted."):
    check(f"filler survives emphasis: {decorated[:30]!r}",
          any("filler" in x for x in errs(decorated + "\nVERDICT: SHIP")),
          "a model can evade the ban by bolding it")
check("a blockquote stays inert (it is quotation, not the model's own voice)",
      not errs("> Great point — agreed.\n\nMy own view differs.\n"
               "EVIDENCE: a.py:1\nVERDICT: CONTINUE"))
check("a genuine citation of the rule is still accepted",
      not errs('PROTOCOL.md bans "great point" openers.\n'
               'EVIDENCE: PROTOCOL.md:61\nVERDICT: CONTINUE'))

# CommonMark: a closing fence must be at least as long as the opener. Matching
# on the fence character alone let a ``` close a ````-fenced block, exposing
# the example inside it as live protocol lines.
nested = ("````markdown\nExample of what NOT to do:\n```\nCLOSE OPEN-1\n"
          "EVIDENCE: fake.txt:1\nVERDICT: SHIP\n```\nActual conclusion.\n"
          "VERDICT: CONTINUE\n````")
st_n = state(open_items={"1": {"raiser": "designer", "text": "x",
                               "status": "open"}}, next_open_id=2)
nerrs = d.validate_entry(nested, "designer", st_n)
check("a ``` inside a ````-wrapped entry does not close the wrapper",
      not nerrs, str(nerrs))
if not nerrs:
    st_n2 = state(open_items={"1": {"raiser": "designer", "text": "x",
                                    "status": "open"}}, next_open_id=2)
    v = d.apply_entry(nested, "designer", st_n2)
    check("the real verdict outside the inner fence is the one taken",
          v == "CONTINUE", v)
    check("the CLOSE shown inside the inner fence stays inert",
          st_n2["open_items"]["1"]["status"] == "open",
          "quoted material acted as a real command")

# OPEN-02 and OPEN-2 are the same item; treating them as different reopens
# the silent-loss bug the duplicate check exists to prevent.
check("a zero-padded id is the same item, not a new one",
      bool(errs("OPEN-2: first\nOPEN-02: second\nEVIDENCE: x\n"
                "VERDICT: CONTINUE", next_open_id=2)))

# A section written before `mode` existed must not be assumed unattended:
# `duet run --continue` would put a headless designer on a section a human
# was driving. The wrong guess the other way is only a loud refusal.
legacy_state = d.normalize_state({"section": "old", "round": 1,
                                  "open_items": {}, "last_entry": {},
                                  "last_verdict": {}})
check("a pre-`mode` section defaults to interactive, not background",
      legacy_state["mode"] == "interactive", legacy_state["mode"])





print("\nF — start and run must treat an existing brief the same way")
# One archived it while the other adopted it, so `duet start` moved away a
# brief the user had just written while `duet run` on the identical file used
# it. Same file, same situation, opposite behaviour.
for cmd in ("start", "run"):
    br = git_repo(f"brief-{cmd}")
    (br / ".duet" / "CONTEXT.md").write_text("MY BRIEF\n")
    rr = subprocess.run(
        [sys.executable, DUET, cmd, "--mission", "m", "--repo", str(br),
         "--claude-bin", "/nonexistent"],
        capture_output=True, text=True, timeout=120,
        env=dict(os.environ, DUET_HOME=str(TMP)))
    kept = (br / ".duet" / "CONTEXT.md")
    check(f"`duet {cmd}` keeps a brief that is already there",
          kept.is_file() and "MY BRIEF" in kept.read_text(),
          "it was archived away instead of used")
    check(f"`duet {cmd}` says it adopted it",
          "using the existing brief" in (rr.stdout + rr.stderr))


print("\nF — the docs must name the filler list the relay actually enforces")
readme = (_duetpath.SKILL / "README.md").read_text()
protocol = (_duetpath.SKILL / "PROTOCOL.md").read_text()
check("no doc claims apologies are rejected when they are not",
      not any("apolog" in t.lower().split("not enforced")[0].split(
              "not\nrejected")[0] and "rejected" in t.lower()
              and "apologies are rejected" in " ".join(t.split()).lower()
              for t in (readme, protocol)),
      "the guard table promises a rejection the relay does not make")
for phrase in d.BANNED:
    check(f"the relay really rejects an opener: {phrase!r}",
          any("filler" in x for x in errs(phrase.title() + " — noted.\n"
                                          "VERDICT: CONTINUE")))
check("an apology is accepted, matching the corrected docs",
      not errs("My apologies, here is the fix.\nEVIDENCE: a.py:1\n"
               "VERDICT: CONTINUE"),
      "if this starts bouncing, the docs must change back")

print()
print("ALL REVIEW FIXES VERIFIED" if not FAILS
      else f"{len(FAILS)} FAILED: {FAILS}")
sys.exit(1 if FAILS else 0)
