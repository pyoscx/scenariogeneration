# road_linkers refactoring – what's left

Branch: `new_structure_of_nitting_roads`. Collected 2026-12-19 from `road_linkers_TODO.md`, `elevation_linkers_TODO.md`, `roadmark_linkers_TODO.md` and the work since, and checked against the code.

**Done:**
- planview (`adjust_startpoints`), elevation and superelevation (`adjust_elevations`) and roadmarks (`adjust_roadmarks`) all run on `RoadBuilder` → `BaseAdjusterFactory` → `RoadAdjuster` / `_ConnectionAdjuster`;
- the old algorithms are deleted;
- `lane.py` holds only roadmark data, queries and setters.

The details of the done work stay in the three files above.

---

## 1. Housekeeping before merge

- [ ] **Commit the roadmark work.** It is uncommitted on top of 771ca79: `road_linkers.py`, `lane.py`, `opendrive.py`, `tests/test_roadmark_adjusters.py`, `roadmark_linkers_TODO.md`. The esmini lines in `examples/xodr/all_possible_connections.py` and `super_elevation_automation_example.py` are local and stay out of the commit.
- [ ] Remove the scratch files from the repo root:
  - committed: `simple_junction_offsets.py`, `some_stuffs.py`;
  - untracked: `out.txt`, `out_left_correct.txt`, `esmini_compare/`.
- [ ] Decide what happens to the analysis files `road_linkers_TODO.md`, `elevation_linkers_TODO.md`, `roadmark_linkers_TODO.md` and this one: delete them before merging, or move them to `docu/`.

## 2. Docs and release notes

- [ ] **`docu/Documentation.md`, "Automatic adjustment of roadmarks" (lines 108–114), is outdated.** It says the first road is adjusted and everything follows from it. Describe instead:
  - broken lines continue across lane sections, road links and junctions where they lie on the same boundary with the same length and space;
  - normal roads are adjusted before connecting roads, so patterns break inside junctions;
  - separate parts of the network start from their own first road;
  - loops get a warning;
  - the types covered are broken, broken_broken, solid_broken and broken_solid.
- [ ] Also fix the method name there: `adjust_roadmark` should be `adjust_roadmarks`.
- [ ] **`release_notes.md` needs an entry** (it has no unreleased section yet):
  - **Behaviour changes:**
    - placement fixes, in `all_possible_connections` and for roads whose lane widths vary;
    - superelevation height uses tan (as esmini);
    - elevation slopes of offset roads on a changing superelevation (E10);
    - roadmarks change wherever the old code was out of step, e.g. `road_with_lane_adjustment`;
    - one-sided roads may copy their profile from a different side than before.
  - **Stricter checks:**
    - every road link is checked up front (`MixingDrivingDirection` / `UndefinedRoadNetwork`);
    - the junction creators reject AdjustablePlanview cases that used to crash;
    - `adjust_elevations` needs placed roads (`RoadsAndLanesNotAdjusted`).
  - **Removed:** `Lanes.adjust_road_marks_from_start/_end`; use `OpenDrive.adjust_roadmarks`.
  - **New warnings:** loops that break roadmarks, and profiles that can't match all neighbours.

## 3. Open decisions

- [x] **Removed `ElevationCalculator`** and `_ElevationConnectionHelper` from `elevation.py`, with their 16 tests in `test_elevation.py` (the cases were ported to `test_elevation_adjusters.py`). `xodr.ElevationCalculator` no longer exists: mention it in the release notes for the next version.
- [ ] **Rename `_ConnectionAdjuster`.** It now serves planview, elevation and roadmarks; `_Connection` was suggested (elevation 7.5). Do it in one go with the naming cleanup in section 4.
- [ ] **`adjust_by_priority`:**
  - keep it as a module function, or make it a static method of `RoadAdjuster`?
  - should `adjust_startpoints` use the same driver? It still has its own loop that runs every adjuster until all roads are placed.
- [ ] **Roadmark seed:** it is the first normal road of each part of the network. The TODO had recommended the road with a fixed planview start, if there is one (roadmark 6.2). The choice only moves where the pattern starts.

## 4. Code cleanup in `road_linkers.py`

- [x] **Replaced the 8 `_ConnectionAdjuster` subclasses with one class plus `ConnectionLayout`** (frozen dataclass: `main_from_end`, `neighbor_from_end`, `direct_junction`). Everything else is derived in `_ConnectionAdjuster`:
  - the heading turn: π when the source road touches with its start;
  - the offset calculator, with its lane sections, offset key and the left/right lanes (flipped when the roads meet head-on);
  - the offset sign: −1 for direct junctions, and for road links −1 when the main road touches with its end.

  The factory's `_pre_adjuster_class` / `_suc_adjuster_class` became `_layout(neighbor, at_end)`, and `SimpleRoadAdjuster` takes `predecessor_layout` / `successor_layout`. All 32 examples write byte-identical `.xodr`.
- [x] **Replaced the 4 `Adjustable*As*Data` subclasses with `AdjustableLinkData(main, neighbor, layout)`**: the neighbor's touching end gives the pose and lane section, and a head-on meeting turns the heading by π and swaps left and right lanes. `AdjustableJunctionData` stays a separate subclass.
- [x] **Cleanup done:**
  - typos: `Junciton` → `Junction` (incl. the `_OffsetCalculator*Junction` class names), `possitive` → `positive`, and the `offset_key` error message now lists `'lane_offset_pred'`;
  - `road_linkers.wrap_pi` → `wrap_2pi` (`geometry.wrap_pi` is public as `xodr.wrap_pi` and keeps its name);
  - `SimpleRoadAdjuster._adjust_with_predecessor` / `_adjust_with_successor` → `_adjust_main` / `_adjust_neighbors`, which is what they do;
  - NumPy-style docstrings on every class and function in `road_linkers.py`: one-line summary, `Parameters` / `Returns` / `Raises`, `name : type` with `optional` and defaults. `__init__` methods are left without one; their class documents the parameters;
  - the commented-out `CalcOffset*` imports in `tests/test_road_adjusters.py` are gone;
  - `tests/test_elevation_adjusters.py`: the module docstring says tan.
- [x] ~~The "normal road" variants of `RoadSucAsPreAdjuster` / `RoadPreAsSucAdjuster` pick `lanesection` / `offset_key` inconsistently.~~ Obsolete: `_ConnectionAdjuster._create_offset_calculator` passes the same layout-derived arguments to the normal and the common-junction calculator.

## 5. Small bugs found in passing

- [x] **Fixed:** `RoadLine.adjust_remainder` / `adjust_soffset` now check `is not None` on both optional values, so passing both raises `ToManyOptionalArguments` also when one of them is 0. The `adjust_soffset` message now names its own arguments (`remainder`, `previous_offset`). Tests: `test_roadline_offset_calcs_both_arguments` / `_zero` in `tests/test_lane.py`.

## 6. Known limitations (kept on purpose, possible features)

- **Roadmarks in loops:** a broken line can only be continued from one end of a road, so in a loop the last road can be out of step at its other end. This is warned about (in `all_possible_connections`: road 14 / road 115).
  - Possible feature: stretch the space slightly on such a road, so that both ends fit.
- **Lanes whose roadmark changes along s** (several `RoadMark`s in one lane section, each from its own `soffset`) are skipped by the roadmark adjustment and keep their roadmarks (roadmark 6.4). This is not about broken_broken or solid_broken: those are one `RoadMark` with two lines, and their broken lines are adjusted.
- **Superelevation copied from one side** stays constant, so the lane edges get a small grade kink at that joint, as with the old code.
- **Two-sided connecting roads with a lane offset:** `create_lane_links` shifts the lane ids outwards on both sides, so no placement can satisfy both directions. The right lanes are aligned (road_linkers 9).
- **Elevation in common junctions** is an approximation, because a connecting road only follows its own reference line (see the note in `Documentation.md`; solved in OpenDRIVE 1.8).

## 7. Examples

- [ ] `all_possible_connections`: the postponed item 3 of the example changes. On road 3, a lane section widening to 3 lanes per side towards 4, and a new road at "8" with uneven left and right lanes, connected fully to road 3.
- [ ] Consider calling `adjust_elevations()` / `adjust_roadmarks()` in that example, so it exercises all three domains. Today only the tests call them on it.
