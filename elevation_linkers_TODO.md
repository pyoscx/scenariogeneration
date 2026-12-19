# Elevation on the road_linkers structure – analysis and draft

Branch: `new_structure_of_nitting_roads` (on top of 5e83b55)

## Status: implemented (uncommitted)

Items 1–6 and 8 are done; 7 (`ElevationCalculator`) is still open, see decision 7.1. The class is unchanged and still exported, but `adjust_elevations` no longer uses it.

**Revised: factories without a domain.** `RoadBuilder` no longer takes a domain. `RoadBuilder.create_factories()` makes **one `BaseAdjusterFactory` per road**, with its road links and the roads reached through its junctions. The factory has no `domain` either, but one method per thing to adjust: `create_road_adjusters()` (planview; a list, since a road gets one adjuster per direct-junction neighbour), `create_superelevation_adjusters()` and `create_elevation_adjusters()`. `OpenDrive` creates the factories once (`_get_adjuster_factories`, reset by `add_road`, `add_junction` and `add_junction_creator`) and uses them for `adjust_startpoints` and `adjust_elevations`. The domain now only lives in the adjusters (`SimpleRoadAdjuster`, `ElevationRoadAdjuster`). Where the text below says `create_road_adjusters(domain)` or `BaseAdjusterFactory(…, domain=)`, read it as this.

**Superelevation height uses tan.** The height of a point t from the reference line is `elevation + t·tan(superelevation)`, as esmini computes it since 2023 (lane widths stay in the plane, the surface is projected along z). With sin, the ramps in `super_elevation_automation_example` were 3 mm off at the junction. `_Poly3Profile.eval_t_at_s` uses tan as well.

- **`road_linkers.py`:**
  - `PROFILE_DOMAINS`;
  - `_SideConnection`;
  - `_ConnectionAdjuster.lateral_offset`, `main_profile_from_neighbor` and `neighbor_profile_from_main`;
  - `RoadAdjuster._first_placed` (generic over domains);
  - `BaseAdjusterFactory` with `_side_connections` / `_junction_connection` (replacing `_junction_data`) and `create_road_adjusters` / `create_superelevation_adjusters` / `create_elevation_adjusters`;
  - `AdjustableJunctionData(connection, at_end)`;
  - `RoadBuilder.create_factories()`, one factory per road;
  - `ElevationRoadAdjuster` with `priority()`, `adjust_roads()` and `check()`;
  - `adjust_by_priority`.
- **`opendrive.py`:** `adjust_elevations` is a driver around these, and requires placed roads (`RoadsAndLanesNotAdjusted`). The unused `ElevationCalculator` import is gone; the `xodr` namespace is unchanged.
- **Tests:** `tests/test_elevation_adjusters.py`, 92 tests.
  - `all_possible_connections` is checked with every road as the seed and superelevation 0 / 0.05 (72 cases): height at both lane edges, grade at the lane edge, and superelevation, at every linked lane pair.
  - The offset taken from the geometry equals the planview offset for all 74 connections, 32 of them with an offset.
  - The example's profiles are pinned.
  - Order, warnings, seeds, E5–E7, priority and neighbour lists are covered.
  - Against the old code, 51 of the 92 fail: 40 of the 72 `all_possible_connections` cases, plus the E5/E6/E7/E10 and API tests.
- The full suite passes (1780). Planview is unchanged: the 79 AdjustablePlanview junction tests and `test_example_geometry.py` pass after the factory refactor.
- **Behaviour changes:**
  - In `super_elevation_automation_example`, only the elevation slopes of the offramps (roads 3 and 4) change. This is E10: they are offset on a road whose superelevation changes, and are now continuous at the lane edges (old: 2 grade mismatches there, new: 0).
  - Connecting roads only warn when built from one side. In `all_possible_connections` that happens 5–6 times per domain, for the connecting roads that lead from road 5 / road 9 to a dead-end road.
- **Known and kept on purpose:** a road built from one side gets a *constant* superelevation, so a changing superelevation stops at that joint. Lane edges then have a grade kink of `t·sup'` (for example 3 m × 0.0004). The old code did the same; continuing the rate would grow without bound.
- **Docs:** `docu/Documentation.md`, "Automatic creation of elevations".

---

Goal: rewrite `OpenDrive.adjust_elevations` (and the `ElevationCalculator` behind it) **on the existing `road_linkers.py` classes**, using `domain` where planview uses `"planview"`:
- the per-connection part of `ElevationCalculator` becomes methods on the 8 `_ConnectionAdjuster` classes, next to the pose methods;
- the per-road part becomes an `ElevationRoadAdjuster(RoadAdjuster)`;
- neighbour discovery comes from `RoadBuilder` and `BaseAdjusterFactory`.

Roadmarks follow the same pattern (`roadmark_linkers_TODO.md`).

---

## 1. How it works today

- **`OpenDrive.adjust_elevations`** (`opendrive.py`, ~110 lines):
  1. It creates one `ElevationCalculator` per road.
  2. It adds the neighbours on each side:
     - a road link adds that road;
     - a direct junction adds every road in `pred/succ_direct_junction`;
     - a common junction adds every connecting road that links to this road, found by scanning all roads.
  3. For `superelevation` and then `elevation`, it calls `create_profile` on every calculator, pass after pass, until a pass adjusts nothing.
  4. Only roads the user gave a profile count as seeds. If none has one, the domain is skipped, unless a lateral offset was found, in which case it adds a zero elevation to the first calculator's road.
- **`ElevationCalculator`** (`elevation.py:404`, ~540 lines):
  - `add_successor/add_predecessor` work out the neighbour's contact point.
  - `_calculate_lateral_elevation_offset` handles a direct junction with a lane offset. It computes the extra height `t·sin(superelevation)` at the offset `t`, taking `t` from the lanes of whichever road is wider.
  - `create_profile` uses the last adjusted neighbour on each side (`_set_active_roads`):
    - with an adjusted neighbour on both sides it fits a cubic, matching value and slope at both ends;
    - with one, it continues that side: a straight line for elevation, a constant for superelevation.
- It is only called by the user (`examples/xodr/super_elevation_automation_example.py`), not by `adjust_roads_and_lanes`.
- **Tests:** 16 `ElevationCalculator` unit tests in `tests/test_elevation.py`.
- **Docs:** `docu/Documentation.md:116` says the result depends on the order the roads were added, and advises setting the elevation of common junctions by hand.

**What is right:** the sign handling. Elevation slope flips sign when the driving direction flips; superelevation value flips but its slope doesn't. `pre_sign` / `suc_sign` do exactly that, and the superelevation example comes out continuous: 14 lane pairs, 0 problems.

## 2. Bugs found

Checked with scratch scripts in `/tmp/claude-1000/s/544751624711/scratchpad/`:
- `elev_check.py`: for every pair of linked lanes (road links and direct-junction lane links), it compares the height of both lane edges, the grade and the superelevation at the joint.
- `probe_apc.py`: `all_possible_connections` with elevation `5 + 0.02·s` and superelevation 0.05 rad given on one road, then `adjust_elevations()`.
- `probe_order.py`: logs which neighbour each road was built from.

Nothing in the repo was changed.

| # | Bug | Evidence |
|---|---|---|
| E1 | **Common-junction lane offsets are ignored.** A connecting road that starts at an offset from the incoming road's reference line gets that road's reference-line height. It should get the height at the offset, `t·sin(superelevation)` higher or lower. Only direct junctions are handled. | `probe_apc.py`, any seed: connecting roads 101, 102, 111 and 112 are ±0.150 m off (3 m · sin 0.05) at both ends |
| E2 | **Order dependent: a junction closes a loop.** An incoming road of a common junction takes its elevation from *one* connecting road, the last adjusted one in `_set_active_roads`. The other connecting roads may already have been fitted to the incoming road's old (missing) value from their other end. The docs warn about this. | Seeds 14, 16, 20 and 31: road 5 was built from connecting road 101, but 100 had already been built from road 6. At 100↔5: **11.8 m** height, 0.04 grade and 0.1 rad superelevation mismatch (32 problems instead of 16) |
| E3 | **Start–start direct junction with an offset has the wrong sign.** The predecessor branch for a neighbour that has main in its `pred_direct_junction` adds the offset with the wrong sign. It also passes lane section `-1` instead of `0` for the neighbour's start. | Seed 10: road 24 built from road 8 (junction 204, `add_connection(road8, road24, 2, -1)`) with offset +0.150 instead of -0.150, so it is **0.300 m** off. Seeds that reach 24 from the other side don't show it. |
| E4 | `_calculate_lateral_elevation_offset` evaluates lane widths at the road's total length instead of the s local to the lane section. This is the same bug as road_linkers item 8. It is only wrong for widening lanes in a last lane section that doesn't start at 0. | code reading (same pattern as item 8) |
| E5 | `Warning("cannot adjust ...")` builds an exception object and drops it. Nothing is reported when roads stay without a profile. | two unconnected roads: the second gets no elevation, 0 warnings |
| E6 | **Zero-elevation seed:** when only superelevations are given and any direct junction has an offset, every road gets an `elevation 0` record (36 of 36 in `all_possible_connections`). The seed is `elevation_calculators[0]`, which can be a connecting road. It is also set inside the *superelevation* pass. | probe (b) + code reading |
| E7 | A link to a road that isn't in the network raises `KeyError` (`self.roads[str(id)]`), as `RoadBuilder` did before road_linkers item 17. | probe (c): `KeyError '7'` |
| E8 | The "ambiguous results for junction roads" warning fires for **every** connecting road, even one fitted between two fixed ends, which is the unambiguous case. | 16 warnings on `all_possible_connections` |
| E9 | Inconsistent links raise `ValueError("could not figure out the contact point")`. Planview now raises `UndefinedRoadNetwork` / `MixingDrivingDirection` for the same networks (road_linkers item 15). | code reading |
| E10 | With an offset `t`, the grade at the main road's reference line also gets `t·cos(sup)·sup'` from a changing superelevation. Only the value gets the offset term. The error is small, and zero for a constant superelevation. | code reading |

Not bugs, for the record:
- Elevation works before `adjust_roads_and_lanes` for normal roads, because lengths are known. An AdjustablePlanview has no length until it is placed, so the new driver should require planview-adjusted roads, as `adjust_roadmarks` does.
- `shape` raises `NotImplementedError`. Out of scope.

## 3. Key simplification: take the offset from the placed geometry

Elevation runs after planview, so both roads are already placed. The lateral offset of the main road's reference line, seen from the neighbour, is simply

```
t = (p_main − p_neighbor) · n_neighbor          # n = left normal (−sin h, cos h) at the neighbour's contact
```

The along-road component `(p_main − p_neighbor) · d_neighbor` must be ~0; otherwise the roads don't touch, so raise or warn.

This replaces `_calculate_lateral_elevation_offset` and all four `*_direct_junction` branches, and fixes:
- **E1**, because common junctions get the offset for free;
- **E3**, because there is no sign convention to get wrong;
- **E4**, because no lane widths are involved.

It also stays right if lane-offset rules change later. Every `_ConnectionAdjuster` already knows both contact points (`main_point`, `neighbor_point`), so `t` is one base-class method (`_lateral_offset()`, section 4a). As a cross-check, `t` must equal the offset its `_OffsetCalculator*` used to place the road (one test).

## 4. Mapping onto the road_linkers classes

How `ElevationCalculator` splits up:

| today (`elevation.py` / `adjust_elevations`) | becomes (`road_linkers.py`) | as in planview |
|---|---|---|
| `add_successor` / `add_predecessor` contact-point detection; `_ElevationConnectionHelper` | the **8 `_ConnectionAdjuster` classes** (`RoadPreAsPreAdjuster` … `PreSucDirectAdjuster`). Their `main_from_end`, `neighbor_from_end`, `main_point` and `neighbor_point` say which ends meet. | same classes, same flags |
| the 4 `*_direct_junction` branches of `_calculate_lateral_offsets_based_on_superelevation`, and `_calculate_lateral_elevation_offset` | `_ConnectionAdjuster._lateral_offset()` from the placed contact points (section 3) | `_OffsetCalculator*` |
| `_get_related_data_for_single/double_connection`: s and sign at each contact | `_ConnectionAdjuster.main_profile_from_neighbor(domain)` / `neighbor_profile_from_main(domain)` | `main_pose_from_neighbor()` / `neighbor_pose_from_main()` |
| `_set_active_roads`, `_create_elevation`, `_create_super_elevation`: fit from one or both sides | **`ElevationRoadAdjuster(RoadAdjuster)`** with `domain` | `AdjustableRoadAdjuster`, which also waits for both sides |
| neighbour search in `adjust_elevations`: road links, `*_direct_junction`, scanning for connecting roads | `RoadBuilder.create_road_adjusters(domain)` → `BaseAdjusterFactory.create_road_adjuster()`, through the factory's existing per-side connection list (4c) | the AdjustablePlanview path, which already lists all neighbours per side |
| the `while` loop in `adjust_elevations` | driver with the adjusters' `priority()` (4d) | `adjust_startpoints` loop |

### 4a. `_ConnectionAdjuster`: profile methods next to the pose methods

No new subclasses are needed. The 8 classes already differ in exactly what elevation needs to know (which ends meet), and the rest is generic. So the base class gets, next to `main_pose_from_neighbor` / `neighbor_pose_from_main`:

```python
def _lateral_offset(self, of_main: bool) -> float:
    """t of one road's contact point, in the other road's lateral frame at its contact"""

def main_profile_from_neighbor(self, domain) -> tuple[float, float]:
    """(value, slope along the main road's s) at the main road's contact, from the neighbor"""

def neighbor_profile_from_main(self, domain) -> tuple[float, float]:
    """the same for the neighbor, from the main road"""
```

Both public methods use one formula. For source road `n` with contact `s_n` (0 or its length), `σ = +1` if the two roads run in the same direction (`main_from_end != neighbor_from_end`), else −1:

| domain | value at the target's contact | slope along the target's s |
|---|---|---|
| superelevation | `σ · sup_n(s_n)` | `sup_n'(s_n)` |
| elevation | `elev_n(s_n) + t · sin(sup_n(s_n))` | `σ · (elev_n'(s_n) + t · cos(sup_n(s_n)) · sup_n'(s_n))` (fixes E10) |

The two directions matter because of how the factory builds junction connections (4c): a common-junction connection is built with the connecting road as main (`RoadPreAsPreAdjuster(neighbor, main)`). The incoming road is then the *neighbour* and uses `neighbor_profile_from_main`, exactly as `AdjustableJunctionData` uses `neighbor_pose_from_main`.

**Alternative considered:** 8 parallel `Elevation*Adjuster` classes, or a `_ProfileCalculator` per connection type like `_OffsetCalculator*`. Rejected: with `t` from geometry there is no per-type elevation code left, so these would only copy the flags.

### 4b. `ElevationRoadAdjuster(RoadAdjuster)`

```python
class ElevationRoadAdjuster(RoadAdjuster):
    def __init__(self, domain, main_road,
                 predecessor_connections: list[_SideConnection],
                 successor_connections: list[_SideConnection]): ...
    def priority(self) -> Optional[int]: ...   # 4d, None = can't or needn't adjust now
    def adjust_roads(self) -> int: ...          # 0 or 1, only ever the main road
    def check(self) -> list[str]: ...           # mismatches with other adjusted neighbours
```

- `domain` is `"superelevation"` or `"elevation"`. `Road.is_adjusted(domain)` already supports both.
- `adjust_roads`: per side, take the first connection whose other road is adjusted. `AdjustableRoadAdjuster._first_placed` does the same; move it to `RoadAdjuster`. Then:
  - with both sides, fit a cubic (the 4×4 solve of `_get_related_data_for_double_connection`);
  - with one side, a line for elevation and a constant for superelevation, as today.
- It only **pulls** into its own road, unlike `SimpleRoadAdjuster`, which also pushes to its neighbours. Pushing would make the order unpredictable again (E2).
- **Why not `SimpleRoadAdjuster("elevation", …)`:**
  - it takes one road per side, but elevation needs every road through a junction;
  - it uses one neighbour at a time, so it can't fit both ends;
  - it pushes.

### 4c. Factory and builder: one per-side connection list for planview and elevation

`_adjustable_candidates` / `_junction_data` already enumerate every neighbour on one side, as a `_ConnectionAdjuster` plus a flag for which road is main, and with the item 15 checks. Split them into a domain-free part and the AdjustablePlanview wrapping:

```python
@dataclass
class _SideConnection:
    adjuster: _ConnectionAdjuster     # e.g. SucPreDirectAdjuster(road, neighbor) or RoadPreAsSucAdjuster(connecting, road)
    road_is_main: bool                # which side of the adjuster this road is
    neighbor: Road
    def neighbor_adjusted(self, domain) -> bool
    def profile_for_road(self, domain) -> tuple[float, float]   # dispatches to main_/neighbor_profile_from_*
    def pose_for_road(self) -> tuple[float, float, float]       # what AdjustableJunctionData._setup does today

BaseAdjusterFactory._side_connections(at_end) -> list[_SideConnection]
```

- **AdjustablePlanview:** `_adjustable_candidates` = `_side_connections` + its own checks: a link is required, lanes are needed through junctions, and road links use `Adjustable*Data` because they take the lanes. `AdjustableJunctionData` wraps a `_SideConnection` instead of `(adjuster, adjustable_is_main)`. Behaviour is unchanged; the 79 `TestAdjustablePlanviewJunction` tests guard it.
- **Elevation:** `create_road_adjuster()` with an elevation `domain` returns `ElevationRoadAdjuster(domain, main, self._side_connections(False), self._side_connections(True))`. A side without a link is just an empty list.
- **`RoadBuilder.create_road_adjusters(domain="planview")`:** for planview, nothing changes. For other domains, every road gets one factory with `pre/suc_junction_neighbors` (today only AdjustablePlanview roads get them, through `_junction_neighbors`), and there are no extra direct-junction factories. Missing roads are already skipped (item 17, fixes E7). The link checks of item 15 apply (fixes E9).
- `BaseAdjusterFactory` stores `domain`. Today `"planview"` is hard-coded in `_create_for_connecting_road` and `create_road_adjuster`.

### 4d. Order: `priority()` and the driver

Each `ElevationRoadAdjuster.priority()` returns:

| priority | road | why |
|---|---|---|
| 1 | normal road with adjusted neighbours on **both** sides | closes a chain or loop with a fit |
| 2 | normal road with an adjusted neighbour on one side | extends from a road or a direct junction |
| 3 | connecting road with both sides adjusted | junction interior fitted between fixed incoming roads |
| 4 | connecting road with one side | only to cross a junction to unreached incoming roads; warn here (replaces E8) |

`None` means the road is already adjusted or has no adjusted neighbour.

The driver adjusts **one road at a time**: the lowest priority, ties broken by insertion order. Then it asks again, because one adjustment can raise others to priority 1. When nothing qualifies, the seed rule applies (4e). If there is no seed either, it stops and **warns** with the road ids (E5).

Why this fixes E2: a road built from one side never has an adjusted neighbour on its other side, because it would have been priority 1 or 3 instead. So mismatches can only appear where a side has **several** adjusted neighbours: an over-constrained direct junction, or two connecting roads reaching the same incoming road. After each adjustment, `check()` compares against every adjusted neighbour and warns with the size of the mismatch.

`priority()` is a new optional method on `RoadAdjuster`. Planview keeps its pass loop and doesn't implement it. Roadmarks implement it with their own table, because they can't fit both ends (`roadmark_linkers_TODO.md` section 3).

### 4e. Seed rules and driver

- Roads with a user profile are seeds; their profiles are never touched.
- If no road in a component has an elevation but some road has a superelevation, add a zero elevation to that component's first *normal* road (fixes E6). Do this only in the elevation pass, and only if some `t ≠ 0` connection exists there, to keep today's behaviour in that case.
- Otherwise leave the domain empty, as today.

```python
def adjust_elevations(self):
    check every road is planview-adjusted (RoadsAndLanesNotAdjusted)
    for domain in ("superelevation", "elevation"):   # superelevation first: elevation needs it for t·sin(sup)
        adjusters = [f.create_road_adjuster()
                     for f in _RoadBuilder(self.roads).create_road_adjusters(domain)]
        while (best := min(by priority(), then order)) is not None:
            best.adjust_roads(); warn for best.check()
            (seed rule when nothing qualifies, then warn and stop)
```

## 5. What stays in `elevation.py`

- `ElevationProfile`, `LateralProfile` and `_Poly3Profile` are unchanged. The new code only uses their `eval_*` methods.
- `ElevationCalculator` and `_ElevationConnectionHelper`: see decision 7.1.

## 6. Work items

1. **Factory refactor (planview behaviour unchanged):**
   - `_SideConnection` and `BaseAdjusterFactory._side_connections(at_end)`, split out of `_adjustable_candidates` / `_junction_data`;
   - `AdjustableJunctionData` takes a `_SideConnection`;
   - move `_first_placed` to `RoadAdjuster`;
   - store `domain` on the factory instead of the hard-coded `"planview"`.
   - **Guard:** the full suite and `test_example_geometry.py` must stay green.
2. **`RoadBuilder.create_road_adjusters(domain)`:** for non-planview domains, one factory per road with junction neighbours. Test every end pair for road links, both directions of direct junctions and common junctions (seen from the incoming road and from the connecting road), with the `TestConnectionSanityCheck` networks.
3. **`_ConnectionAdjuster._lateral_offset`** and `main/neighbor_profile_from_*` (formulas in 4a).
   - Test that `t` equals the planview offset for every connection in `all_possible_connections`.
   - Per class, test value and slope for both domains in both directions, with rotated roads.
4. **`ElevationRoadAdjuster`** with `priority()`, `adjust_roads()` and `check()`. Port the 16 `test_elevation.py` cases that exercise the fit (single side, both sides, each contact point) to it.
5. **Driver:** new `OpenDrive.adjust_elevations` with the seed rules and the warning when stuck. Delete the old body.
6. **Tests:**
   - Move `elev_check.py` (lane-edge height, grade and superelevation at every lane pair) into the test suite.
   - Run it on `all_possible_connections` with **every road as the seed** and superelevation 0 and 0.05: 72 cases, today 0 of 36 seeds are clean with superelevation.
   - Ordering cases:
     - a chain fixed at both ends;
     - a ring;
     - a junction reached only through a connecting road;
     - two components.
   - Keep the superelevation example's profiles unchanged by adding its coefficients to a regression file like `tests/data/xodr_example_geometry.json`.
   - Cover the E5, E6 and E7 regressions.
7. **`ElevationCalculator`:** public (`xodr.ElevationCalculator`, 16 unit tests). Decide (see 7.1).
8. Update `docu/Documentation.md:116–121`: the order-dependence note goes away, and the junction note changes to "connecting roads are fitted between their incoming roads".

## 7. Open decisions

1. **`ElevationCalculator`:** keep it as a public, standalone helper (unchanged, no longer used by `adjust_elevations`), turn it into a thin wrapper over `ElevationRoadAdjuster`, or deprecate it? Recommendation: deprecate. Keep it working for one release, and port the 16 tests (item 4).
2. **Behaviour change in the output:** the new priorities change which side a one-sided road copies from. Networks that were already continuous keep their continuity, but individual coefficients may differ. That's acceptable for an automatic feature, but needs a changelog note.
3. **Junction interiors:** fit connecting roads between their incoming roads (proposed), or leave common-junction connecting roads to the user as the docs advise (skip priority 3 and 4, warn)? Recommendation: fit them. The priorities in 4d make this unambiguous.
4. Should `adjust_roads_and_lanes` call `adjust_elevations` when any road has an elevation or superelevation? Today it's opt-in. Recommendation: keep opt-in.
5. **Naming:** `_ConnectionAdjuster` now serves more than planview. Keep the name, or rename it to `_Connection` during the cleanup (road_linkers item 21)? Recommendation: keep it until the domains are in, then rename once.

## Suggested order

1. Item 1 (factory refactor), checked by the existing suite before anything new is added. Roadmarks need the same refactor.
2. Items 2–3, then 4 with the ported unit tests.
3. Item 5 (driver), then the checker on `all_possible_connections` (item 6).
4. Decide on `ElevationCalculator` (7.1) and update the docs (item 8).
