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
- [ ] `tests/test_elevation_adjusters.py:17`: the module docstring still says `t * sin(superelevation)`; it should say tan.

## 3. Open decisions

- [ ] **`ElevationCalculator`** (`elevation.py:406`): it is public and has 16 unit tests, but is no longer used. Keep it, make it a wrapper, or deprecate it? Recommendation: deprecate (elevation 7.1).
- [ ] **Rename `_ConnectionAdjuster`.** It now serves planview, elevation and roadmarks; `_Connection` was suggested (elevation 7.5). Do it in one go with the naming cleanup in section 4.
- [ ] **`adjust_by_priority`:**
  - keep it as a module function, or make it a static method of `RoadAdjuster`?
  - should `adjust_startpoints` use the same driver? It still has its own loop that runs every adjuster until all roads are placed.
- [ ] **Roadmark seed:** it is the first normal road of each part of the network. The TODO had recommended the road with a fixed planview start, if there is one (roadmark 6.2). The choice only moves where the pattern starts.

## 4. Code cleanup in `road_linkers.py`

- [ ] **Replace the 8 `_ConnectionAdjuster` subclasses with one class plus a small input dataclass.**
  - The subclasses (`RoadPreAsPreAdjuster` … `PreSucDirectAdjuster`) contain no logic. Each `__init__` only sets constants:
    - `main_from_end`, `neighbor_from_end`;
    - `main_dir_change`, `neighbor_dir_change` (0 or π);
    - `_offset_def_sign`;
    - which `_OffsetCalculator*` to use, with its arguments: the lanes for a negative / positive offset, the lane section, and the offset key (`lane_offset_pred` / `_suc` or the direct-junction dict). For the road-link variants this also depends on whether the main road is a connecting road.
  - Instead, a frozen dataclass, e.g. `ConnectionLayout(main_from_end, neighbor_from_end, junction_type, …)`, could hold this input for `_ConnectionAdjuster`, with the dir changes, sign and offset calculator derived from it, or kept as a table of 8 constants.
  - `BaseAdjusterFactory._pre_adjuster_class` / `_suc_adjuster_class` and the direct-junction choice in `_side_connections` would then return a layout instead of a class, and `cls(main, neighbor)` becomes `_ConnectionAdjuster(main, neighbor, layout)`. The `type[...]` hint item below goes away with it.
  - Several things already follow from the two `*_from_end` flags: since the dataclass refactor the contact points come from them, `dir_change` is π exactly when both ends meet head-on, and the sign rule is documented in `_OffsetCalculatorCommonJunciton`. Check whether more of the constants can be derived, or keep them explicit where deriving them hides the convention.
  - **Guard:** `tests/test_road_adjusters.py` (it checks the adjuster types, e.g. `isinstance(adjuster.predecessor_data, …)`), `test_example_geometry.py` and the byte-identical `.xodr` comparison of all examples.
- [ ] Typos:
  - `Junciton` → `Junction` and `possitive` → `positive` (17 places, including the `_OffsetCalculator*Junciton` class names);
  - the error message at `road_linkers.py:342` lists `'lane_offset_suc'` twice.
- [ ] `wrap_pi` returns [0, 2π), which the name doesn't suggest. Rename it, e.g. `wrap_2pi`.
- [ ] The type hints say `_AdjustableData` / `_ConnectionAdjuster` where the code passes the classes; they should say `type[...]`.
- [ ] The "normal road" variants of `RoadSucAsPreAdjuster` / `RoadPreAsSucAdjuster` pick `lanesection` / `offset_key` inconsistently. It's harmless, since the normal calculator returns 0, but confusing.
- [ ] Docstrings are missing on:
  - the concrete adjuster and data classes (`PrePreDirectAdjuster` …, `Adjustable*Data`);
  - `BaseAdjusterFactory` and `RoadBuilder`.
- [ ] `tests/test_road_adjusters.py:6–8`: remove the commented-out `CalcOffset*` imports.

## 5. Small bugs found in passing

- [ ] `RoadLine.adjust_remainder` / `adjust_soffset` (`lane.py:1486`, `1530`) guard with `if soffset and previous_remainder:`. When one of the values is 0, the `ToManyOptionalArguments` check is skipped. It should be `is not None` on both.

## 6. Known limitations (kept on purpose, possible features)

- **Roadmarks in loops:** a broken line can only be continued from one end of a road, so in a loop the last road can be out of step at its other end. This is warned about (in `all_possible_connections`: road 14 / road 115).
  - Possible feature: stretch the space slightly on such a road, so that both ends fit.
- **Lanes with several `RoadMark`s along s** are skipped by the roadmark adjustment (roadmark 6.4).
- **Superelevation copied from one side** stays constant, so the lane edges get a small grade kink at that joint, as with the old code.
- **Two-sided connecting roads with a lane offset:** `create_lane_links` shifts the lane ids outwards on both sides, so no placement can satisfy both directions. The right lanes are aligned (road_linkers 9).
- **Elevation in common junctions** is an approximation, because a connecting road only follows its own reference line (see the note in `Documentation.md`; solved in OpenDRIVE 1.8).

## 7. Examples

- [ ] `all_possible_connections`: the postponed item 3 of the example changes. On road 3, a lane section widening to 3 lanes per side towards 4, and a new road at "8" with uneven left and right lanes, connected fully to road 3.
- [ ] Consider calling `adjust_elevations()` / `adjust_roadmarks()` in that example, so it exercises all three domains. Today only the tests call them on it.
