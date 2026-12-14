# COR-G03-001 | First three reference objectives (Daltonbr Level01-03, inspiration only)

Task ID: COR-G03-001 (root `TASKS.md`, milestone COR-G03)
Status: `IMPLEMENTED_PARTIAL` (documentation deliverable only; the row stays `[ ]`)
Owner approval: required for every Coral Rescue creative choice in this note; each one is marked "proposal pending owner approval"
Gate: Unity 6.6 smoke/regression, Level Factory schema match and level authoring stay BLOCKED until ENG-M24, LFX-M14 and VUF-M11 independent PASS
Author: Coral Rescue Claude specialist under the Match3 Master Orchestrator, 2026-12-14. Source base: `Sekiph82/Coral_Rescue` `e629dc4`.

This note is design input for `COR-G03-002..005`. It is not a level pack. It contains no level
JSON, no game code, no imported scene and no reference layout. It does not meet the row's Unity
smoke/regression or independent-audit acceptance (see section 6).

## 1. Purpose and rules

Coral Rescue `TASKS.md` (Dependency and release gates) says the first three early-level intents
are *inspired by* Daltonbr/Match3, whose repository "does not currently establish permission for
code/asset reuse", and that our levels must be created independently on the shared Engine.

- Nothing is imported from the reference project: no C#, `.unity` scene, prefab, sprite, font or
  audio. Only short factual parameters (board size, budget, score thresholds, blocker count) and
  plain-language descriptions are recorded.
- Reference board layouts are described qualitatively only. No cell coordinates are recorded.
- Match, gravity, specials, scoring and goals come from the shared Engine only. This repository
  adds no second match algorithm, gravity or special solver (`TASKS.md` line on Match3-SDK).
- Theme rule from the product thesis: matching restores habitats; no scene shows animals being
  hurt.

## 2. Reference identification and rights

| Field | Value |
| --- | --- |
| Repository | `github.com/daltonbr/Match3` (read through the GitHub API, no clone) |
| Commit inspected | `026af1f6663e8656e8d12616d4d5873c8a308aa0` (committed 2026-11-22) |
| Files read | `Assets/Scenes/Level01.unity`, `Level02.unity`, `Level03.unity` (level component values and pre-placed piece types only); `Assets/Scripts/Level.cs`, `LevelMoves.cs`, `LevelObstacles.cs`, `LevelTimer.cs`, `LevelType.cs`, `PieceType.cs`, `ColorType.cs`, special/blocker rules in `GameGrid.cs`; colour-sprite entries in `Assets/Prefabs/NormalPiecePrefab.prefab` |
| Licence observed | The repository root now has an MIT `LICENSE` ("Copyright (c) 2018-2026 Dalton Lima"). Its README notes third-party course material with its own terms |
| Our position | **Inspiration only.** This note does not rely on the MIT licence. The `TASKS.md` reuse rule predates the licence file; whether it changes anything is an owner/legal decision (`COR-G00-009`, `COR-G11-001`). Any future reuse would need a per-file rights check; nothing here requests it |

## 3. What the three reference levels teach (abstracted)

All three levels use six normal-piece colours (six colour sprites on the shared normal-piece
prefab; the scenes do not change that). Specials in all three: a 4-match makes a row or column
clearer; a 5+ match makes a colour clearer, which removes every piece of the colour it is swapped
with. The only blocker ("bubble") breaks when a match happens in an orthogonally adjacent cell.

<!-- REFERENCE-TABLE:BEGIN -->
| Level | Kind | Board (w x h) | Colours | Budget | Win condition | 1/2/3-star score | Pre-placed blockers |
|---|---|---|---|---|---|---|---|
| Level01 | Moves | 6x7 | 6 | 14 moves | score >= 15000 when moves run out | 15000/18000/21000 | 0 |
| Level02 | Obstacle | 9x9 | 6 | 15 moves | clear every bubble before moves run out | 10000/20000/30000 | 9 |
| Level03 | Timer | 8x8 | 6 | 90 seconds | score >= 50000 when time runs out | 50000/60000/75000 | 0 |
<!-- REFERENCE-TABLE:END -->

Level02 layout, qualitatively: the nine bubbles sit in two staggered rows in the middle of the
board with one more at the side, so almost every bubble touches open cells and ordinary matches
can reach it.

Our observations (own analysis, not upstream text):

1. **Level01: swap and match, one number goal.** Small board, no blockers, target equal to the
   1-star threshold. It teaches "swap two neighbours to make three in a row". A score target is
   abstract and shows no visible progress object.
2. **Level02: first blocker, countable goal.** The counter is "blockers left", which is concrete.
   Winning early turns unused moves into score, rewarding efficiency without punishing slow play.
3. **Level03: time pressure.** Same score idea as Level01 on a bigger board under a 90-second
   clock. No new piece or blocker; specials exist in all three levels but are never taught.

## 4. Coral Rescue level intents (all proposals pending owner approval)

The Coral `TASKS.md` already fixes the teaching order for L1-L4 (`COR-G03-002..005`); it differs
from the reference order. No new task IDs are created. Board size, moves, goal counts, colour
count and star thresholds are **not** proposed here: they come from Level Factory authoring
(`COR-G03-006`) and Engine replay/multi-seed tests (`COR-G03-007`). No reference number is
carried over.

<!-- PROPOSALS:BEGIN -->
- **L1, row `COR-G03-002`.** Level name "First Ripple" (proposal pending owner approval). World: Tropical Lagoon (proposal pending owner approval). Teach swap and 3-match with a guided first swap, pointer and idle hint. Goal: a single collect-piece goal instead of the reference's abstract score target. Collected piece: shells (proposal pending owner approval, `COR-G01-009`). Goal display: a filling reef basket (proposal pending owner approval). No blockers and no specials are required. Reference idea reused: Level01's small, blocker-free start.
- **L2, row `COR-G03-003`.** Level name "Current Line" (proposal pending owner approval). Teach that a 4-match makes a line special, then use it. A controlled opening layout guarantees a 4-match on the first moves; special direction comes from the Engine, never from an unseeded random call. The goal favours clearing a single row or column region. Goal art: a water-current sweep along that line (proposal pending owner approval). Reference idea reused: the shared 4-match rule, which the reference never teaches explicitly.
- **L3, row `COR-G03-004`.** Level name "Pearl Glow" (proposal pending owner approval). Teach the 5-match colour special, or add a second goal if Factory tests show the colour special is too hard to set up. Moves-limited with no countdown clock, because `COR-G03-009` asks for low-pressure teaching and `COR-G12-011` keeps timed modes explicit opt-in. Colour special name: "rainbow pearl" (proposal pending owner approval), taken from the product thesis. Reference idea reused: the Level03 step of keeping the same goal on a bigger board, without its timer.
- **L4, row `COR-G03-005`.** Level name "Reef Cleanup" (proposal pending owner approval). First title-specific obstacle: plastic debris tiles (proposal pending owner approval, `COR-G01-010`) that break when a match happens next to them. Goal display: a visible counter labelled "debris left" (proposal pending owner approval). Clearing the last tile shows a reef-restoration beat (proposal pending owner approval) via `ProgressAction` presentation only, with no rule fork. Alternative objective: carry rescue items to the bottom exit if the Engine rescue goal is confirmed (proposal pending owner approval). Reference idea reused: Level02's adjacent-break blocker, countable goal and early-win move bonus; whether to use the bonus is a `COR-G07` economy decision.
<!-- PROPOSALS:END -->

Sea urchin is not proposed as an early obstacle, because clearing a living animal could read as
harming it.

Shared constraints for L1-L4: identical Engine rules for match/gravity/specials/scoring across the
five games; no ads, IAP prompts, tracking or forced monetization in the first levels; reduced
motion and audio-off must not change outcomes; at most two booster recommendations after repeated
losses (`COR-G03-009`). Tutorial length, readability, move counts and pace are owner acceptance in
`COR-G03-008`.

## 5. Candidate Engine mappings (NOT_VERIFIED, not frozen)

Observed read-only on `Sekiph82/MATCH3_ENGINE` `origin/main` `c1c6118` (2026-11-25). The Engine
contract is **not frozen** until ENG-M24 independent PASS and the `COR-G00-002` pin, so no row is
a commitment.

<!-- ENGINE-MAPPING:BEGIN -->
| Reference concept | Candidate shared concept | Status |
|---|---|---|
| Score target win (Level01, Level03) | Score drives stars only; the win comes from a goal (`GoalKind.CollectPiece`) | NOT_VERIFIED |
| "Clear every bubble" (Level02) | `GoalKind.ClearObstacle` plus an Engine obstacle capability ID | NOT_VERIFIED |
| Rescue alternative for L4 | `GoalKind.RescueDrop` | NOT_VERIFIED |
| Leftover-move bonus (Level02) | Engine post-win leftover-move conversion option | NOT_VERIFIED; enabling it is a COR-G07 decision |
| Timer loss (Level03) | Engine time-loss outcome | Not adopted; timed play stays opt-in (COR-G12-011) |
| Random 4-match special direction | Engine-owned deterministic, seeded special creation | Not adopted from the reference |
<!-- ENGINE-MAPPING:END -->

## 6. Acceptance status for COR-G03-001

| Acceptance clause (`TASKS.md`) | Status | Evidence / reason |
|---|---|---|
| Review reference Level01-03 without copying protected C#, scenes or assets | IMPLEMENTED_PARTIAL | This note; `tools/check_design_docs.py` scans for pasted C#/scene YAML and coordinates; independent QA pending |
| Version/commit identification | IMPLEMENTED_PARTIAL | Section 2 pins upstream `026af1f`; our base `e629dc4`; Engine observation `c1c6118` |
| No divergence from Engine rules | IMPLEMENTED_PARTIAL | Sections 4-5 add no rule; final check needs the frozen Engine (ENG-M24) |
| Matching Level Factory schema where applicable | BLOCKED | Needs LFX-M14 PASS schema |
| Title-specific smoke/regression in Unity 6.6, positive/negative tests | BLOCKED | No Coral Unity project until COR-G00 (ENG-M24, LFX-M14, VUF-M11) |
| Drive-linked audit proof | NOT_VERIFIED | Evidence location under the Claude-only workflow is for the Master/owner to confirm |

The checkbox stays `[ ]` until every clause is met by real evidence and an independent reviewer.

## 7. How the reference values were checked

The builder read the three scene files and scripts at `026af1f` through the GitHub API and
compared board size, budget, target score, star thresholds, pre-placed bubble count and colour
count with the table in section 3. The offline checker (`python tools/check_design_docs.py`)
keeps a frozen copy of those values and fails if the table drifts. This is builder evidence, not an
independent PASS.
