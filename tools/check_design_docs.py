#!/usr/bin/env python3
"""Offline checks for Coral Rescue design drafts and the COR-G03-001 TASKS.md row.

Scope: Markdown files under design/ plus the root TASKS.md. Standard library only; no network,
no Unity. These are pre-gate documentation hygiene checks. They are NOT a legal/IP clearance,
NOT Unity/device evidence and NOT an independent audit.

Usage:
    python tools/check_design_docs.py              # check design/ and TASKS.md vs the baseline
    python tools/check_design_docs.py --base REF   # compare TASKS.md with REF:TASKS.md instead
    python tools/check_design_docs.py --self-test  # prove each check rejects bad input

The TASKS.md comparison reads `git show <REF>:TASKS.md` (default TASKS_BASELINE_REF, the commit
that added the COR-G03-001 note). Only the COR-G03-001 row may differ, and only after its original
text. A later cycle that legitimately edits other rows must pass its own parent as --base.

Exit code 0 = all checks passed, 1 = at least one violation, 2 = usage/setup error.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DESIGN_DIR = REPO_ROOT / "design"
TASKS_FILE = REPO_ROOT / "TASKS.md"
TASKS_BASELINE_REF = "f4613ae28a0240118dde01b719fae364fadde9c1"
G03_ROW = re.compile(r"^- \[.\] \*\*COR-G03-001\b")

REQUIRED_HEADER_FIELDS = ("Task ID:", "Status:", "Owner approval:", "Gate:")
ALLOWED_STATUS = ("DRAFT_PENDING_INDEPENDENT_QA", "IMPLEMENTED_PARTIAL")

# Frozen facts from daltonbr/Match3 @ 026af1f6663e8656e8d12616d4d5873c8a308aa0, read by the
# builder from Level01-03.unity (Level component values, pre-placed piece types) and
# NormalPiecePrefab.prefab (colour sprites). Columns: kind, board, colours, budget, stars, blockers.
REFERENCE_COMMIT = "026af1f6663e8656e8d12616d4d5873c8a308aa0"
REFERENCE_FACTS = {
    "Level01": ("Moves", "6x7", "6", "14 moves", "15000/18000/21000", "0"),
    "Level02": ("Obstacle", "9x9", "6", "15 moves", "10000/20000/30000", "9"),
    "Level03": ("Timer", "8x8", "6", "90 seconds", "50000/60000/75000", "0"),
}

# Signs that Unity/C# source or scene YAML was pasted into a draft.
COPY_MARKERS = (
    re.compile(r"```\s*(csharp|cs|c#)\b", re.IGNORECASE),
    re.compile(r"\bMonoBehaviour\b"),
    re.compile(r"^--- !u!", re.MULTILINE),
    re.compile(r"\bnamespace\s+Match3\b"),
    re.compile(r"\bm_ObjectHideFlags\b"),
    re.compile(r"\busing\s+UnityEngine\b"),
    re.compile(r"\bpublic\s+(?:(?:sealed|static|abstract|partial|override|virtual)\s+)*"
               r"(?:class|void|int|bool)\s+\w"),
    re.compile(r"\bguid:\s*[0-9a-fA-F]{8,}"),
    re.compile(r"\bfileID:\s*-?\d+"),
    re.compile(r"^\s*(xDim|yDim|numMoves|targetScore|timeInSeconds|score[123]Star|obstacleTypes):",
               re.MULTILINE),
)
CODE_FENCE = re.compile(r"^```[^\n]*\n(.*?)^```", re.MULTILINE | re.DOTALL)
CSHARP_KEYWORD = re.compile(
    r"\b(using|namespace|class|struct|enum|void|public|private|protected|static|override)\b")
CSHARP_PUNCT = re.compile(r"[;{}]\s*$", re.MULTILINE)

# No exact reference layouts: cell coordinates in any common notation are rejected.
COORDINATE = re.compile(
    r"\(\s*\d+\s*,\s*\d+\s*\)"                                   # (3,4)
    r"|\[\s*\d+\s*,\s*\d+\s*\]"                                  # [3,4]
    r"|(?<![A-Za-z])x\s*[=:]\s*\d+\s*[,;/]?\s*y\s*[=:]\s*\d+"        # x=3,y=4 / x: 3 y: 4
    r"|(?<![A-Za-z0-9])r\s*\d+\s*c\s*\d+(?![A-Za-z0-9])"              # r3c4 / R3 C4
    r"|\brow\s*\d+\s*[,/]?\s*(?:col|column)\s*\d+"                  # row 3, col 4
    r"|\bcells?\s+\d+\s*[,/]\s*\d+",                               # cell 3,4
    re.IGNORECASE)
# ASCII board grids: three or more consecutive lines made only of cell symbols.
GRID_LINE = re.compile(r"^\s*\|?\s*(?:[.#xXoO*@B_~0-9]\s*\|?\s*){3,}$")

# Product thesis: matching restores habitats; do not depict animals being harmed.
HARM_TERMS = re.compile(
    r"(?<![A-Za-z])(kill(?:s|ed|ing)?|harpoon(?:s|ed|ing)?|hunt(?:s|ed|ing)?|poison(?:s|ed|ing)?"
    r"|blood(?:y)?|injur(?:e|es|ed|ing|y)|slaughter\w*|dead|die[sd]?|dying|deaths?"
    r"|maim(?:s|ed|ing)?|wound(?:s|ed|ing)?|stab(?:s|bed|bing)?|spear(?:s|ed|ing)?"
    r"|strangl\w*|drown\w*|suffocat\w*|chok(?:e|es|ed|ing)|tortur\w*|carcass\w*|corpses?)"
    r"(?![A-Za-z])", re.IGNORECASE)

APPROVAL_CLAIM = re.compile(
    r"owner[\s-]+approved"
    r"|approved\s+by\s+(?:the\s+)?owner"
    r"|owner\s+(?:has\s+)?(?:signed\s+off|accepted)"
    r"|signed\s+off\s+by\s+(?:the\s+)?owner"
    r"|owner\s+approval:\s*`?(?:granted|given|received|obtained|done|yes|approved|not\s+required)",
    re.IGNORECASE)

# The draft must not lean on the upstream MIT licence for reuse.
MIT_RELIANCE = re.compile(
    r"(?:under|per|via|because\s+of|thanks\s+to)\s+the\s+MIT\s+licen[cs]e,?\s+(?:we|Coral)"
    r"|MIT\s+licen[cs]e\s+(?:permits|allows|lets|grants)\s+(?:us|Coral|reuse|copying)"
    r"|(?:may|can)\s+(?:now\s+)?(?:reuse|copy|import)\s+\S+(?:\s+\S+)?\s+(?:under|per)\s+MIT",
    re.IGNORECASE)

PENDING = "proposal pending owner approval"
PENDING_PAREN = re.compile(r"\(proposal pending owner approval[^)]*\)", re.IGNORECASE)

# Coral theme vocabulary: a clause in the proposals that names one of these is a creative
# choice and must carry its own pending label.
THEME_TERMS = re.compile(
    r"(?<![A-Za-z])(shells?|pearls?|coral|sea\s+stars?|starfish|sea\s+glass|bubbles?|nets?"
    r"|plastic|debris|oil|urchins?|waves?|whirlpools?|dolphins?|rainbow|reefs?|baskets?"
    r"|currents?|lagoons?|paradise|sunken|ships?|deep\s+blue|jellyfish|ocean|fish|turtles?"
    r"|kelp|rescue[sd]?|ripples?|glow)(?![A-Za-z])", re.IGNORECASE)

# Balance numbers belong to Factory authoring. Allowed digits in proposals are only these IDs.
PROPOSAL_NUMBER_ALLOW = re.compile(
    r"COR-G\d{2}(?:-\d{3})?|\bL\d\b|\bLevel0\d\b|\b[345]\+?-match\b")
NUMBER_WORDS = re.compile(
    r"\b(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty"
    r"|forty|fifty|hundred|thousand|dozen)\b", re.IGNORECASE)

# Ads/IAP/timer: in proposals any mention needs a negation in the same sentence; anywhere in a
# draft an enabling phrase needs one too.
MONETIZATION_TIMER = re.compile(
    r"\b(ads?|advert\w*|rewarded|interstitials?|IAP|in-app|purchases?|paywalls?|shop|offers?"
    r"|coins?|gems?|timers?|timed|countdowns?|clocks?|seconds|time[\s-]+limit(?:ed)?"
    r"|stopwatch)\b", re.IGNORECASE)
ENABLE_MONETIZATION_TIMER = re.compile(
    r"\b(enable[sd]?|show(?:s|ing)?|add(?:s|ing)?|insert(?:s|ing)?|turn(?:s)?\s+on|offer(?:s|ing)?"
    r"|sell(?:s|ing)?|start(?:s|ing)?)\b[^.;\n]{0,40}?\b(ads?|advert\w*|interstitials?|rewarded"
    r"|IAP|in-app\s+purchases?|purchases?|paywalls?|timers?|countdowns?|clocks?)\b", re.IGNORECASE)
NEGATION = re.compile(r"\b(no|not|never|without|off|OFF|opt-in|none|nor)\b", re.IGNORECASE)
SHARED_CONSTRAINT = "no ads, IAP prompts, tracking or forced monetization"
MD_LINK = re.compile(r"\[[^\]]*\]\(([^)#\s]+)(?:#[^)]*)?\)")


def _line(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def _section(text: str, tag: str) -> str | None:
    m = re.search(rf"<!-- {tag}:BEGIN -->\n(.*?)<!-- {tag}:END -->", text, re.DOTALL)
    return m.group(1) if m else None


def _table_rows(block: str) -> list[list[str]]:
    rows = []
    for line in block.splitlines():
        if not line.startswith("|") or re.match(r"^\|[\s:|-]+\|$", line):
            continue
        rows.append([c.strip() for c in line.strip().strip("|").split("|")])
    return rows[1:]  # drop header row


def check_headers(name: str, text: str) -> list[str]:
    errors = []
    head = "\n".join(text.splitlines()[:25])
    for field in REQUIRED_HEADER_FIELDS:
        if field not in head:
            errors.append(f"{name}: missing header field '{field}' in first 25 lines")
    status = re.search(r"Status:\s*`?([A-Z_]+)", head)
    if status and status.group(1) not in ALLOWED_STATUS:
        errors.append(f"{name}: status '{status.group(1)}' not in {ALLOWED_STATUS}")
    if not re.search(r"^Owner approval:\s*required\b", head, re.MULTILINE):
        errors.append(f"{name}: header must keep 'Owner approval: required'")
    return errors


def check_copy_markers(name: str, text: str) -> list[str]:
    errors = []
    for pattern in COPY_MARKERS:
        m = pattern.search(text)
        if m:
            errors.append(f"{name}:{_line(text, m.start())}: looks like copied Unity/C#/scene "
                          f"content ({pattern.pattern})")
    for block in CODE_FENCE.finditer(text):
        body = block.group(1)
        if CSHARP_KEYWORD.search(body) and CSHARP_PUNCT.search(body):
            errors.append(f"{name}:{_line(text, block.start())}: code fence looks like C#")
    return errors


def check_regex(name: str, text: str, pattern: re.Pattern, what: str) -> list[str]:
    return [f"{name}:{_line(text, m.start())}: {what} ('{m.group(0)}')"
            for m in pattern.finditer(text)]


def check_grids(name: str, text: str) -> list[str]:
    errors, run_start, run_len = [], 0, 0
    lines = text.splitlines()
    for i, line in enumerate(lines + [""]):
        if GRID_LINE.match(line):
            run_start = i if run_len == 0 else run_start
            run_len += 1
            continue
        if run_len >= 3:
            errors.append(f"{name}:{run_start + 1}: ASCII board grid of {run_len} lines "
                          "(no reference layouts)")
        run_len = 0
    return errors


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.;])\s+|\n+", text) if s.strip()]


def check_enable_phrases(name: str, text: str) -> list[str]:
    errors = []
    for sentence in _sentences(text):
        m = ENABLE_MONETIZATION_TIMER.search(sentence)
        if m and not NEGATION.search(sentence):
            errors.append(f"{name}: enables ads/IAP/timer without negation ('{m.group(0)}')")
    return errors


def check_proposal_bullet(name: str, level: str, bullet: str) -> list[str]:
    """Own pending label per creative choice, no balance numbers, no ads/IAP/timer."""
    errors = []
    if not re.search(r'Level name "[^"]+" \(proposal pending owner approval\)', bullet):
        errors.append(f'{name}: proposal {level} needs \'Level name "..." ({PENDING})\'')
    for q in re.finditer(r'"[^"]+"', bullet):
        if not re.match(r"\s*\(proposal pending owner approval", bullet[q.end():], re.IGNORECASE):
            errors.append(f"{name}: proposal {level} quoted choice {q.group(0)} lacks its own "
                          f"'({PENDING})' label")
    marked = PENDING_PAREN.sub(" \u00a7 ", bullet)
    for sentence in _sentences(marked):
        for clause in re.split(r",\s+", sentence):
            term = THEME_TERMS.search(clause.replace(" \u00a7 ", " "))
            if term and "\u00a7" not in clause:
                errors.append(f"{name}: proposal {level} creative choice '{term.group(0)}' lacks "
                              f"its own '{PENDING}' label (clause: '{clause.strip()[:60]}')")
    stripped = PROPOSAL_NUMBER_ALLOW.sub(" ", PENDING_PAREN.sub(" ", bullet))
    for m in re.finditer(r"\d[\d,./]*", stripped):
        errors.append(f"{name}: proposal {level} states a number '{m.group(0)}' (moves, score "
                      "target, goal count or size belong to Factory authoring)")
    for m in NUMBER_WORDS.finditer(stripped):
        errors.append(f"{name}: proposal {level} states a count word '{m.group(0)}'")
    for sentence in _sentences(bullet):
        m = MONETIZATION_TIMER.search(sentence)
        if m and not NEGATION.search(sentence):
            errors.append(f"{name}: proposal {level} mentions ads/IAP/timer '{m.group(0)}' "
                          "without a negation")
    return errors


def check_links(name: str, text: str, base: Path) -> list[str]:
    errors = []
    for target in MD_LINK.findall(text):
        if re.match(r"^[a-z]+://", target) or target.startswith("mailto:"):
            continue
        if not (base / target).resolve().exists():
            errors.append(f"{name}: broken relative link '{target}'")
    return errors


def check_reference_doc(name: str, text: str) -> list[str]:
    """COR-G03-001 specific: frozen reference table, proposals, Engine mapping, rights."""
    errors = []
    if REFERENCE_COMMIT not in text:
        errors.append(f"{name}: reference commit {REFERENCE_COMMIT} not pinned")
    table = _section(text, "REFERENCE-TABLE")
    if table is None:
        errors.append(f"{name}: REFERENCE-TABLE markers missing")
    else:
        rows = {r[0]: r for r in _table_rows(table)}
        if set(rows) != set(REFERENCE_FACTS):
            errors.append(f"{name}: reference rows {sorted(rows)} != {sorted(REFERENCE_FACTS)}")
        for level, (kind, board, colours, budget, stars, blockers) in REFERENCE_FACTS.items():
            row = rows.get(level)
            if row is None:
                continue
            if len(row) != 8:
                errors.append(f"{name}: {level} row has {len(row)} columns, expected 8")
                continue
            got = (row[1], row[2], row[3], row[4], row[6], row[7])
            if got != (kind, board, colours, budget, stars, blockers):
                errors.append(f"{name}: {level} values {got} != frozen reference "
                              f"{(kind, board, colours, budget, stars, blockers)}")
    proposals = _section(text, "PROPOSALS")
    if proposals is None:
        errors.append(f"{name}: PROPOSALS markers missing")
    else:
        items = re.findall(r"^- \*\*(L\d)\b.*$", proposals, re.MULTILINE)
        if items != ["L1", "L2", "L3", "L4"]:
            errors.append(f"{name}: proposal items {items} != ['L1', 'L2', 'L3', 'L4']")
        for m in re.finditer(r"^- \*\*(L\d)\b.*$", proposals, re.MULTILINE):
            errors += check_proposal_bullet(name, m.group(1), m.group(0))
    mapping = _section(text, "ENGINE-MAPPING")
    if mapping is None:
        errors.append(f"{name}: ENGINE-MAPPING markers missing")
    else:
        rows = _table_rows(mapping)
        if not rows:
            errors.append(f"{name}: ENGINE-MAPPING table empty")
        for row in rows:
            if not re.match(r"^(NOT_VERIFIED|Not adopted)\b", row[-1]):
                errors.append(f"{name}: Engine mapping '{row[0]}' status '{row[-1]}' must be "
                              "NOT_VERIFIED or Not adopted")
    if "not frozen" not in text.lower():
        errors.append(f"{name}: must state the Engine contract is not frozen")
    if not re.search(r"does not rely on the MIT licen[cs]e", text):
        errors.append(f"{name}: must state it does not rely on the MIT licence")
    if "inspiration only" not in text.lower():
        errors.append(f"{name}: must state the reference is inspiration only")
    if SHARED_CONSTRAINT not in text:
        errors.append(f"{name}: must keep the shared constraint '{SHARED_CONSTRAINT}'")
    return errors


def check_text(name: str, text: str, base: Path) -> list[str]:
    errors = []
    if name.lower() != "readme.md":
        errors += check_headers(name, text)
    errors += check_copy_markers(name, text)
    errors += check_regex(name, text, COORDINATE, "exact cell coordinate (no reference layouts)")
    errors += check_grids(name, text)
    errors += check_enable_phrases(name, text)
    errors += check_regex(name, text, HARM_TERMS, "animal-harm term (product thesis)")
    errors += check_regex(name, text, APPROVAL_CLAIM, "claims owner approval")
    errors += check_regex(name, text, MIT_RELIANCE, "relies on the MIT licence")
    errors += check_links(name, text, base)
    if name.startswith("COR-G03-001"):
        errors += check_reference_doc(name, text)
    return errors


def check_tasks(text: str) -> list[str]:
    """COR-G03-001 row stays unchecked with a status note; no task may be checked off."""
    errors = []
    rows = re.findall(r"^- \[(.)\] \*\*COR-G03-001\b.*$", text, re.MULTILINE)
    lines = [l for l in text.splitlines() if re.match(r"^- \[.\] \*\*COR-G03-001\b", l)]
    if len(rows) != 1:
        return [f"TASKS.md: expected one COR-G03-001 row, found {len(rows)}"]
    if rows[0] != " ":
        errors.append("TASKS.md: COR-G03-001 must stay '[ ]'")
    line = lines[0]
    if "Document first 3 reference objectives" not in line or "[CLAUDE_AUTO]" not in line:
        errors.append("TASKS.md: COR-G03-001 original row text altered")
    if "IMPLEMENTED_PARTIAL" not in line or "design/COR-G03-001_reference_objectives.md" not in line:
        errors.append("TASKS.md: COR-G03-001 status note missing")
    note = line.split("[CLAUDE_AUTO]**", 1)[-1].replace("independent PASS", "")
    if re.search(r"\bPASS\b", note):
        errors.append("TASKS.md: COR-G03-001 note may only mention PASS as a pending "
                      "'independent PASS' gate")
    checked = re.findall(r"^- \[[xX]\] \*\*(\S+)", text, re.MULTILINE)
    if checked:
        errors.append(f"TASKS.md: rows checked off without independent evidence: {checked}")
    return errors


def check_tasks_unchanged(base: str, new: str) -> list[str]:
    """Only the COR-G03-001 row may differ from the base, and only after its original text."""
    errors = []
    old_lines, new_lines = base.splitlines(), new.splitlines()
    if len(old_lines) != len(new_lines):
        return [f"TASKS.md: line count {len(new_lines)} != base {len(old_lines)} "
                "(rows added or removed)"]
    for i, (old, cur) in enumerate(zip(old_lines, new_lines), start=1):
        if old == cur:
            continue
        if G03_ROW.match(old) and G03_ROW.match(cur):
            original = old.split("[CLAUDE_AUTO]**", 1)[0] + "[CLAUDE_AUTO]**"
            if not cur.startswith(original):
                errors.append(f"TASKS.md:{i}: COR-G03-001 original row text changed")
            continue
        errors.append(f"TASKS.md:{i}: row differs from base but only COR-G03-001 may change: "
                      f"'{cur[:70]}'")
    return errors


def git_show_tasks(ref: str) -> str | None:
    try:
        out = subprocess.run(["git", "-C", str(REPO_ROOT), "show", f"{ref}:TASKS.md"],
                             capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return out.stdout.decode("utf-8").replace("\r\n", "\n")


def run(base_ref: str = TASKS_BASELINE_REF) -> int:
    if not DESIGN_DIR.is_dir() or not TASKS_FILE.is_file():
        print(f"ERROR: need {DESIGN_DIR} and {TASKS_FILE}", file=sys.stderr)
        return 2
    files = sorted(DESIGN_DIR.glob("*.md"))
    if not files:
        print("ERROR: no design/*.md files", file=sys.stderr)
        return 2
    errors = []
    for path in files:
        errors += check_text(path.name, path.read_text(encoding="utf-8"), path.parent)
    tasks_text = TASKS_FILE.read_text(encoding="utf-8")
    errors += check_tasks(tasks_text)
    base_text = git_show_tasks(base_ref)
    if base_text is None:
        print(f"ERROR: cannot read {base_ref}:TASKS.md with git (fail closed)", file=sys.stderr)
        return 2
    errors += check_tasks_unchanged(base_text, tasks_text)
    for err in errors:
        print("FAIL", err)
    print(f"checked {len(files)} design file(s) + TASKS.md (base {base_ref[:7]}), "
          f"{len(errors)} violation(s)")
    return 1 if errors else 0


def self_test() -> int:
    """Each bad sample must be rejected and each good sample accepted."""
    base = DESIGN_DIR if DESIGN_DIR.is_dir() else REPO_ROOT
    real_path = DESIGN_DIR / "COR-G03-001_reference_objectives.md"
    real = real_path.read_text(encoding="utf-8") if real_path.is_file() else None
    real_tasks = TASKS_FILE.read_text(encoding="utf-8") if TASKS_FILE.is_file() else None
    hdr = ("Task ID: COR-X\nStatus: `IMPLEMENTED_PARTIAL`\nOwner approval: required\n"
           "Gate: BLOCKED\n")
    doc = "COR-G03-001_r.md"
    cases = [
        ("good generic draft", "x.md", hdr + "Plain prose.\n", False),
        ("missing header", "x.md", "Status: `IMPLEMENTED_PARTIAL`\n", True),
        ("self-declared PASS", "x.md", hdr.replace("`IMPLEMENTED_PARTIAL`", "`PASS`"), True),
        ("approval not required", "x.md",
         hdr.replace("Owner approval: required", "Owner approval: not required"), True),
        ("claims owner approval", "x.md", hdr + "These names were owner-approved.\n", True),
        ("copied C# fence", "x.md", hdr + "```csharp\nint a;\n```\n", True),
        ("unlabelled C# fence", "x.md", hdr + "```\nprivate int moves;\nvoid A() {\n}\n```\n", True),
        ("scene YAML header", "x.md", hdr + "--- !u!114 &1\n", True),
        ("scene field line", "x.md", hdr + "  numMoves: 14\n", True),
        ("public method in prose", "x.md", hdr + "call public override void OnMove there\n", True),
        ("Unity guid", "x.md", hdr + "guid: 0123456789abcdef0123\n", True),
        ("exact coordinate layout", "x.md", hdr + "Bubbles at (1,4) (3,4).\n", True),
        ("animal harm term", "x.md", hdr + "A harpooned whale scene.\n", True),
        ("harm substring is fine", "x.md", hdr + "Shuntable chunks and hunter-green tint.\n", False),
        ("MIT reliance", "x.md", hdr + "Under the MIT licence, we can copy the prefab.\n", True),
        ("MIT permits reuse", "x.md", hdr + "The MIT licence permits reuse here.\n", True),
        ("broken link", "x.md", hdr + "[x](does-not-exist.md)\n", True),
        # 3. coordinate notations and ASCII grids
        ("coordinate x=,y=", "x.md", hdr + "A bubble sits at x=3,y=4.\n", True),
        ("coordinate x: y:", "x.md", hdr + "Blocker at x: 3 y: 4 here.\n", True),
        ("coordinate r3c4", "x.md", hdr + "Bubble at r3c4 and R5C2.\n", True),
        ("coordinate row/col", "x.md", hdr + "Put it in row 3, col 4.\n", True),
        ("coordinate [n,n]", "x.md", hdr + "Cells [1,4] and [3,4].\n", True),
        ("coordinate cell n,n", "x.md", hdr + "Use cell 3,4 first.\n", True),
        ("ASCII grid", "x.md", hdr + "```\n. . B .\n. # . .\nB . . B\n```\n", True),
        ("ASCII grid with pipes", "x.md", hdr + "|.|B|.|\n|#|.|.|\n|.|.|B|\n", True),
        ("markdown table is not a grid", "x.md",
         hdr + "| a | b |\n|---|---|\n| c | d |\n", False),
        ("SHA and row ID not coordinates", "x.md",
         hdr + "Engine c1c6118, row COR-G03-002, colour 6x7 board.\n", False),
        # 5. ads/IAP/timer enabling phrases and wider harm list
        ("enable rewarded ads", "x.md", hdr + "We enable rewarded ads after a loss.\n", True),
        ("show interstitial", "x.md", hdr + "Show an interstitial between levels.\n", True),
        ("add a timer", "x.md", hdr + "Add a countdown timer to L3.\n", True),
        ("negated ads are fine", "x.md", hdr + "We never show ads in the first levels.\n", False),
        ("harm: drowned", "x.md", hdr + "A drowned turtle scene.\n", True),
        ("harm: speared", "x.md", hdr + "A speared fish icon.\n", True),
        ("harm: dying", "x.md", hdr + "The dying reef animals.\n", True),
        ("harm: carcass", "x.md", hdr + "A whale carcass backdrop.\n", True),
        ("harm look-alikes fine", "x.md", hdr + "Spearmint studied the deadline.\n", False),
    ]
    if real is not None:
        cases += [
            ("real COR-G03-001 doc", doc, real, False),
            ("reference value drift", doc, real.replace("| 14 moves |", "| 16 moves |"), True),
            ("reference blocker drift", doc,
             real.replace("| 10000/20000/30000 | 9 |", "| 10000/20000/30000 | 8 |"), True),
            ("reference row removed", doc,
             re.sub(r"^\| Level03 .*\n", "", real, flags=re.MULTILINE), True),
            ("reference commit missing", doc, real.replace(REFERENCE_COMMIT, "deadbeef"), True),
            ("proposal without pending marker", doc,
             real.replace("shells (proposal pending owner approval, `COR-G01-009`)",
                          "shells (`COR-G01-009`)"), True),
            # 4. one pending label per creative choice, including level names
            ("level name without own label", doc,
             real.replace('Level name "Current Line" (proposal pending owner approval).',
                          'Level name "Current Line".'), True),
            ("two choices share one label", doc,
             real.replace("Collected piece: shells (proposal pending owner approval, "
                          "`COR-G01-009`). Goal display: a filling reef basket",
                          "Collected piece: shells, shown in a filling reef basket"), True),
            ("quoted choice label not adjacent", doc,
             real.replace('"rainbow pearl" (proposal pending owner approval), taken from the '
                          'product thesis', '"rainbow pearl" from the product thesis (proposal '
                          'pending owner approval)'), True),
            ("world choice without label", doc,
             real.replace("World: Tropical Lagoon (proposal pending owner approval).",
                          "World: Tropical Lagoon."), True),
            # 1. score targets and goal counts in proposals
            ("proposal score target", doc,
             real.replace("Teach swap and 3-match", "Reach 5000 points. Teach swap and 3-match"),
             True),
            ("proposal goal count", doc,
             real.replace("Teach swap and 3-match", "Collect 12 items. Teach swap and 3-match"),
             True),
            ("proposal goal count word", doc,
             real.replace("Teach swap and 3-match", "Clear twenty tiles. Teach swap and 3-match"),
             True),
            ("proposal score with comma", doc,
             real.replace("Teach swap and 3-match", "Target score is 15,000. Teach swap and "
                          "3-match"), True),
            # 5. ads/IAP/timer inside proposals
            ("proposal timer", doc,
             real.replace("Teach the 5-match colour special", "Use a countdown timer to teach the "
                          "5-match colour special"), True),
            ("proposal rewarded ad", doc,
             real.replace("No blockers and no specials are required.",
                          "No blockers and no specials are required. A rewarded ad gives extra "
                          "moves."), True),
            ("proposal IAP", doc,
             real.replace("Teach swap and 3-match", "Offer IAP boosters. Teach swap and 3-match"),
             True),
            ("shared constraint removed", doc,
             real.replace("no ads, IAP prompts, tracking or forced monetization",
                          "light monetization"), True),
            ("proposal with balance numbers", doc,
             real.replace("Teach swap and 3-match", "Teach swap and 3-match in 20 moves"), True),
            ("engine mapping claimed verified", doc,
             real.replace("| `GoalKind.ClearObstacle` plus an Engine obstacle capability ID | "
                          "NOT_VERIFIED |",
                          "| `GoalKind.ClearObstacle` plus an Engine obstacle capability ID | "
                          "VERIFIED |"), True),
            ("not-frozen statement removed", doc,
             real.replace("not frozen", "frozen").replace("NOT frozen", "frozen"), True),
            ("MIT non-reliance removed", doc,
             real.replace("does not rely on the MIT licence", "uses the MIT licence"), True),
        ]
    tasks_cases = []
    if real_tasks is not None:
        tasks_cases = [
            ("real TASKS.md", real_tasks, False),
            ("G03-001 checked off", real_tasks.replace("- [ ] **COR-G03-001", "- [x] **COR-G03-001"),
             True),
            ("G03-001 note missing", re.sub(r"(\*\*COR-G03-001 .*?\[CLAUDE_AUTO\]\*\*).*",
                                            r"\1", real_tasks), True),
            ("other row checked off", real_tasks.replace("- [ ] **COR-G00-001", "- [x] **COR-G00-001"),
             True),
            ("G03-001 row deleted", re.sub(r"^- \[ \] \*\*COR-G03-001.*\n", "", real_tasks,
                                           flags=re.MULTILINE), True),
        ]
    # 2. only the COR-G03-001 row may differ from the base TASKS.md
    diff_cases = []
    if real_tasks is not None:
        g03 = next(l for l in real_tasks.splitlines() if G03_ROW.match(l))
        g03_orig = g03.split("[CLAUDE_AUTO]**", 1)[0] + "[CLAUDE_AUTO]**"
        diff_cases = [
            ("TASKS identical to base", real_tasks, real_tasks, False),
            ("G03-001 note edited", real_tasks, real_tasks.replace(g03, g03 + " More notes."),
             False),
            ("G03-001 original text edited", real_tasks,
             real_tasks.replace(g03, g03.replace("Document first 3", "Document first 4")), True),
            ("G03-001 note on base without note", real_tasks.replace(g03, g03_orig), real_tasks,
             False),
            ("other row edited", real_tasks,
             real_tasks.replace("**COR-G00-001 Verify prerequisite releases**",
                                "**COR-G00-001 Verify prerequisite releases** note"), True),
            ("gate text edited", real_tasks,
             real_tasks.replace("All 5 game repos remain gated", "All 5 game repos are open"),
             True),
            ("row added", real_tasks, real_tasks + "- [ ] **COR-G13-001 New**\n", True),
            ("row removed", real_tasks,
             re.sub(r"^- \[ \] \*\*COR-G05-001.*\n", "", real_tasks, flags=re.MULTILINE), True),
        ]
    failures = 0
    total = 0
    for label, name, text, expect in cases:
        got = check_text(name, text, base)
        ok = bool(got) == expect
        total += 1
        failures += 0 if ok else 1
        print(f"{'PASS' if ok else 'FAIL'} self-test: {label} -> {len(got)} violation(s)")
        if not ok and got:
            for g in got:
                print("      ", g)
    for label, text, expect in tasks_cases:
        got = check_tasks(text)
        ok = bool(got) == expect
        total += 1
        failures += 0 if ok else 1
        print(f"{'PASS' if ok else 'FAIL'} self-test: {label} -> {len(got)} violation(s)")
        if not ok and got:
            for g in got:
                print("      ", g)
    for label, base_text, text, expect in diff_cases:
        got = check_tasks_unchanged(base_text, text)
        ok = bool(got) == expect
        total += 1
        failures += 0 if ok else 1
        print(f"{'PASS' if ok else 'FAIL'} self-test: {label} -> {len(got)} violation(s)")
        if not ok and got:
            for g in got:
                print("      ", g)
    print(f"self-test: {total - failures}/{total} cases behaved as expected")
    return 1 if failures else 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--self-test"]:
        sys.exit(self_test())
    if not args:
        sys.exit(run())
    if len(args) == 2 and args[0] == "--base" and args[1]:
        sys.exit(run(args[1]))
    print(__doc__, file=sys.stderr)
    sys.exit(2)
