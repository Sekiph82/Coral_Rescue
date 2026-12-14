#!/usr/bin/env python3
"""Offline checks for Coral Rescue design drafts and the COR-G03-001 TASKS.md row.

Scope: Markdown files under design/ plus the root TASKS.md. Standard library only; no network,
no Unity. These are pre-gate documentation hygiene checks. They are NOT a legal/IP clearance,
NOT Unity/device evidence and NOT an independent audit.

Usage:
    python tools/check_design_docs.py              # check design/ and TASKS.md
    python tools/check_design_docs.py --self-test  # prove each check rejects bad input

Exit code 0 = all checks passed, 1 = at least one violation, 2 = usage/setup error.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DESIGN_DIR = REPO_ROOT / "design"
TASKS_FILE = REPO_ROOT / "TASKS.md"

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

# No exact reference layouts: any cell coordinate pair such as "(3,4)" is rejected.
COORDINATE = re.compile(r"\(\s*\d+\s*,\s*\d+\s*\)")

# Product thesis: matching restores habitats; do not depict animals being harmed.
HARM_TERMS = re.compile(
    r"(?<![A-Za-z])(kill(?:s|ed|ing)?|harpoon(?:s|ed|ing)?|hunt(?:s|ed|ing)?|poison(?:s|ed|ing)?"
    r"|blood(?:y)?|injur(?:e|es|ed|ing|y)|slaughter\w*|dead\s+(?:fish|turtle|dolphin|coral))"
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
            if PENDING not in m.group(0).lower():
                errors.append(f"{name}: proposal {m.group(1)} lacks '{PENDING}'")
            if re.search(r"\b\d+\s*(?:moves|seconds)\b|\b\d+\s*x\s*\d+\b", m.group(0)):
                errors.append(f"{name}: proposal {m.group(1)} states balance numbers; "
                              "those belong to Factory authoring")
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
    return errors


def check_text(name: str, text: str, base: Path) -> list[str]:
    errors = []
    if name.lower() != "readme.md":
        errors += check_headers(name, text)
    errors += check_copy_markers(name, text)
    errors += check_regex(name, text, COORDINATE, "exact cell coordinate (no reference layouts)")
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


def run() -> int:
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
    errors += check_tasks(TASKS_FILE.read_text(encoding="utf-8"))
    for err in errors:
        print("FAIL", err)
    print(f"checked {len(files)} design file(s) + TASKS.md, {len(errors)} violation(s)")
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
             real.replace("is a proposal pending owner approval (`COR-G01-009`)",
                          "is decided (`COR-G01-009`)"), True),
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
    print(f"self-test: {total - failures}/{total} cases behaved as expected")
    return 1 if failures else 0


if __name__ == "__main__":
    if len(sys.argv) > 2 or (len(sys.argv) == 2 and sys.argv[1] != "--self-test"):
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    sys.exit(self_test() if sys.argv[1:] == ["--self-test"] else run())
