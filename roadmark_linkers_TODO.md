# Roadmark adjustment on the road_linkers structure – analysis and draft

Branch: `new_structure_of_nitting_roads` (on top of 66f477b, road_linkers items 11–17 uncommitted). Revised after the elevation analysis (`elevation_linkers_TODO.md`). Like elevation, roadmarks reuse the `_ConnectionAdjuster` classes, the factory's per-side connection list and a `RoadAdjuster` subclass with `priority()` (section 3; revision notes in section 7).

Goal: rewrite `OpenDrive.adjust_roadmarks` on the same building blocks as `road_linkers.py`:
- a builder finds each road's neighbours and which ends meet;
- a scheduler decides which road is adjusted next, from its adjusted neighbours;
- a pluggable helper does the part that differs per domain: lane offsets in planview, lane mapping for roadmarks, heights for elevation.

## Status (implemented, not committed yet)

The rewrite is done; the rest of this file is the original analysis, kept for reference. Like planview and elevation, `lane.py` only holds the data, queries and setters, and everything that decides what continues what lives in `road_linkers.py`.

- **`lane.py` keeps:** `RoadLine` state and its setters `adjust_remainder` / `adjust_soffset` / `shift_soffset` (plus `_calculate_remainder_of_line`), `Lanes.roadmarks_adjusted`, and a new query `Lanes.eval_laneoffset_at_s`. All old roadmark logic in `Lanes` (`_get_previous_remainder`, `_validity_check_…`, `_check_valid_mark_type`, `_get_seg_length`, `_adjust_for_missing_line_offset` and the two 170-line walks) is gone, and the L1–L10 bugs went with it.
- **Removed:** `Lanes.adjust_road_marks_from_start/_end` (first deprecated, then removed with their 8 `tests/test_lane.py` cases). Use `OpenDrive.adjust_roadmarks`.
- **`road_linkers.py`, roadmark section:**
  - no module-level helpers: the matching rules and boundaries are static methods of `_RoadmarkJoint` (`broken_lines`, `same_pattern`, `continued_offset`, `pattern_shift`, `lane_boundaries`, `road_end_boundaries`, constants `BROKEN_MARK_TYPES`, `TOLERANCE`), the walk inside a road is on `RoadmarkRoadAdjuster` (`adjust_lanes`, `_lanesection_length`, `_add_partial_marks`, the latter was `_adjust_for_missing_line_offset`);
  - `_RoadmarkJoint` pairs the lines on two sides of a joint, by boundary position, toffset (negated when flipped) and pattern. The same class is used between lane sections (`between_lanesections`, which tries the linked lane first where boundaries coincide) and between roads (`between_roads`). This replaces the planned `_LaneMapper*` (decision 6.1);
  - `RoadmarkRoadAdjuster.adjust_lanes(lanes, road_length, from_end, continued)` walks the lane sections of one road;
  - **no tuples between the classes:** small frozen dataclasses `Pose` (x, y, h; `of`, `turned`, `shifted`, `along`, `lateral`), `Contact` (road, at_end), `Profile` (value, slope), `LaneBoundary` (lane, position) and `ContinuedLine` (lane, line, value). `_ConnectionAdjuster` finds its contact points from `main_from_end` / `neighbor_from_end`, so the `main_point` / `neighbor_point` method-name strings are gone;
  - `_ConnectionAdjuster.main_roadmarks_from_neighbor()` / `neighbor_roadmarks_from_main()`, `_SideConnection.roadmarks_for_road()`, `RoadmarkRoadAdjuster` (priority 1 normal road next to an adjusted normal road, 2 connecting road, 3 normal road reached only through a junction), `BaseAdjusterFactory.create_roadmark_adjusters()`; `Road.is_adjusted("roadmarks")`.
- **Driver:** `OpenDrive.adjust_roadmarks` runs `adjust_by_priority` and seeds the first normal road of each unconnected part (decision 6.2).
- **Loops:** a road can only continue its neighbours at one end. `RoadmarkRoadAdjuster.check()` warns about every adjusted neighbour whose lines it does not continue, only when they are actually shifted. In `all_possible_connections` this happens once (road 14 / road 115).
- **Types (decision 6.4):** broken, broken_broken, solid_broken, broken_solid; only lines with a length and a space are touched. Lanes with several RoadMarks along s are skipped.
- **Results:** in `road_with_lane_adjustment` the old code left 12 joints shifted (roads 2/100/101 and 1/3/4), now none. `super_elevation_automation_example` and `road_with_speed_signs` are unchanged.
- **Tests:** `tests/test_roadmark_adjusters.py`.

---

## 1. How it works today

Two layers:

- **`OpenDrive.adjust_roadmarks`** (`opendrive.py:1145`, ~170 lines) decides the order:
  1. It adjusts the first road in `self.roads` from its start with `soffset = 0`.
  2. It then loops over all roads. For each adjusted road it follows `successor` and `predecessor`:
     - a road link calls `adjust_road_marks_from_start` or `_from_end` on the neighbour;
     - a junction link walks `junction.connections` where `incoming_road == r` and adjusts the connecting road.
  3. It stops when a counter reaches `len(self.roads)`.
- **`Lanes.adjust_road_marks_from_start/_end`** (`lane.py:469` / `641`, ~350 lines, almost duplicated) does the work inside one road:
  1. It runs a validity check per road side.
  2. It walks the lane sections from one end, in order.
  3. For each broken lane mark it gets the "previous remainder" (`_get_previous_remainder`). This comes from the connected road's lane section at the road's edge, or from the neighbouring lane section inside the road.
  4. It sets each line's `soffset` / `_remainder` through `RoadLine.adjust_remainder` / `adjust_soffset`.

The continuity rule itself, in `RoadLine`, is correct and short: at a join the two gaps add up to one `space`. That is `main = space - neighbour`, where a side touching the join with its start uses `soffset` and a side touching it with its end uses `_remainder`. Everything around it is the problem.

## 2. Bugs found

Checked with scratch scripts in `/tmp/claude-1000/s/544751624711/scratchpad/rm/`. Nothing in the repo was changed.

### In `OpenDrive.adjust_roadmarks`

| # | Bug | Evidence |
|---|---|---|
| R1 | **Infinite loop** when any road isn't reachable from the first road, e.g. two unconnected roads. The counter never reaches `len(roads)`. | `probe.py`: two separate roads time out |
| R2 | The counter is incremented even when the neighbour was already adjusted, so it counts calls, not roads. It only works because the for-loop finishes a full pass before the `while` checks it. | code reading |
| R3 | A successor junction passes `lanesections[0]` of the incoming road. It should pass `[-1]`, the end that touches the junction. A predecessor junction passes `[-1]` and should pass `[0]`. Only wrong for multi-lane-section roads. | code reading |
| R4 | A predecessor junction always uses `self.junctions[0]` instead of finding the junction by id. | code reading |
| R5 | Junctions are only followed from the incoming road to the connecting road (`conn.incoming_road == r`). For **direct junctions** this means only one of the two roads can push to the other. If the seed is on the "connecting" side, the incoming road is reached only through some other path, or never. | code reading |
| R6 | It crashes on `examples/xodr/all_possible_connections.py`: `IndexError` in `_get_previous_remainder` after 9 of 36 roads. | `apc.py` |

### In `Lanes` (`lane.py`)

| # | Bug | Evidence |
|---|---|---|
| L1 | **Wrong side at end-to-end joins.** `_get_previous_remainder` picks the neighbour's side (left/right) from `contact_point` alone, so it is right for `adjust_road_marks_from_start` but mirrored for `_from_end`. Suc–suc: our right lane takes the pattern of the neighbour's *right* lane, but it continues into the neighbour's *left* lane. | `probe3.py`: suc–suc expected remainders 4/4, got 0/8. Pre–pre and suc–pre are correct. |
| L2 | The existing tests can't see L1: every test road uses the same pattern on both sides. | `tests/test_opendrive.py:645–919` |
| L3 | The lane mapping uses `abs(linked_lane_id) - 1` as a list index, which loses the sign. When the link is missing (direct junctions never get road lane links) it falls back to index 0, the innermost lane, on the same side. Lane offsets in common and direct junctions are therefore mapped to the wrong lane. This crashes (R6) when the neighbour has fewer lanes on that side. | code reading + R6 |
| L4 | Inside a road, the neighbouring lane section's lane is read with `linked_lane_id` **before** it is computed, so it is always lane index 0. | `lane.py:348–360` |
| L5 | `_validity_check_for_roadmark_adjustment` sets `self.center_lane_adjustable` (typo, no underscore), so the center lane is always "adjustable". It also only checks lane sections `0 … n-2`: the last lane section, and every single-lane-section road, is never checked. | `probe.py`: flag stays `True` |
| L6 | A lane without a roadmark raises `IndexError` (`_check_valid_mark_type` reads `roadmark[0]`). | `probe.py` |
| L7 | Only `broken` and `broken_broken` are adjusted. `solid_broken` and `broken_solid` also have broken lines. | code reading |
| L8 | Multi-line marks (`broken_broken`, …) are matched by line index `i_line`. When driving direction flips, the lines swap sides (`toffset` changes sign), so line 0 should match the neighbour's last line. | code reading |
| L9 | Validity is all-or-nothing per road side ("all right lanes have exactly one roadmark"). One irregular lane blocks the whole side. There is no check that the two joined marks have the same definition (`length`, `space`), which the docstring promises ("if the same definition"). | code reading |
| L10 | In `_adjust_for_missing_line_offset`, `line.soffset > line.length + line.soffset` is the same as `line.length < 0`, which is never true. Probably meant `> line.length + line.space`; verify before changing. | code reading |

## 3. Proposed structure (mirrors `road_linkers.py`)

| planview (`road_linkers.py`) | roadmarks (new) |
|---|---|
| `RoadBuilder.create_factories()` | **shared, done:** one factory per road with all its junction neighbours, created once by `OpenDrive` (`elevation_linkers_TODO.md`, status) |
| `BaseAdjusterFactory` | **shared with elevation:** `_side_connections(at_end)` lists every neighbour on a side as a `_SideConnection` (a `_ConnectionAdjuster` plus which road is main). It is split out of the AdjustablePlanview candidate code, with the item 15 checks, and missing roads are ignored. Add a `create_roadmark_adjusters()` method that returns a `RoadmarkRoadAdjuster`. |
| 8 `_ConnectionAdjuster` classes with `main_pose_from_neighbor()` / `neighbor_pose_from_main()` | **the same 8 classes**, which already say which ends meet. Add `main_roadmarks_from_neighbor()` / `neighbor_roadmarks_from_main()`, which return the boundary phases the target road starts from. The lane section at the contact comes from `main_from_end` / `neighbor_from_end`, and `flipped = (main_from_end == neighbor_from_end)`. This replaces the earlier draft of 4 `_RoadmarkConnectionAdjuster` classes. |
| `_OffsetCalculator*` (per class: road, direct or common junction) | `_LaneMapper*` per class: direct classes → `_LaneMapperDirectJunction`, `Road*As*` classes → `_LaneMapperLaneLinks`. It says which neighbour lane boundary continues each main lane boundary (see below). |
| `SimpleRoadAdjuster` / `AdjustableRoadAdjuster` | **`RoadmarkRoadAdjuster(RoadAdjuster)`** with `domain="roadmarks"`, `priority()`, `adjust_roads()` (pull, main road only) and `check()`, like `ElevationRoadAdjuster` (`elevation_linkers_TODO.md` 4b). AdjustablePlanview needs nothing special: once placed, it is an ordinary road here. |
| `adjust_geometries(from_end)` | `Lanes.adjust_roadmarks(total_length, from_end, seed)` (below): seed the road's lines at the contact end and propagate through its lane sections |
| fixed / pivot road | seed road: lines start at `soffset = 0` at its start. One seed per unconnected component. |

### Order: which side a road continues from (new, see M1)

A broken line has one free parameter, its phase. A road can continue the pattern from **one** end, and the other end then breaks unless the lengths happen to fit. (Elevation can fit both ends with a cubic; roadmarks can't.) So the order decides where the pattern breaks, and it should break where it is least visible:

| priority | road |
|---|---|
| 1 | normal road with an adjusted neighbour (road link or direct junction) |
| 2 | connecting road of a common junction with an adjusted incoming road |
| 3 | an incoming road reached only through a connecting road (to cross a junction to unreached roads; one at a time) |

- A road with adjusted neighbours on both sides continues from its predecessor side (deterministic). The break at the other end is reported by a debug-level check, not a warning, because it is expected.
- The same driver loop as elevation (one road at a time, lowest `priority()` first, ties by insertion order). `RoadmarkRoadAdjuster.priority()` implements this table; `ElevationRoadAdjuster` has its own.
- Today's code already has a crude form of this: it only follows junctions from the incoming road to the connecting road. But then roads behind a junction are never reached (R1, R5).

### Lane mapping (`_LaneMapper*`)

A roadmark sits on a lane's **outer boundary**, and the center lane's mark is boundary 0. Map boundaries, not lanes. The planview offset logic in road_linkers solves the same "which lane meets which" question, so it can be used as a check.

- `_LaneMapperLaneLinks` (normal roads and common-junction connecting roads): use the lane's own `predecessor`/`successor` link **with its sign**. The outer boundary of lane L continues as the outer boundary of the linked lane L'. The center boundary of a connecting road with an offset continues as the boundary *inside* the lane linked to its innermost lane (for example, a connecting road starting at incoming lane -2 continues lane -1's mark).
- `_LaneMapperDirectJunction`: direct junctions get no road lane links. Take the mapping from the junction's `Connection` lane links (`links.py:538`), which needs the junctions in the builder. The alternative is to derive it from the `pred/succ_direct_junction` offset and `same_direction`, as `_OffsetCalculatorDirectJunciton` does. **Decision needed** (see 6).
- Line matching inside a multi-line mark: match by `toffset` (negated when `flipped`), not by index (L8).
- Continue only when both marks are broken-type and have the same `length` and `space`. Otherwise start that boundary fresh at the contact (L9).

### Inside one road

Replace the two 170-line `adjust_road_marks_from_start/_end` with one routine (unchanged by the revision):

```python
lanes.adjust_roadmarks(total_length, from_end: bool, seed: dict[(lane_id, toffset), float] | None)
```

- It walks the lane sections from the seeded end and uses the lane links *within* the road to follow lanes across lane sections, which fixes L4 and handles added or removed lanes.
- Per line it is still `RoadLine.adjust_remainder` / `adjust_soffset`.
- Reuse `_lanesection_local_s` / a shared lane-section-length helper instead of `_get_seg_length`.
- Lanes without a mark, or with a non-broken mark, are skipped per lane (L6, L7, L9).
- The validity check moves to per lane (L5).

### Driver in `OpenDrive.adjust_roadmarks`

```python
def adjust_roadmarks(self):
    check every road is planview-adjusted and lane-linked (keep RoadsAndLanesNotAdjusted, see M2)
    adjusters = [a for f in self._get_adjuster_factories()
                 for a in f.create_roadmark_adjusters()]
    same priority loop as adjust_elevations
```

The loop seeds the first unadjusted normal road (`road_type == -1`) whenever nothing else qualifies, one seed per unconnected component. That fixes R1. There is no counter (R2). The junction lookups disappear because the factory resolves neighbours (R3–R5). `self.junctions` is only needed for the direct-junction lane mapping (decision 6.1). Write the priority loop once and share it with `adjust_elevations`.

## 4. Work items

1. **Prerequisites in road_linkers** (from `road_linkers_TODO.md`): items 12 (direct junctions and several neighbours per side in `RoadBuilder`) and 17 (links to missing roads) are done. Item 11 is done too: `OpenDrive.adjust_startpoints` runs on `RoadBuilder`, which `opendrive.py` imports at module level as `_RoadBuilder` (no circular import any more).
   - **Shared with elevation, done** (`elevation_linkers_TODO.md`): the factory refactor (`_SideConnection`, `_side_connections`, `_first_placed` on `RoadAdjuster`), one factory per road from `RoadBuilder.create_factories()` created once by `OpenDrive`, and `adjust_by_priority`. For roadmarks: add `BaseAdjusterFactory.create_roadmark_adjusters()` returning a `RoadmarkRoadAdjuster`, and generalise `adjust_by_priority`'s type hint.
2. `Road.is_adjusted("roadmarks")` → `lanes.roadmarks_adjusted`. (`SimpleRoadAdjuster` isn't reused any more, so `_usable` stays as it is.)
3. `RoadLine`: one helper `continue_from(neighbor_line, neighbor_at_end, main_at_end, seg_length)` on top of `adjust_remainder` / `adjust_soffset`. Check or fix L10.
4. `Lanes.adjust_roadmarks(total_length, from_end, seed)`: a single walk over lane sections with per-lane validity. Keep `adjust_road_marks_from_start/_end` as thin wrappers so `tests/test_lane.py` keeps working, or port those tests.
5. `_LaneMapperLaneLinks` and `_LaneMapperDirectJunction`, with a boundary map: a dict from main `(lane_id, toffset)` to neighbour `(lane_id, toffset)`.
6. `main_roadmarks_from_neighbor()` / `neighbor_roadmarks_from_main()` on `_ConnectionAdjuster`, with the mapper chosen per class. Then `RoadmarkRoadAdjuster` with `priority()` (table in section 3), `adjust_roads()` and `check()`. This replaces the earlier draft of 4 connection classes.
7. New `OpenDrive.adjust_roadmarks` driver. Delete the old method and `_get_previous_remainder` / `_validity_check_for_roadmark_adjustment` once the tests pass.
8. Tests (see 5).
9. **Regression data instead of reference files** (corrected, M3). `tests/test_compare_files.py` stores no reference files: it writes each example to a temporary folder and parses it back. So nothing needs regenerating, but nothing guards the `soffset`s either.
   - Add the `soffset`/remainder of every broken line in the three examples that call `adjust_roadmarks` (`road_with_lane_adjustment`, `super_elevation_automation_example`, `road_with_speed_signs`) to a data file like `tests/data/xodr_example_geometry.json`.
   - Record them **after** the rewrite, once the phase checker passes. They will differ from today wherever L1/L3 applied; note that in the changelog.

## 5. Test plan

- **Phase checker** (like the lane-link checker used for planview): for every pair of joined boundaries, including the inside of a road across lane sections, with the same broken definition, assert `gap_main + gap_neighbor == space`.
- Run the checker on `all_possible_connections` with `adjust_roadmarks()` added. It covers every connection type, common junctions with offsets, and direct junctions wide→narrow and narrow→wide. Add a variant with lane sections and a `broken_broken` center mark.
- **Asymmetric unit tests**: left `space` ≠ right `space`, for all 4 end pairs, with each road as the seed. This catches L1, which the 12 current tests can't.
- Unit tests for each mapper: offsets ±1/±2, both directions, and the center boundary of offset connecting roads.
- Regression: isolated roads terminate (R1); a lane without a roadmark (L6); `solid_broken` (L7).
- Keep the existing 12 `test_roadmark_adjustment_*` tests and the `test_lane.py` tests; their symmetric cases should keep their values.

## 6. Open decisions

1. **Direct-junction lane mapping source:** the junction `Connection` lane links (exact, needs `self.junctions` in the builder) or derived from the `*_direct_junction` offsets (no new input, same convention as `_OffsetCalculatorDirectJunciton`)? Recommendation: lane links, with the offset as fallback.
2. **Seed choice:** the first normal road (as today), or the planview-fixed road when there is one? The priorities in section 3 decide *where* patterns break; the seed only decides the phase origin. Recommendation: the planview-fixed road if there is one, else the first normal road.
3. **Behaviour change:** keep `Lanes.adjust_road_marks_from_start/_end` as public API (they're used directly in `tests/test_lane.py`), or replace them?
4. **Scope of mark types:** include `solid_broken` / `broken_solid`, and lanes with several `RoadMark`s along s (today refused)? Suggest the former now and the latter later.
5. **Priority table** (section 3): are connecting roads the right place for the pattern breaks? Or should incoming roads always win, with connecting roads possibly breaking at both ends?

## Suggested order

1. ~~Road_linkers items 12 and 17~~ (done).
2. ~~Shared factory refactor and priority loop~~ (done with elevation).
3. Items 2–4 (inside-road rewrite) with lane-section tests. This alone fixes L4–L10.
4. Items 5–6 (mappers, connection methods, adjuster) with the asymmetric tests. This fixes L1–L3.
5. Item 7 (driver), then run the phase checker on `all_possible_connections`. This fixes R1–R6 and M1–M2.
6. Item 9 (regression data), then delete the old code.

## 7. Revision notes (after the elevation analysis)

What the first draft missed:

| # | Missed | Change |
|---|---|---|
| M1 | **Order / loop closure.** "Adjust from the first adjusted neighbour, seed when stuck" lets the iteration order decide where patterns break. Elevation shows the same problem as an 11.8 m jump (`elevation_linkers_TODO.md` E2). | Ordered scheduler with a roadmark priority table (section 3). |
| M2 | **Lane links are a precondition.** `_LaneMapperLaneLinks` reads lane `predecessor`/`successor` links. These are only made by `create_lane_links` in `adjust_roads_and_lanes`; `adjust_startpoints` alone isn't enough. Today's guard only checks planview. | Driver checks both; the error message names `adjust_roads_and_lanes()`. |
| M3 | Item 9 claimed `test_compare_files` holds reference files to regenerate. It doesn't, because it round-trips through a temporary folder. | Item 9 now adds regression data. |
| M4 | 4 connection classes plus a factory duplicated the end detection a third time. | Reuse the 8 `_ConnectionAdjuster` classes and the factory's `_side_connections` (same as elevation). |
| M5 | The import note said to import `road_linkers` inside the method. | Module-level `_RoadBuilder` import (done in road_linkers item 11). |
