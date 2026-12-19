# road_linkers refactor – what's left

Branch: `new_structure_of_nitting_roads` (started at cff1e39; items 11–17 are uncommitted on top of 66f477b)

## Current state

- `scenariogeneration/xodr/road_linkers.py` has the new design:
  - `RoadBuilder` builds a `BaseAdjusterFactory` for each road.
  - The factory picks a `RoadAdjuster`: `SimpleRoadAdjuster` or `AdjustableRoadAdjuster`.
  - Each connection is handled by a `_ConnectionAdjuster` subclass (`RoadPreAsPreAdjuster`, ..., `PrePreDirectAdjuster`, ...), which uses an `_OffsetCalculator*` and `_AdjustableData*`.
- **`OpenDrive.adjust_startpoints` now uses the new code** (item 11), and the old placement code is deleted. The full suite passes (1688 tests).
- `tests/test_example_geometry.py` pins the placement of every road in every `examples/xodr` example (see 11).
- (Before item 11: `tests/test_road_adjusters.py` had 232 passing tests, 81 at the start of the review, and the full suite had 1488. `opendrive.py` still used the old `adjust_startpoints` / `_adjust_road_wrt_neighbour` / `_create_adjustable_planview`.)

### Experiment (before item 11): old `adjust_startpoints` swapped for a `RoadBuilder` loop

I tried the new classes in place of the old code (scratch patch only, nothing in the repo changed). The loop was: fix roads that already have a set start point, otherwise the first normal road, then run all adjusters until every road is adjusted. Then I compared the geometry of every `examples/xodr` network with the old algorithm:

| Result | Examples |
|---|---|
| Identical geometry | 26 of 31 (after fixes 1–10), incl. adjustable_planview, common_junction_creator, full_junction, highway_example, road_merge/split |
| **Stuck** (no adjuster can progress) | `direct_junction_creator`, `highway_bridge_example`, `highway_exit_with_lane_types`, `road_with_lane_adjustment`, `super_elevation_automation_example` – all use direct junctions, which `RoadBuilder` doesn't resolve yet (12, now fixed) |

With a scratch-only `RoadBuilder` extension that creates one `BaseAdjusterFactory` per direct-junction pair (a rough version of item 12), **all 31 examples give the same geometry as the old algorithm**. That extension is now in `RoadBuilder` itself (item 12, fixed). The full suite on the new path then had 8 failures, all in `test_opendrive.py`: AdjustablePlanview next to junctions (13, now fixed), the `MixingDrivingDirection` checks (15) and `test_link_road` (17). After 12–15, only `test_link_road` (17) remained, and item 11 fixed that too.

---

## 1. Bugs in `road_linkers.py` (found by the experiment or by reading the code)

1. ~~**Offset is not perpendicular when the heading isn't 0 or π.**~~ **FIXED.** `_ConnectionAdjuster` now uses `sign·(-sin h, cos h)`. Only the common-junction adjusters with `_offset_def_sign = 1` were affected. Tests with rotated headings were added: `test_junction_connections_rotated` and `test_direct_adjusters_rotated`. `highway_example` and `highway_example_with_merge_and_split` now match the old algorithm.
2. ~~No "already adjusted" guard in `AdjustableRoadAdjuster.adjust_roads`~~ **FIXED**: a second call returns 0.
3. ~~An AdjustablePlanview road treated as a normal neighbour~~ **FIXED**: `SimpleRoadAdjuster` skips neighbours whose planview is still an `AdjustablePlanview`. The `adjustable_planview` example now matches the old algorithm.
4. ~~`center_roadmark()` called as a method~~ **FIXED.** This path (lanes taken from the neighbours, no `center_road_mark`) is now tested.
5. ~~`_create_for_adjustable_planview` checked `and` instead of `or`, and its variables could be unbound~~ **FIXED**: it now raises `UndefinedRoadNetwork` for a missing neighbour or a neighbour that doesn't link back.
6. ~~`_create_for_connecting_road` variables could be unbound~~ **FIXED**: it now raises `UndefinedRoadNetwork`.
7. ~~`SimpleRoadAdjuster` had no `None` check~~ **FIXED**: a connection without an adjuster is skipped. If the predecessor can't be used, the successor is tried. Inconsistent normal-road links are reported since item 15.
8. ~~Wrong width polynomial in `_calc_offset_width`~~ **FIXED**: widths use `lane.get_width(s)`, with `s` relative to the start of the lane section (`_lanesection_local_s`). `_AdjustableData` uses the same helper, and `_get_s_start` / `_get_s_end` are merged into `_get_s`. Tested with an incoming road whose lanes change width over two lane sections and several width records: the placement must equal that of a constant-width road with the same widths at the contact point (common junction, direct junction, AdjustablePlanview). The old `_calculate_lane_offset_width` has the same bug, so the new code now deliberately differs from the old code for such roads.
9. ~~Sign rule for two-sided connecting roads~~ **CHECKED, no placement bug.** I used the lane links from `create_lane_links` as ground truth: linked lanes must meet at their inner edges. Every one-sided connecting road is placed correctly, in every combination of contact points, offsets ±1/±2, fixed road and a rotated heading (the old algorithm got 64 of 144 right). For two-sided connecting roads with a non-zero offset, `create_lane_links` shifts the lane ids outwards on *both* sides (e.g. 1→2 and −1→−2), so no placement can satisfy the links; a two-way road shifted sideways would put one direction onto oncoming lanes anyway. Offset 0 is correct. The new code always aligns the right lanes, while the old code's choice varied by case. The rule is now documented in `_OffsetCalculatorCommonJunciton`, and `test_connecting_roads_meet_their_linked_lanes` covers it.
10. ~~Direct-junction detection with `len(...) == 1`~~ **FIXED**: the factory now checks whether the given neighbour is in the main road's `pred/succ_direct_junction` dict, and which end the neighbour connects with (from the neighbour's own dict, with the junction link as fallback). Fixing this exposed a bigger bug in `_OffsetCalculatorDirectJunciton`, rewritten as follows:
    - It always summed the *main* road's lanes. The skipped lanes belong to the *wide* road, so the result was wrong whenever the two roads' lane widths differ, and on the wrong side whenever main was the wide road.
    - It now follows `DirectJunctionCreator`'s convention, documented in the class: the wide road is the one with more lanes on the skipped side, and its first |offset| lanes are summed at its contact point.
    - Verified with `test_direct_junction_creator_lanes_meet`. It covers 32 creator-built layouts, with either road as main and either road fixed, and checks that every lane pair the creator links meets.
    - **Existing tests replaced:** the hand-written per-case `TestDirectAdjusters` tests (24, incl. the duplicated `test_both_lanes_pre_suc_suc_set`) used offsets the creator never writes. In head-on cases (start-start, end-end) the creator gives both roads the *same* sign, while the tests used opposite signs. Some tests also had mirrored expected values: in 12 of the 24 layouts the old code (with creator offsets) disagreed with them. They are replaced by one table-driven `test_direct_junction`: offsets come from `DirectJunctionCreator`, and expected positions come from the old algorithm, with which the new code agrees in all 24 cases.

## 2. Functionality not ported yet

11. ~~**Integrate into `OpenDrive`.**~~ **DONE.** `OpenDrive.adjust_startpoints` keeps its name and API, and is now a short driver around `RoadBuilder`:
    1. it places the roads with a fixed start point;
    2. if none is placed, it places the first normal road (not a connecting road or an AdjustablePlanview) as the pivot;
    3. it creates all adjusters up front, so link errors (15) surface before anything moves;
    4. it runs them until every road is placed, and raises the old `UndefinedRoadNetwork` message when a pass places nothing.
    - **Deleted** from `opendrive.py` (−1220 lines): `_adjust_road_wrt_neighbour` (with the debug print, item 18), `_calculate_lane_offset_width`, `_connection_sanity_check` (replaced by 15) and `_create_adjustable_planview`.
    - **Imports:**
      - `opendrive.py` no longer needs `pyclothoids`, `Spiral`, `LaneDef`, `create_lanes_merge_split` or `std_roadmark_solid`. The `xodr` namespace is unchanged (checked with `dir(xodr)`), because these are still exported by their own modules.
      - **Circular import:** none any more. `road_linkers` imports each name from its own module, and `Road` only under `TYPE_CHECKING` (with `from __future__ import annotations`), since it is only used in type hints. `opendrive.py` imports `RoadBuilder` at module level as `_RoadBuilder`. The leading underscore keeps it out of the `xodr` namespace, which `xodr/__init__.py` fills with `from .opendrive import *`.
    - **Checks:**
      - Every example was built with the committed old algorithm (exported with `git archive`) and with the new code, in separate processes. Positions agree to 1e-6 and headings too, for 31 of 32 examples.
      - `all_possible_connections` differs on the 13 roads the old algorithm misplaces (7, 11, 14, 16, 17, 20–23, 30, 31, 102, 112). With the new code all 124 linked lane pairs meet.
    - **Regression test:** `tests/test_example_geometry.py` plus `tests/data/xodr_example_geometry.json` hold the start and end pose of all 184 roads in the 32 examples. Run against the old algorithm, it fails exactly `all_possible_connections`.
    - `test_compare_files` only round-trips each example through write/parse, so no reference files had to be regenerated.
12. ~~**Direct junctions in `RoadBuilder`.**~~ **FIXED.** `create_road_adjusters` still makes one factory per road for its `ElementType.road` links, and now also makes **one factory per direct-junction connection**: `BaseAdjusterFactory(road, pre=neighbour)` for each entry in `pred_direct_junction`, and `suc=neighbour` for each entry in `succ_direct_junction`. A road can therefore have any number of neighbours on one side, and the `RoadAdjuster` model (one pre / one suc) stays unchanged. Each connection gets a factory from both roads; the second one is a no-op once both are placed. **Revised:** `RoadBuilder.create_factories()` now makes one factory per road, and `BaseAdjusterFactory.create_road_adjusters()` returns one adjuster for the road links plus one per direct-junction neighbour (same adjusters, same order as before).
    - AdjustablePlanview roads get no direct-junction factories, because they need both neighbours at once. Since 13 they get one factory with all their candidates instead. Their neighbours' factories skip them until they are created.
    - A road with a direct-junction dict but no junction link no longer raises `AttributeError` in the factory (`_junction_id`).
    - The unused, hard-coded `_create_for_direct_junction` is removed.
    - Tests: `TestBuilderDirectJunction` (19 tests): factory pairs, a road with both a road link and a direct junction, AdjustablePlanview skipped, and a split + ramp network (two neighbours after one road end, then a second direct junction). In that network every road is the fixed one in turn, two roads are flipped, and each lane pair the creators link must meet. All 19 fail with the old builder.
    - With a plain `RoadBuilder` driver (no scratch extension) all 31 examples give the same geometry as the old algorithm, except `all_possible_connections`. There the old algorithm misplaces roads 7, 11, 14, 16, 17, 20–23 and 30. The new code places 36 of 36 roads, with 0 problems in 124 lane pairs.
13. ~~**AdjustablePlanview next to junctions.**~~ **FIXED.**
    - **Creators** (`junction_creator.py`, `_check_adjustable_planview`): supported where the old algorithm worked, which is a direct junction at either end and a common junction at the road's start. They raise `GeneralIssueInputArguments` for the two cases that crashed before: a common junction at the road's end, and lanes taken from the neighbours.
    - **New algorithm:**
      - **Candidates per side.** `AdjustableRoadAdjuster` now takes a list of candidates for each side instead of one predecessor and one successor. A road link gives one candidate. A junction gives one per road reached through it: every road in the direct-junction dict, and every connecting road of the junction that links back. The road is created from the first *placed* candidate on each side, chosen when the adjuster runs. `predecessor_data` / `successor_data` hold the candidate used.
      - **`AdjustableJunctionData`** gets the pose from the `_ConnectionAdjuster` that would place a normal road there, so junction lane offsets work exactly as for normal roads:
        - direct junction: the Adjustable road is the main road of a direct adjuster, and the pose is its `main_pose_from_neighbor`;
        - common junction: the connecting road is the main road, and the pose is its `neighbor_pose_from_main`.
        `_ConnectionAdjuster` was split into `main_pose_from_neighbor` / `neighbor_pose_from_main` (pose only) plus the existing `adjust_*` methods. That split is a pure refactor.
      - **Placeholder lanes:** an offset can sum the Adjustable road's own lanes at its end, when it is the wide road of a direct junction. Those are the placeholder lanes `create_road` builds before the geometry exists. `create_road` now stores their length in `AdjustablePlanview._lanes_length`, and `_lanesection_local_s` uses it. With `lane_width_end` the end widths are the same once the road is created.
      - `RoadBuilder` always creates a factory for an Adjustable road, with its road neighbours and its junction neighbours (`_junction_neighbors`). A badly linked road therefore raises instead of never being created.
      - **Errors** (`UndefinedRoadNetwork`):
        - no road connected through the junction;
        - lanes taken from the neighbours while a side is a junction;
        - a junction neighbour that links back inconsistently.
      - Hand-made junctions work too, including a common junction at the Adjustable road's end, which the creator rejects.
    - **Tests:** `TestAdjustablePlanviewJunction` (79 tests).
      - Direct junction: either end of the Adjustable road and of the neighbour; same lanes, Adjustable wide (also widening with `lane_width_end`) or narrow; either road as the creator's incoming road; rotated.
      - Common junction through the creator, with offsets ±1/±2 and rotated, plus a hand-made common junction at the road's end.
      - Every linked lane pair must meet and the headings must match.
      - Mutation checks: the committed code fails 78 of 79. Without the placeholder length, exactly the 8 widening cases fail.
    - **On the new path**, the restored `test_adjustable_geometry_*_junction_*` tests (5) pass. `test_opendrive.py` then failed only `test_link_road` (17) and the two `..._wrong_types_*` tests (15, now fixed).
14. ~~**Lane offsets for AdjustablePlanview.**~~ **FIXED** by 13: offsets come from the connection adjusters, so the unused `_recalculate_xy` and the `# add recalculate here` comments are removed. Road links between normal roads never have an offset.
15. ~~**Connection sanity check.**~~ **FIXED.** `BaseAdjusterFactory._check_road_link` checks every road link when the adjusters are created. The main road's link to the neighbour has a contact point, which names the end of the neighbour it touches. The neighbour must link back *at that end*:
    - normal road: to the main road, with the contact point of the main road's end;
    - connecting road: to the main road's junction.

    It returns which end of the neighbour is touched, and the adjuster or data class is chosen from that. Before, the choice came from the neighbour's back-link alone, and the contact point was ignored. It is used for normal roads, connecting roads and the road links of AdjustablePlanview roads.
    - **Errors:**
      - a neighbour that links back at the wrong end or with the wrong (or missing) contact point → `MixingDrivingDirection`, as in the old `_connection_sanity_check`;
      - a neighbour that does not link back at all → `UndefinedRoadNetwork` (kept from fixes 5 and 6).
    - **Stricter than the old code**, which only checked the neighbour a road happened to be placed from. Every road link is now checked up front, whatever the placement order. No example or existing test is affected.
    - **Item 7 is kept:** a neighbour the main road has no road link to (a factory built by hand) still gets no adjuster, instead of raising.
    - **Tests:** `TestConnectionSanityCheck` (47 tests): every combination of link sides and contact points between two roads (also with an AdjustablePlanview as main), connecting roads against each end of the incoming road, and a missing contact point. The expected result is computed independently in the test. The code before this fix fails all 37 error cases.
    - **On the new path**, `test_odr_road_patching_connection_types_wrong_types_*` now pass. `test_opendrive.py` only fails `test_link_road` (17).
16. ~~Elevation~~ **DONE** (uncommitted): `adjust_elevations` runs on `ElevationRoadAdjuster`, using the 8 `_ConnectionAdjuster` classes (profile methods next to the pose methods), the factory's `_side_connections` (shared with AdjustablePlanview) and the factory's `create_superelevation_adjusters()` / `create_elevation_adjusters()`; `OpenDrive` creates the factories once (`RoadBuilder.create_factories()`). See `elevation_linkers_TODO.md`; only the fate of `ElevationCalculator` is open.
17. ~~**Links to roads that aren't in the network.**~~ **FIXED** (needed for 11, otherwise `test_link_road` breaks). `RoadBuilder._road` returns `None` for a road that isn't in the network. Road links, direct-junction entries and junction neighbours to such roads are ignored, as the old code did. A road that then can't be placed still gets the usual `UndefinedRoadNetwork`.

## 3. Cleanup before merge

18. ~~Remove the debug `print(...)` in `_adjust_road_wrt_neighbour`~~ (deleted with the old code, see 11).
19. Remove the scratch files from the repo root: `simple_junction_offsets.py`, `some_stuffs.py` (both committed), plus the untracked `out.txt` and `out_left_correct.txt`.
20. Tests:
    - ~~`test_both_lanes_pre_suc_suc_set` is defined twice~~ (gone with the table-driven `test_direct_junction`, see 10).
    - ~~`test_no_adjuster` has no asserts~~ (fixed together with 7).
    - Remove the commented-out `CalcOffset*` imports.
    - ~~Add the `examples/xodr` geometry comparison as a test before deleting the old code~~ (`test_example_geometry.py`, see 11).
21. Naming and typing:
    - Typos: `Junciton` → `Junction`, `possitive` → `positive`, error message lists `'lane_offset_suc'` twice.
    - `wrap_pi` returns [0, 2π), which the name doesn't suggest.
    - Type hints say `_AdjustableData` / `_ConnectionAdjuster`, but the code passes the classes (`type[...]`).
    - ~~`_get_s_start` and `_get_s_end` are identical~~ (merged, see 8).
    - Inconsistent `lanesection` / `offset_key` choices for the "normal road" variants of `RoadSucAsPreAdjuster` / `RoadPreAsSucAdjuster` (harmless because the normal calculator returns 0, but confusing).
    - Docstrings are missing on the concrete adjuster/data classes, the factory and `RoadBuilder`.
22. Docs: update `docu/Documentation.md` if it describes the patching algorithm, and the changelog.

## Suggested order

1. ~~Fix the sign bug (1) and add rotated-heading tests~~ (done).
2. ~~Fix 2–7 (guards, unbound variables, `None` adjusters)~~ (done).
3. ~~Write the `OpenDrive` driver (11) behind the old API, with the examples comparison as a test.~~ (done)
4. ~~Direct junctions with several neighbours in `RoadBuilder` (12); 10 is done.~~ (done)
5. ~~AdjustablePlanview next to junctions and its offsets (13, 14), the sanity check (15), links to missing roads (17)~~ (done).
6. ~~Offset width calculation for multi-lane-section and multi-width roads (8, 9)~~ (done).
7. ~~Delete the old code paths~~ (done with 11), then cleanup (19–22).
