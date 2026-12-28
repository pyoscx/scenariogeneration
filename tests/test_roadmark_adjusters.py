"""
scenariogeneration
https://github.com/pyoscx/scenariogeneration

This Source Code Form is subject to the terms of the Mozilla Public
License, v. 2.0. If a copy of the MPL was not distributed with this
file, You can obtain one at https://mozilla.org/MPL/2.0/.

Copyright (c) 2022 The scenariogeneration Authors.

Tests for OpenDrive.adjust_roadmarks and the RoadmarkRoadAdjuster in
road_linkers.

The main check, _phase_problems, is written independently of the
implementation: it finds every pair of broken lines that lie on the same
lane boundary at a joint (between lane sections, along road links and
through junctions), at the same toffset and with the same length and space,
and checks that their gaps add up to one space there.
"""

import importlib.util
import sys
import warnings
from pathlib import Path

import numpy as np
import pytest

import scenariogeneration.xodr as xodr
from scenariogeneration.xodr.exceptions import RoadsAndLanesNotAdjusted
from scenariogeneration.xodr.road_linkers import RoadmarkRoadAdjuster

EXAMPLES = Path(__file__).parent.parent / "examples" / "xodr"
BROKEN = (
    xodr.RoadMarkType.broken,
    xodr.RoadMarkType.broken_broken,
    xodr.RoadMarkType.solid_broken,
    xodr.RoadMarkType.broken_solid,
)


# ---------------------------------------------------------------- helpers
def _load_example(name):
    spec = importlib.util.spec_from_file_location(
        name, EXAMPLES / f"{name}.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module.Scenario().road()


def _lane_offset(road, s):
    offsets = [o for o in road.lanes.laneoffsets if o.s <= s + 1e-9]
    if not offsets:
        return 0.0
    o = offsets[-1]
    ds = s - o.s
    return o.a + o.b * ds + o.c * ds**2 + o.d * ds**3


def _boundaries(road, index, s):
    """(lane, t of the boundary its roadmark is on) in a lane section"""
    lanesection = road.lanes.lanesections[index]
    center = _lane_offset(road, s)
    result = [(lanesection.centerlane, center)]
    for lanes, sign in (
        (lanesection.leftlanes, 1),
        (lanesection.rightlanes, -1),
    ):
        t = center
        for lane in sorted(lanes, key=lambda lane: abs(lane.lane_id)):
            t += sign * lane.get_width(s - lanesection.s)
            result.append((lane, t))
    return result


def _end_boundaries(road, at_end):
    if at_end:
        s = road.planview.get_total_length()
        x, y, h = road.planview.get_end_point()
    else:
        s = 0.0
        x, y, h = road.planview.get_start_point()
    index = len(road.lanes.lanesections) - 1 if at_end else 0
    return [
        (lane, np.array([x - t * np.sin(h), y + t * np.cos(h)]))
        for lane, t in _boundaries(road, index, s)
    ]


def _lines(lane):
    if len(lane.roadmark) != 1 or lane.roadmark[0].marking_type not in BROKEN:
        return []
    return [
        line
        for line in lane.roadmark[0]._line
        if line.length > 0 and line.space > 0
    ]


def _same(a, b):
    return abs(a.length - b.length) < 1e-9 and abs(a.space - b.space) < 1e-9


def _shift(line, value, other_value):
    period = line.length + line.space
    difference = (value + other_value - line.space) % period
    return min(difference, period - difference)


def _joints(odr):
    """(road a, a at end, road b, b at end) for every joint between roads"""
    roads = odr.roads
    found = {}

    def add(a, a_end, b, b_end):
        key = tuple(sorted([(str(a.id), a_end), (str(b.id), b_end)]))
        found[key] = (a, a_end, b, b_end)

    for road in roads.values():
        for link, at_end in (
            (road.predecessor, False),
            (road.successor, True),
        ):
            if link and link.element_type == xodr.ElementType.road:
                add(
                    road,
                    at_end,
                    roads[str(link.element_id)],
                    link.contact_point == xodr.ContactPoint.end,
                )
    for junction in odr.junctions:
        for connection in junction.connections:
            a = roads[str(connection.incoming_road)]
            b = roads[str(connection.connecting_road)]
            a_end = bool(
                a.successor
                and a.successor.element_type == xodr.ElementType.junction
                and str(a.successor.element_id) == str(junction.id)
            )
            if b.road_type != -1:
                b_end = connection.contact_point == xodr.ContactPoint.end
            else:
                b_end = bool(
                    b.successor
                    and b.successor.element_type == xodr.ElementType.junction
                    and str(b.successor.element_id) == str(junction.id)
                )
            add(a, a_end, b, b_end)
    return list(found.values())


def _phase_problems(odr, tolerance=1e-6):
    """(problems, number of line pairs checked); a problem is
    (road ids, shift in m)"""
    problems = []
    pairs = 0
    for road in odr.roads.values():
        lanesections = road.lanes.lanesections
        for k in range(1, len(lanesections)):
            s = lanesections[k].s
            before = _boundaries(road, k - 1, s)
            for lane, t in _boundaries(road, k, s):
                for other_lane, other_t in before:
                    if abs(other_t - t) > 1e-3:
                        continue
                    for line in _lines(lane):
                        for other in _lines(other_lane):
                            if abs(
                                line.toffset - other.toffset
                            ) > 1e-3 or not _same(line, other):
                                continue
                            pairs += 1
                            shift = _shift(
                                line, line.soffset, other._remainder
                            )
                            if shift > tolerance:
                                problems.append(((road.id, road.id), shift))
    for a, a_end, b, b_end in _joints(odr):
        flipped = a_end == b_end
        for lane_a, point_a in _end_boundaries(a, a_end):
            for lane_b, point_b in _end_boundaries(b, b_end):
                if np.linalg.norm(point_a - point_b) > 1e-3:
                    continue
                for x in _lines(lane_a):
                    for y in _lines(lane_b):
                        toffset = -y.toffset if flipped else y.toffset
                        if abs(toffset - x.toffset) > 1e-3 or not _same(x, y):
                            continue
                        pairs += 1
                        shift = _shift(
                            x,
                            x._remainder if a_end else x.soffset,
                            y._remainder if b_end else y.soffset,
                        )
                        if shift > tolerance:
                            problems.append(((a.id, b.id), shift))
    return problems, pairs


def _adjust_roadmarks(odr):
    """adjust_roadmarks, returning the roadmark warnings"""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        odr.adjust_roadmarks()
    return [str(w.message) for w in caught if "roadmarks" in str(w.message)]


def _broken(length, space, toffset=0):
    roadmark = xodr.RoadMark(xodr.RoadMarkType.broken, 0.2)
    roadmark.add_specific_road_line(
        xodr.RoadLine(0.15, length, space, toffset, 0)
    )
    return roadmark


def _road(road_id, geometry, left=(3, 9), right=(2, 4)):
    """A road with 2 lanes per side, broken_broken center line, every other
    lane with a broken line of the given (length, space)"""
    road = xodr.create_road(
        geometry,
        road_id,
        left_lanes=2,
        right_lanes=2,
        center_road_mark=xodr.std_roadmark_broken_broken(),
    )
    for lanesection in road.lanes.lanesections:
        for lane in lanesection.leftlanes:
            lane.roadmark = [_broken(*left)]
        for lane in lanesection.rightlanes:
            lane.roadmark = [_broken(*right)]
    return road


# ------------------------------------------------------------- examples
@pytest.mark.parametrize(
    "example, min_pairs",
    [
        ("road_with_lane_adjustment", 90),
        ("super_elevation_automation_example", 6),
        ("road_with_speed_signs", 0),
        ("common_junction_creator", 4),
        ("direct_junction_creator", 2),
        ("full_junction", 0),
        ("highway_bridge_example", 4),
        ("highway_example", 14),
        ("highway_example_with_merge_and_split", 26),
        ("highway_exit_with_lane_types", 7),
        ("junction_with_signals", 0),
        ("road_link_unequal_number_of_lanes", 3),
        ("road_merge", 2),
        ("road_merge_w_lane_merge", 1),
        ("road_split_w_lane_split", 1),
        ("road_with_custom_roadmarkers", 2),
    ],
)
def test_examples_continue(example, min_pairs):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        odr = _load_example(example)
    problems, pairs = _phase_problems(odr)
    assert problems == []
    assert pairs >= min_pairs
    assert all(road.is_adjusted("roadmarks") for road in odr.roads.values())


@pytest.mark.parametrize(
    "example, min_pairs",
    [
        ("all_possible_connections", 40),
        ("adjustable_planview", 16),
        ("full_junction_with_LaneDef", 10),
    ],
)
def test_examples_with_loops(example, min_pairs):
    # the examples call adjust_roadmarks themselves
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        odr = _load_example(example)
    messages = [
        str(w.message) for w in caught if "roadmarks" in str(w.message)
    ]
    problems, pairs = _phase_problems(odr)
    assert problems
    assert pairs >= min_pairs
    assert all(road.is_adjusted("roadmarks") for road in odr.roads.values())
    # the network has loops: every mismatch is warned about
    for (a, b), _ in problems:
        assert any(
            f"road {a} " in message or f"road {b} " in message
            for message in messages
        )
    assert len(messages) <= len(problems)


# ------------------------------------------------------- contact points
@pytest.mark.parametrize(
    "first_end, second_end",
    [(True, False), (False, True), (False, False), (True, True)],
)
def test_contact_points(first_end, second_end):
    """Asymmetric patterns (left and right differ) over all four ways two
    roads can meet; at start-start and end-end the second road is flipped,
    so its sides swap patterns"""
    first = _road(1, xodr.Line(20))
    flipped = first_end == second_end
    second = (
        _road(2, xodr.Line(17), left=(2, 4), right=(3, 9))
        if flipped
        else _road(2, xodr.Line(17))
    )
    contact_1 = xodr.ContactPoint.end if first_end else xodr.ContactPoint.start
    contact_2 = (
        xodr.ContactPoint.end if second_end else xodr.ContactPoint.start
    )
    (first.add_successor if first_end else first.add_predecessor)(
        xodr.ElementType.road, 2, contact_2
    )
    (second.add_successor if second_end else second.add_predecessor)(
        xodr.ElementType.road, 1, contact_1
    )
    odr = xodr.OpenDrive("pair")
    odr.add_road(first)
    odr.add_road(second)
    odr.adjust_roads_and_lanes()
    assert _adjust_roadmarks(odr) == []
    problems, pairs = _phase_problems(odr)
    assert problems == []
    # 2 center lines, 2 boundaries on each side
    assert pairs == 6
    # the second road was adjusted from the joint, not from its start
    if not second_end:
        assert second.lanes.lanesections[0].leftlanes[0].roadmark[0]._line[
            0
        ].soffset != pytest.approx(0)


# ----------------------------------------------------------------- loops
def _ring(circumference):
    radius = circumference / (2 * np.pi)
    first = _road(1, xodr.Arc(1 / radius, angle=np.pi))
    second = _road(2, xodr.Arc(1 / radius, angle=np.pi))
    first.add_successor(xodr.ElementType.road, 2, xodr.ContactPoint.start)
    second.add_predecessor(xodr.ElementType.road, 1, xodr.ContactPoint.end)
    second.add_successor(xodr.ElementType.road, 1, xodr.ContactPoint.start)
    first.add_predecessor(xodr.ElementType.road, 2, xodr.ContactPoint.end)
    odr = xodr.OpenDrive("ring")
    odr.add_road(first)
    odr.add_road(second)
    odr.adjust_roads_and_lanes()
    return odr


def test_loop_that_cannot_be_synced_warns():
    odr = _ring(100)
    messages = _adjust_roadmarks(odr)
    problems, _ = _phase_problems(odr)
    assert problems
    assert len(messages) == 1
    assert "loop" in messages[0]
    assert "road 2" in messages[0] and "road 1" in messages[0]


def test_loop_that_fits_does_not_warn():
    # 3 + 9, 2 + 4 and 3 + 3 all divide 96
    odr = _ring(96)
    assert _adjust_roadmarks(odr) == []
    problems, pairs = _phase_problems(odr)
    assert problems == []
    assert pairs == 12


# ------------------------------------------------------------ edge cases
def test_unconnected_roads_are_each_started():
    odr = xodr.OpenDrive("separate")
    for road_id, length, y in ((1, 20, 0), (2, 30, 50)):
        road = _road(road_id, xodr.Line(length))
        road.planview.set_start_point(0, y, 0)
        odr.add_road(road)
    odr.adjust_roads_and_lanes()
    assert _adjust_roadmarks(odr) == []
    for road in odr.roads.values():
        assert road.is_adjusted("roadmarks")
        line = road.lanes.lanesections[0].leftlanes[0].roadmark[0]._line[0]
        assert line.soffset == pytest.approx(0)


def test_solid_line_of_solid_broken_is_left_alone():
    first = _road(1, xodr.Line(20))
    second = _road(2, xodr.Line(17))
    for road in (first, second):
        road.lanes.lanesections[0].centerlane.roadmark = [
            xodr.std_roadmark_solid_broken()
        ]
    first.add_successor(xodr.ElementType.road, 2, xodr.ContactPoint.start)
    second.add_predecessor(xodr.ElementType.road, 1, xodr.ContactPoint.end)
    odr = xodr.OpenDrive("solid_broken")
    odr.add_road(first)
    odr.add_road(second)
    odr.adjust_roads_and_lanes()
    solid_before = [
        (line.soffset, line.length)
        for line in second.lanes.lanesections[0].centerlane.roadmark[0]._line
        if not (line.length > 0 and line.space > 0)
    ]
    assert _adjust_roadmarks(odr) == []
    problems, pairs = _phase_problems(odr)
    assert problems == []
    assert pairs == 5
    solid_after = [
        (line.soffset, line.length)
        for line in second.lanes.lanesections[0].centerlane.roadmark[0]._line
        if not (line.length > 0 and line.space > 0)
    ]
    assert solid_after == solid_before


def test_lane_without_roadmark():
    first = _road(1, xodr.Line(20))
    second = _road(2, xodr.Line(17))
    second.lanes.lanesections[0].leftlanes[0].roadmark = []
    first.add_successor(xodr.ElementType.road, 2, xodr.ContactPoint.start)
    second.add_predecessor(xodr.ElementType.road, 1, xodr.ContactPoint.end)
    odr = xodr.OpenDrive("no_roadmark")
    odr.add_road(first)
    odr.add_road(second)
    odr.adjust_roads_and_lanes()
    assert _adjust_roadmarks(odr) == []
    problems, pairs = _phase_problems(odr)
    assert problems == []
    assert pairs == 5


def test_requires_adjusted_planview():
    odr = xodr.OpenDrive("not_adjusted")
    odr.add_road(_road(1, xodr.Line(20)))
    with pytest.raises(RoadsAndLanesNotAdjusted):
        odr.adjust_roadmarks()


def test_is_adjusted_roadmarks():
    road = _road(1, xodr.Line(20))
    assert not road.is_adjusted("roadmarks")
    RoadmarkRoadAdjuster.adjust_lanes(road.lanes, 20)
    assert road.is_adjusted("roadmarks")
