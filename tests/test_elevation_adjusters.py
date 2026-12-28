"""
scenariogeneration
https://github.com/pyoscx/scenariogeneration

This Source Code Form is subject to the terms of the Mozilla Public
License, v. 2.0. If a copy of the MPL was not distributed with this
file, You can obtain one at https://mozilla.org/MPL/2.0/.

Copyright (c) 2022 The scenariogeneration Authors.

Tests for OpenDrive.adjust_elevations and the ElevationRoadAdjuster in
road_linkers.

The main check, _profile_problems, looks at every pair of linked lanes (road
links and direct junction lane links) and compares, at the joint:

- the height of both lane edges (elevation + t * tan(superelevation));
- the grade at the inner lane edge, along the driving direction;
- the superelevation, seen in the driving direction.
"""

import importlib.util
import sys
import warnings
from pathlib import Path

import numpy as np
import pytest

import scenariogeneration.xodr as xodr
from scenariogeneration.xodr.exceptions import RoadsAndLanesNotAdjusted
from scenariogeneration.xodr.road_linkers import (
    ElevationRoadAdjuster,
    RoadBuilder,
)

EXAMPLES = Path(__file__).parent.parent / "examples" / "xodr"


# ---------------------------------------------------------------- helpers
def _load_example(name):
    spec = importlib.util.spec_from_file_location(
        name, EXAMPLES / f"{name}.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module.Scenario().road()


def _edge(road, lane_id, at_end, outer):
    """(s, t) of the inner or outer edge of a lane at one end of a road"""
    lanesection = road.lanes.lanesections[-1 if at_end else 0]
    s_local = road.planview.get_total_length() - lanesection.s if at_end else 0
    lanes = sorted(
        lanesection.leftlanes if lane_id > 0 else lanesection.rightlanes,
        key=lambda lane: abs(lane.lane_id),
    )
    t = sum(
        lane.get_width(s_local)
        for lane in lanes[: abs(lane_id) - (0 if outer else 1)]
    )
    s = road.planview.get_total_length() if at_end else 0.0
    return s, (t if lane_id > 0 else -t)


def _superelevation(road, s):
    lateral = road.lateralprofile
    if not lateral.superelevations:
        return 0.0, 0.0
    return (
        lateral.eval_superelevation_at_s(s),
        lateral.eval_superelevation_derivative_at_s(s),
    )


def _height(road, s, t):
    elevation = (
        road.elevationprofile.eval_at_s(s)
        if road.elevationprofile.elevations
        else 0.0
    )
    return elevation + t * np.tan(_superelevation(road, s)[0])


def _grade(road, s, t, at_end):
    """slope at (s, t), along the direction away from the joint"""
    slope = (
        road.elevationprofile.eval_derivative_at_s(s)
        if road.elevationprofile.elevations
        else 0.0
    )
    sup, dsup = _superelevation(road, s)
    slope += t * dsup / np.cos(sup) ** 2
    return -slope if at_end else slope


def _roll(road, s, at_end):
    """superelevation looking away from the joint"""
    sup = _superelevation(road, s)[0]
    return -sup if at_end else sup


def _ends_in_junction(road, junction_id):
    link = road.successor
    return bool(
        link
        and link.element_type == xodr.ElementType.junction
        and link.element_id == junction_id
    )


def _lane_pairs(odr):
    pairs = []
    for road in odr.roads.values():
        for link, at_end in (
            (road.predecessor, False),
            (road.successor, True),
        ):
            if (
                link is None
                or link.element_type != xodr.ElementType.road
                or str(link.element_id) not in odr.roads
            ):
                continue
            neighbor = odr.roads[str(link.element_id)]
            neighbor_end = link.contact_point == xodr.ContactPoint.end
            lanesection = road.lanes.lanesections[-1 if at_end else 0]
            for lane in lanesection.leftlanes + lanesection.rightlanes:
                for lane_link in lane.links.links:
                    if lane_link.link_type == (
                        "successor" if at_end else "predecessor"
                    ):
                        pairs.append(
                            (
                                road,
                                lane.lane_id,
                                at_end,
                                neighbor,
                                int(lane_link.element_id),
                                neighbor_end,
                            )
                        )
    for junction in odr.junctions:
        if junction.junction_type != xodr.JunctionType.direct:
            continue
        for connection in junction.connections:
            a = odr.roads[str(connection.incoming_road)]
            b = odr.roads[str(connection.connecting_road)]
            for lane_a, lane_b in connection.links:
                pairs.append(
                    (
                        a,
                        lane_a,
                        _ends_in_junction(a, junction.id),
                        b,
                        lane_b,
                        _ends_in_junction(b, junction.id),
                    )
                )
    return pairs


def _profile_problems(odr, tolerance=1e-6):
    problems = []
    seen = set()
    for a, lane_a, end_a, b, lane_b, end_b in _lane_pairs(odr):
        key = tuple(sorted([(a.id, lane_a, end_a), (b.id, lane_b, end_b)]))
        if key in seen:
            continue
        seen.add(key)
        name = f"road {a.id} lane {lane_a} / road {b.id} lane {lane_b}"
        for outer in (False, True):
            s_a, t_a = _edge(a, lane_a, end_a, outer)
            s_b, t_b = _edge(b, lane_b, end_b, outer)
            difference = _height(a, s_a, t_a) - _height(b, s_b, t_b)
            if abs(difference) > tolerance:
                problems.append(f"{name}: height differs by {difference:.4f}")
        s_a, t_a = _edge(a, lane_a, end_a, False)
        s_b, t_b = _edge(b, lane_b, end_b, False)
        difference = _grade(a, s_a, t_a, end_a) + _grade(b, s_b, t_b, end_b)
        if abs(difference) > tolerance:
            problems.append(f"{name}: grade differs by {difference:.5f}")
        difference = _roll(a, s_a, end_a) + _roll(b, s_b, end_b)
        if abs(difference) > tolerance:
            problems.append(
                f"{name}: superelevation differs by {difference:.5f}"
            )
    return problems


def _straight_chain(n, length=100):
    """n straight roads 0 -> 1 -> ... -> n-1, end to start, placed"""
    roads = [
        xodr.create_road(xodr.Line(length), i, left_lanes=1, right_lanes=1)
        for i in range(n)
    ]
    for first, second in zip(roads, roads[1:]):
        first.add_successor(
            xodr.ElementType.road, second.id, xodr.ContactPoint.start
        )
        second.add_predecessor(
            xodr.ElementType.road, first.id, xodr.ContactPoint.end
        )
    odr = xodr.OpenDrive("chain")
    for road in roads:
        odr.add_road(road)
    odr.adjust_roads_and_lanes()
    return odr, roads


# ------------------------------------------- all_possible_connections
APC_ROADS = [
    "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "13", "14", "15",
    "16", "17", "18", "19", "20", "21", "22", "23", "24", "25", "26", "27",
    "30", "31", "100", "101", "102", "103", "104", "105", "110", "111", "112",
    "113", "114", "115",
]  # fmt: skip


def test_apc_road_list_is_complete():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        odr = _load_example("all_possible_connections")
    assert sorted(odr.roads) == sorted(APC_ROADS)


@pytest.mark.parametrize("superelevation", [0.0, 0.05])
@pytest.mark.parametrize("seed", APC_ROADS)
def test_all_possible_connections(seed, superelevation):
    """every connection type, with lane offsets in common and direct
    junctions, seeded from every road in turn"""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        odr = _load_example("all_possible_connections")
        odr.roads[seed].add_elevation(0, 5, 0.02, 0, 0)
        odr.roads[seed].add_superelevation(0, superelevation, 0, 0, 0)
        odr.adjust_elevations()
    assert all(r.is_adjusted("elevation") for r in odr.roads.values())
    assert all(r.is_adjusted("superelevation") for r in odr.roads.values())
    assert _profile_problems(odr) == []


def test_lateral_offset_matches_planview_offset():
    """the offset taken from the placed geometry is the offset the planview
    used to place the roads"""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        odr = _load_example("all_possible_connections")
    offsets = []
    for factory in RoadBuilder(odr.roads).create_factories():
        (adjuster,) = factory.create_elevation_adjusters()
        for connection in (
            adjuster.predecessor_connections + adjuster.successor_connections
        ):
            planview_offset = (
                connection.connection._offset_calc.calc_lane_offset_for_neighbor()
            )
            assert abs(connection.lateral_offset()) == pytest.approx(
                abs(planview_offset), abs=1e-6
            )
            offsets.append(planview_offset)
    assert len(offsets) == 90
    assert sum(o != 0 for o in offsets) == 32


# ------------------------------------------------------- the example
EXAMPLE_PROFILES = {
    "0": {"elevation": [[0, 0.01, 0, 0]], "superelevation": [[0, 0, 0, 0]]},
    "1": {
        "elevation": [[0.5, 0.01, 0.011, -0.000148]],
        "superelevation": [[0.0, 0.0, -0.00016, 2.4e-06]],
    },
    "2": {"elevation": [[10, 0, 0, 0]], "superelevation": [[0, 0.002, 0, 0]]},
    "3": {
        "elevation": [
            [10.60200803, -0.01212080456, -0.002637577457, 3.67838067e-05]
        ],
        "superelevation": [[-0.1, 0.002, 4e-05, -8e-07]],
    },
    "4": {
        "elevation": [
            [9.397991967, 0.01212080456, -0.004562422543, 5.92161933e-05]
        ],
        "superelevation": [[-0.1, 0.002, 4e-05, -8e-07]],
    },
    "5": {"elevation": [[8, 0, 0, 0]], "superelevation": [[0, 0, 0, 0]]},
    "6": {"elevation": [[6, 0, 0, 0]], "superelevation": [[0, 0, 0, 0]]},
}


def test_superelevation_example():
    """The example's profiles; roads 3 and 4 (the offramps, laterally offset
    on a road with a changing superelevation) differ from the old
    ElevationCalculator: their slope is continuous at the lane edges, and
    their height uses t*tan(superelevation), as esmini does."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        odr = _load_example("super_elevation_automation_example")
    assert [str(w.message) for w in caught] == []
    assert _profile_problems(odr) == []
    for road_id, profiles in EXAMPLE_PROFILES.items():
        road = odr.roads[road_id]
        actual = {
            "elevation": [
                [e.a, e.b, e.c, e.d] for e in road.elevationprofile.elevations
            ],
            "superelevation": [
                [e.a, e.b, e.c, e.d]
                for e in road.lateralprofile.superelevations
            ],
        }
        for domain in profiles:
            np.testing.assert_allclose(
                actual[domain],
                profiles[domain],
                atol=1e-8,
                err_msg=f"{domain} of road {road_id}",
            )


# ----------------------------------------------------- small networks
def test_one_side_continues_the_neighbor():
    odr, (a, b) = _straight_chain(2)
    a.add_elevation(0, 2, 0.05, 0, 0)
    a.add_superelevation(0, 0.03, 0, 0, 0)
    odr.adjust_elevations()
    assert b.elevationprofile.elevations[0].a == pytest.approx(7)
    assert b.elevationprofile.elevations[0].b == pytest.approx(0.05)
    assert b.lateralprofile.superelevations[0].a == pytest.approx(0.03)
    assert _profile_problems(odr) == []


def test_one_side_continues_backwards():
    """the neighbor after the road is adjusted: the road is a line ending at
    the neighbor's start"""
    odr, (a, b) = _straight_chain(2)
    b.add_elevation(0, 2, 0.05, 0, 0)
    odr.adjust_elevations()
    assert a.elevationprofile.elevations[0].a == pytest.approx(-3)
    assert a.elevationprofile.elevations[0].b == pytest.approx(0.05)
    assert _profile_problems(odr) == []


@pytest.mark.parametrize("fixed_order", ["first_and_last", "last_and_first"])
def test_chain_fixed_at_both_ends(fixed_order):
    """roads between two fixed roads: one is made from one side, the next
    one is fitted between both, so every joint matches whatever the order"""
    odr, roads = _straight_chain(4)
    first, last = (roads[0], roads[-1])
    if fixed_order == "last_and_first":
        odr.roads = {k: odr.roads[k] for k in reversed(list(odr.roads))}
    first.add_elevation(0, 0, 0.01, 0, 0)
    last.add_elevation(0, 10, -0.02, 0, 0)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        odr.adjust_elevations()
    assert [str(w.message) for w in caught] == []
    assert _profile_problems(odr) == []
    # exactly one of the middle roads is a cubic fit
    cubics = [
        r.id
        for r in roads[1:-1]
        if abs(r.elevationprofile.elevations[0].d) > 1e-12
    ]
    assert len(cubics) == 1


def test_road_opposite_direction():
    """end to end: the slope changes sign, the superelevation too"""
    a = xodr.create_road(xodr.Line(100), 1, left_lanes=1, right_lanes=1)
    b = xodr.create_road(xodr.Line(50), 2, left_lanes=1, right_lanes=1)
    a.add_successor(xodr.ElementType.road, 2, xodr.ContactPoint.end)
    b.add_successor(xodr.ElementType.road, 1, xodr.ContactPoint.end)
    odr = xodr.OpenDrive("opposite")
    odr.add_road(a)
    odr.add_road(b)
    odr.adjust_roads_and_lanes()
    a.add_elevation(0, 1, 0.02, 0, 0)
    a.add_superelevation(0, 0.04, 0, 0, 0)
    odr.adjust_elevations()
    elevation = b.elevationprofile.elevations[0]
    assert elevation.b == pytest.approx(-0.02)
    assert elevation.a + elevation.b * 50 == pytest.approx(3)
    assert b.lateralprofile.superelevations[0].a == pytest.approx(-0.04)
    assert _profile_problems(odr) == []


def test_user_profiles_are_kept():
    odr, (a, b, c) = _straight_chain(3)
    a.add_elevation(0, 0, 0, 0, 0)
    b.add_elevation(0, 50, 0, 0, 0)
    odr.adjust_elevations()
    assert len(b.elevationprofile.elevations) == 1
    assert b.elevationprofile.elevations[0].a == 50
    assert c.elevationprofile.elevations[0].a == pytest.approx(50)


def test_mismatch_is_reported():
    """a road with an adjusted neighbor on both sides that already differ is
    fitted; a road whose side has two adjusted neighbors can only match one,
    which gives a warning"""
    main = xodr.create_road(xodr.Line(100), 1, left_lanes=2, right_lanes=2)
    straight = xodr.create_road(xodr.Line(100), 2, left_lanes=2, right_lanes=2)
    ramp = xodr.create_road(xodr.Line(100), 3, left_lanes=0, right_lanes=1)
    main.add_successor(xodr.ElementType.junction, 100)
    straight.add_predecessor(xodr.ElementType.junction, 100)
    ramp.add_predecessor(xodr.ElementType.junction, 100)
    junction = xodr.DirectJunctionCreator(100, "exit")
    junction.add_connection(main, straight)
    junction.add_connection(main, ramp, -3, -1)
    odr = xodr.OpenDrive("exit")
    for road in (main, straight, ramp):
        odr.add_road(road)
    odr.add_junction_creator(junction)
    odr.adjust_roads_and_lanes()
    straight.add_elevation(0, 0, 0, 0, 0)
    ramp.add_elevation(0, 1, 0, 0, 0)
    with pytest.warns(UserWarning, match="does not match road 3"):
        odr.adjust_elevations()


def test_unconnected_road_warns():
    a = xodr.create_road(xodr.Line(100), 1)
    b = xodr.create_road(xodr.Line(100), 2)
    a.planview.set_start_point(0, 0, 0)
    b.planview.set_start_point(0, 50, 0)
    odr = xodr.OpenDrive("two")
    odr.add_road(a)
    odr.add_road(b)
    odr.adjust_roads_and_lanes()
    a.add_elevation(0, 3, 0, 0, 0)
    with pytest.warns(UserWarning, match=r"elevation of roads \[2\]"):
        odr.adjust_elevations()
    assert not b.is_adjusted("elevation")


def test_nothing_given_does_nothing():
    odr, roads = _straight_chain(3)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        odr.adjust_elevations()
    assert caught == []
    assert not any(r.is_adjusted("elevation") for r in roads)
    assert not any(r.is_adjusted("superelevation") for r in roads)


def test_superelevation_without_offset_adds_no_elevation():
    odr, roads = _straight_chain(3)
    roads[1].add_superelevation(0, 0.05, 0, 0, 0)
    odr.adjust_elevations()
    assert all(r.is_adjusted("superelevation") for r in roads)
    assert not any(r.is_adjusted("elevation") for r in roads)


def test_superelevation_with_offset_starts_from_zero_elevation():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        odr = _load_example("all_possible_connections")
        odr.roads["14"].add_superelevation(0, 0.05, 0, 0, 0)
        odr.adjust_elevations()
    first_normal = next(r for r in odr.roads.values() if r.road_type == -1)
    assert first_normal.elevationprofile.elevations[0].a == 0
    assert all(r.is_adjusted("elevation") for r in odr.roads.values())
    assert _profile_problems(odr) == []


def test_link_to_road_outside_the_network():
    road = xodr.create_road(xodr.Line(100), 1)
    road.add_predecessor(xodr.ElementType.road, 7, xodr.ContactPoint.end)
    odr = xodr.OpenDrive("one")
    odr.add_road(road)
    odr.adjust_roads_and_lanes()
    road.add_elevation(0, 1, 0, 0, 0)
    odr.adjust_elevations()


def test_requires_adjusted_planview():
    a = xodr.create_road(xodr.Line(100), 1)
    odr = xodr.OpenDrive("one")
    odr.add_road(a)
    a.add_elevation(0, 1, 0, 0, 0)
    with pytest.raises(RoadsAndLanesNotAdjusted):
        odr.adjust_elevations()


# ------------------------------------------------- the adjuster itself
def _adjuster(roads, road_id, domain="elevation"):
    for factory in RoadBuilder(roads).create_factories():
        if factory.main.id == road_id:
            (adjuster,) = getattr(factory, f"create_{domain}_adjusters")()
            return adjuster
    raise KeyError(road_id)


def test_priority():
    odr, (a, b, c) = _straight_chain(3)
    adjuster = _adjuster(odr.roads, 1)
    assert isinstance(adjuster, ElevationRoadAdjuster)
    assert adjuster.priority() is None
    a.add_elevation(0, 0, 0, 0, 0)
    assert adjuster.priority() == 2
    c.add_elevation(0, 0, 0, 0, 0)
    assert adjuster.priority() == 1
    b.add_elevation(0, 0, 0, 0, 0)
    assert adjuster.priority() is None


def test_priority_connecting_road():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        odr = _load_example("all_possible_connections")
    connecting = odr.roads["100"]
    adjuster = _adjuster(odr.roads, 100)
    pre = odr.roads[str(connecting.predecessor.element_id)]
    suc = odr.roads[str(connecting.successor.element_id)]
    pre.add_elevation(0, 0, 0, 0, 0)
    assert adjuster.priority() == 4
    suc.add_elevation(0, 0, 0, 0, 0)
    assert adjuster.priority() == 3


def test_every_neighbor_of_an_incoming_road():
    """an incoming road of a common junction sees all its connecting roads,
    a road with a direct junction all its junction roads"""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        odr = _load_example("all_possible_connections")
    incoming = _adjuster(odr.roads, 5)
    connecting = {c.neighbor.id for c in incoming.successor_connections} | {
        c.neighbor.id for c in incoming.predecessor_connections
    }
    expected = {
        r.id
        for r in odr.roads.values()
        if str(r.road_type) == "100"
        and 5 in (r.predecessor.element_id, r.successor.element_id)
    }
    assert expected and expected <= connecting
    direct = _adjuster(odr.roads, 14)
    neighbors = {c.neighbor.id for c in direct.successor_connections}
    assert neighbors == {16, 20}


def test_unknown_domain():
    road = xodr.create_road(xodr.Line(10), 1)
    with pytest.raises(ValueError):
        ElevationRoadAdjuster("shape", road, [], [])


def test_factories_are_created_once():
    """OpenDrive creates the factories once and uses them for the planview
    and both profiles; adding a road creates them again"""
    odr, (a, b, c) = _straight_chain(3)
    factories = odr._get_adjuster_factories()
    assert [f.main for f in factories] == [a, b, c]
    a.add_elevation(0, 1, 0, 0, 0)
    odr.adjust_elevations()
    assert odr._get_adjuster_factories() is factories
    odr.add_road(xodr.create_road(xodr.Line(10), 99))
    assert odr._get_adjuster_factories() is not factories
