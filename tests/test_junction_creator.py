import numpy as np
import pytest

from scenariogeneration import prettyprint, xodr


@pytest.mark.parametrize(
    "data",
    [
        (["predecessor", "successor", -1, -1]),
        (["successor", "predecessor", -1, -1]),
        (["successor", "successor", -1, 1]),
        (["predecessor", "predecessor", -1, 1]),
    ],
)
def test_connection_single_right_lane_to_dobule_lane(data):
    junction_creator = xodr.CommonJunctionCreator(
        id=100, name="my_junction", startnum=100
    )
    road1 = xodr.create_road(xodr.Line(100), 1, left_lanes=0, right_lanes=1)
    road2 = xodr.create_road(
        xodr.Arc(0.01, 100), 2, left_lanes=1, right_lanes=1
    )

    junction_creator.add_incoming_road_circular_geometry(
        road1, 20, 0, road_connection=data[0]
    )
    junction_creator.add_incoming_road_circular_geometry(
        road2, 20, 3, road_connection=data[1]
    )

    r1_lanes, r2_lanes = junction_creator._get_minimum_lanes_to_connect(
        road1, road2
    )
    assert r1_lanes[0] == data[2]
    assert r2_lanes[0] == data[3]
    r2_lanes, r1_lanes = junction_creator._get_minimum_lanes_to_connect(
        road2, road1
    )
    assert r1_lanes[0] == data[2]
    assert r2_lanes[0] == data[3]

    r1_lanes, r2_lanes = junction_creator._get_minimum_lanes_to_connect(
        road1, road2
    )
    assert r1_lanes[0] == data[2]
    assert r2_lanes[0] == data[3]
    r2_lanes, r1_lanes = junction_creator._get_minimum_lanes_to_connect(
        road2, road1
    )
    assert r1_lanes[0] == data[2]
    assert r2_lanes[0] == data[3]


@pytest.mark.parametrize(
    "data",
    [
        (["predecessor", "successor", 1, 1]),
        (["successor", "predecessor", 1, 1]),
        (["successor", "successor", 1, -1]),
        (["predecessor", "predecessor", 1, -1]),
    ],
)
def test_connections_single_left_lane_to_double(data):
    junction_creator = xodr.CommonJunctionCreator(
        id=100, name="my_junction", startnum=100
    )
    road1 = xodr.create_road(xodr.Line(100), 1, left_lanes=1, right_lanes=0)
    road2 = xodr.create_road(
        xodr.Arc(0.01, 100), 2, left_lanes=1, right_lanes=1
    )

    junction_creator.add_incoming_road_circular_geometry(
        road1, 20, 0, road_connection=data[0]
    )
    junction_creator.add_incoming_road_circular_geometry(
        road2, 20, 3, road_connection=data[1]
    )

    r1_lanes, r2_lanes = junction_creator._get_minimum_lanes_to_connect(
        road1, road2
    )
    assert r1_lanes[0] == data[2]
    assert r2_lanes[0] == data[3]
    r2_lanes, r1_lanes = junction_creator._get_minimum_lanes_to_connect(
        road2, road1
    )
    assert r1_lanes[0] == data[2]
    assert r2_lanes[0] == data[3]


@pytest.mark.parametrize(
    "data",
    [
        (["predecessor", "successor", 1, 1]),
        (["successor", "predecessor", 1, 1]),
        (["successor", "successor", -1, 1]),
        (["predecessor", "predecessor", -1, 1]),
    ],
)
def test_connections_double_to_single_left_lane(data):
    junction_creator = xodr.CommonJunctionCreator(
        id=100, name="my_junction", startnum=100
    )
    road1 = xodr.create_road(xodr.Line(100), 1, left_lanes=1, right_lanes=1)
    road2 = xodr.create_road(
        xodr.Arc(0.01, 100), 2, left_lanes=1, right_lanes=0
    )

    junction_creator.add_incoming_road_circular_geometry(
        road1, 20, 0, road_connection=data[0]
    )
    junction_creator.add_incoming_road_circular_geometry(
        road2, 20, 3, road_connection=data[1]
    )

    r1_lanes, r2_lanes = junction_creator._get_minimum_lanes_to_connect(
        road1, road2
    )
    assert r1_lanes[0] == data[2]
    assert r2_lanes[0] == data[3]
    r2_lanes, r1_lanes = junction_creator._get_minimum_lanes_to_connect(
        road2, road1
    )
    assert r1_lanes[0] == data[2]
    assert r2_lanes[0] == data[3]


@pytest.mark.parametrize(
    "data",
    [
        (["predecessor", "successor", -1, -1]),
        (["successor", "predecessor", -1, -1]),
        (["successor", "successor", -1, 1]),
        (["predecessor", "predecessor", -1, 1]),
    ],
)
def test_connections_double_to_single_right_lane(data):
    junction_creator = xodr.CommonJunctionCreator(
        id=100, name="my_junction", startnum=100
    )
    road1 = xodr.create_road(xodr.Line(100), 1, left_lanes=0, right_lanes=1)
    road2 = xodr.create_road(
        xodr.Arc(0.01, 100), 2, left_lanes=1, right_lanes=1
    )

    junction_creator.add_incoming_road_circular_geometry(
        road1, 20, 0, road_connection=data[0]
    )
    junction_creator.add_incoming_road_circular_geometry(
        road2, 20, 3, road_connection=data[1]
    )


@pytest.mark.parametrize(
    "data",
    [
        (["predecessor", "successor", 1, 1]),
        (["successor", "predecessor", 1, 1]),
        (["successor", "successor", 1, -1]),
        (["predecessor", "predecessor", 1, -1]),
    ],
)
def test_connections_single_left_lane_to_double(data):
    junction_creator = xodr.CommonJunctionCreator(
        id=100, name="my_junction", startnum=100
    )
    road1 = xodr.create_road(xodr.Line(100), 1, left_lanes=1, right_lanes=0)
    road2 = xodr.create_road(
        xodr.Arc(0.01, 100), 2, left_lanes=1, right_lanes=1
    )

    junction_creator.add_incoming_road_circular_geometry(
        road1, 20, 0, road_connection=data[0]
    )
    junction_creator.add_incoming_road_circular_geometry(
        road2, 20, 3, road_connection=data[1]
    )

    r1_lanes, r2_lanes = junction_creator._get_minimum_lanes_to_connect(
        road1, road2
    )
    assert r1_lanes[0] == data[2]
    assert r2_lanes[0] == data[3]
    r2_lanes, r1_lanes = junction_creator._get_minimum_lanes_to_connect(
        road2, road1
    )
    assert r1_lanes[0] == data[2]
    assert r2_lanes[0] == data[3]


@pytest.mark.parametrize(
    "data",
    [
        (["predecessor", "successor", 1, 1]),
        (["successor", "predecessor", 1, 1]),
        (["successor", "successor", -1, 1]),
        (["predecessor", "predecessor", -1, 1]),
    ],
)
def test_connections_double_to_single_left_lane(data):
    junction_creator = xodr.CommonJunctionCreator(
        id=100, name="my_junction", startnum=100
    )
    road1 = xodr.create_road(xodr.Line(100), 1, left_lanes=1, right_lanes=1)
    road2 = xodr.create_road(
        xodr.Arc(0.01, 100), 2, left_lanes=1, right_lanes=0
    )

    junction_creator.add_incoming_road_circular_geometry(
        road1, 20, 0, road_connection=data[0]
    )
    junction_creator.add_incoming_road_circular_geometry(
        road2, 20, 3, road_connection=data[1]
    )

    r1_lanes, r2_lanes = junction_creator._get_minimum_lanes_to_connect(
        road1, road2
    )
    assert r1_lanes[0] == data[2]
    assert r2_lanes[0] == data[3]
    r2_lanes, r1_lanes = junction_creator._get_minimum_lanes_to_connect(
        road2, road1
    )
    assert r1_lanes[0] == data[2]
    assert r2_lanes[0] == data[3]


@pytest.mark.parametrize(
    "data",
    [
        (["predecessor", "successor", -1, -1]),
        (["successor", "predecessor", -1, -1]),
        (["successor", "successor", -1, 1]),
        (["predecessor", "predecessor", -1, 1]),
    ],
)
def test_connections_double_to_single_right_lane(data):
    junction_creator = xodr.CommonJunctionCreator(
        id=100, name="my_junction", startnum=100
    )
    road1 = xodr.create_road(xodr.Line(100), 1, left_lanes=0, right_lanes=1)
    road2 = xodr.create_road(
        xodr.Arc(0.01, 100), 2, left_lanes=1, right_lanes=1
    )

    junction_creator.add_incoming_road_circular_geometry(
        road1, 20, 0, road_connection=data[0]
    )
    junction_creator.add_incoming_road_circular_geometry(
        road2, 20, 3, road_connection=data[1]
    )

    r1_lanes, r2_lanes = junction_creator._get_minimum_lanes_to_connect(
        road1, road2
    )
    assert r1_lanes[0] == data[2]
    assert r2_lanes[0] == data[3]
    r2_lanes, r1_lanes = junction_creator._get_minimum_lanes_to_connect(
        road2, road1
    )
    assert r1_lanes[0] == data[2]
    assert r2_lanes[0] == data[3]


@pytest.mark.parametrize(
    "data",
    [
        (["predecessor", "successor", [1, -1], [1, -1]]),
        (["successor", "predecessor", [1, -1], [1, -1]]),
        (["successor", "successor", [1, -1], [-1, 1]]),
        (["predecessor", "predecessor", [1, -1], [-1, 1]]),
    ],
)
def test_connections_left_and_right(data):
    junction_creator = xodr.CommonJunctionCreator(
        id=100, name="my_junction", startnum=100
    )
    road1 = xodr.create_road(xodr.Line(100), 1, left_lanes=1, right_lanes=1)
    road2 = xodr.create_road(
        xodr.Arc(0.01, 100), 2, left_lanes=1, right_lanes=1
    )

    junction_creator.add_incoming_road_circular_geometry(
        road1, 20, 0, road_connection=data[0]
    )
    junction_creator.add_incoming_road_circular_geometry(
        road2, 20, 3, road_connection=data[1]
    )

    r1_lanes, r2_lanes = junction_creator._get_minimum_lanes_to_connect(
        road1, road2
    )
    assert r1_lanes == data[2]
    assert r2_lanes == data[3]
    r2_lanes, r1_lanes = junction_creator._get_minimum_lanes_to_connect(
        road2, road1
    )
    assert r1_lanes == data[3]
    assert r2_lanes == data[2]


@pytest.mark.parametrize(
    "data",
    [
        (["predecessor", "successor", [1, 2, -1, -2], [1, 2, -1, -2]]),
        (["successor", "predecessor", [1, 2, -1, -2], [1, 2, -1, -2]]),
        (["successor", "successor", [1, 2, -1, -2], [-1, -2, 1, 2]]),
        (["predecessor", "predecessor", [1, 2, -1, -2], [-1, -2, 1, 2]]),
    ],
)
def test_connections_4lanes(data):
    junction_creator = xodr.CommonJunctionCreator(
        id=100, name="my_junction", startnum=100
    )
    road1 = xodr.create_road(xodr.Line(100), 1, left_lanes=2, right_lanes=2)
    road2 = xodr.create_road(
        xodr.Arc(0.01, 100), 2, left_lanes=2, right_lanes=2
    )

    junction_creator.add_incoming_road_cartesian_geometry(
        road1, -20, 0, 0, road_connection=data[0]
    )
    junction_creator.add_incoming_road_cartesian_geometry(
        road2, 20, 0, np.pi, road_connection=data[1]
    )

    r1_lanes, r2_lanes = junction_creator._get_minimum_lanes_to_connect(
        road1, road2
    )
    assert r1_lanes == data[2]
    assert r2_lanes == data[3]
    r2_lanes, r1_lanes = junction_creator._get_minimum_lanes_to_connect(
        road2, road1
    )
    assert r1_lanes == data[3]
    assert r2_lanes == data[2]


@pytest.mark.parametrize(
    "data",
    [
        (["predecessor", xodr.ContactPoint.start]),
        (["successor", xodr.ContactPoint.end]),
    ],
)
def test_contact_point_getter(data):
    jc = xodr.CommonJunctionCreator(100, "my_junction")
    road1 = xodr.create_road(xodr.Line(100), 1, left_lanes=2, right_lanes=2)
    jc.add_incoming_road_cartesian_geometry(road1, 0, 0, 0, data[0])
    jc._get_contact_point_connecting_road(1) == data[1]


@pytest.mark.parametrize(
    "data",
    [
        (["predecessor", 0]),
        (["successor", -1]),
    ],
)
def test_conected_lane_section_getter(data):
    jc = xodr.CommonJunctionCreator(100, "my_junction")
    road1 = xodr.create_road(xodr.Line(100), 1, left_lanes=2, right_lanes=2)
    jc.add_incoming_road_cartesian_geometry(road1, 0, 0, 0, data[0])
    jc._get_connecting_lane_section(0) == data[1]


@pytest.fixture()
def lane_def_fixture():
    def create_junction(r1_connection, r2_connection):
        junction_creator_direct = xodr.CommonJunctionCreator(
            id=400, name="second_highway_connection"
        )
        road1 = xodr.create_road(
            xodr.Line(100),
            1,
            left_lanes=xodr.LaneDef(20, 80, 2, 2, None, [1, 2], [3, 4]),
            right_lanes=xodr.LaneDef(20, 80, 2, 2, None, [5, 6], [7, 8]),
        )
        road2 = xodr.create_road(
            xodr.Line(100),
            2,
            left_lanes=xodr.LaneDef(20, 80, 2, 2, None, [9, 10], [11, 12]),
            right_lanes=xodr.LaneDef(20, 80, 2, 2, None, [13, 14], [15, 16]),
        )
        junction_creator_direct.add_incoming_road_cartesian_geometry(
            road1, 0, 0, 0, r1_connection
        )
        junction_creator_direct.add_incoming_road_cartesian_geometry(
            road2, 0, 20, np.pi, r2_connection
        )
        return junction_creator_direct

    return create_junction


@pytest.mark.parametrize(
    "data",
    [
        (["successor", "predecessor", [3, 4], [9, 10], [7, 8], [13, 14]]),
        (["successor", "successor", [3, 4], [15, 16], [7, 8], [11, 12]]),
        (["predecessor", "successor", [5, 6], [15, 16], [1, 2], [11, 12]]),
        (["predecessor", "predecessor", [5, 6], [9, 10], [1, 2], [13, 14]]),
    ],
)
def test_lane_def_creator(lane_def_fixture, data):
    junction_creator_direct = lane_def_fixture(data[0], data[1])
    left_lane_defs, right_lane_defs = junction_creator_direct._get_lane_defs(
        0, 1, 20
    )
    assert left_lane_defs.n_lanes_start == 2
    assert left_lane_defs.n_lanes_end == 2
    assert left_lane_defs.s_start == 0
    assert left_lane_defs.s_end == 20
    assert left_lane_defs.lane_start_widths == data[2]
    assert left_lane_defs.lane_end_widths == data[3]

    assert right_lane_defs.n_lanes_start == 2
    assert right_lane_defs.n_lanes_end == 2
    assert right_lane_defs.s_start == 0
    assert right_lane_defs.s_end == 20
    assert right_lane_defs.lane_start_widths == data[4]
    assert right_lane_defs.lane_end_widths == data[5]


def test_lane_def_unequal_lanes():
    junction_creator_direct = xodr.CommonJunctionCreator(
        id=400, name="second_highway_connection"
    )
    road1 = xodr.create_road(
        xodr.Line(100),
        1,
        left_lanes=xodr.LaneDef(20, 80, 2, 2, None, [1, 2], [3, 4]),
        right_lanes=xodr.LaneDef(20, 80, 2, 2, None, [5, 6], [7, 8]),
    )
    road2 = xodr.create_road(
        xodr.Line(100),
        2,
        left_lanes=xodr.LaneDef(20, 80, 1, 1, None, [9], [11]),
        right_lanes=xodr.LaneDef(20, 80, 1, 1, None, [13], [15]),
    )
    junction_creator_direct.add_incoming_road_cartesian_geometry(
        road1, 0, 0, 0, "successor"
    )
    junction_creator_direct.add_incoming_road_cartesian_geometry(
        road2, 0, 20, np.pi, "predecessor"
    )

    left_lane_defs, right_lane_defs = junction_creator_direct._get_lane_defs(
        0, 1, 20, True
    )
    assert left_lane_defs.n_lanes_start == 1
    assert left_lane_defs.n_lanes_end == 1
    assert left_lane_defs.s_start == 0
    assert left_lane_defs.s_end == 20
    assert left_lane_defs.lane_start_widths == [3.0]
    assert left_lane_defs.lane_end_widths == [9.0]

    assert right_lane_defs.n_lanes_start == 1
    assert right_lane_defs.n_lanes_end == 1
    assert right_lane_defs.s_start == 0
    assert right_lane_defs.s_end == 20
    assert right_lane_defs.lane_start_widths == [7.0]
    assert right_lane_defs.lane_end_widths == [13.0]


def test_equal_connections():
    road1 = xodr.create_road(xodr.Line(100), 1, 2, 2)
    road2 = xodr.create_road(xodr.Line(100), 2, 2, 2)
    jc = xodr.CommonJunctionCreator(100, "my junc")
    jc.add_incoming_road_cartesian_geometry(road1, 0, 0, 0, "successor")
    jc.add_incoming_road_cartesian_geometry(road2, 20, 0, np.pi, "predecessor")
    jc.add_connection(1, 2)
    conn_road = jc.junction_roads[0]
    assert conn_road.planview.get_total_length() == 20

    assert len(conn_road.lanes.lanesections[0].leftlanes) == 2
    assert len(conn_road.lanes.lanesections[0].rightlanes) == 2


def test_unequal_connections():
    road1 = xodr.create_road(xodr.Line(100), 1, left_lanes=2, right_lanes=2)
    road2 = xodr.create_road(xodr.Line(100), 2, left_lanes=2, right_lanes=1)
    jc = xodr.CommonJunctionCreator(100, "my junc")
    jc.add_incoming_road_cartesian_geometry(road1, 0, 0, 0, "successor")
    jc.add_incoming_road_cartesian_geometry(road2, 20, 0, np.pi, "predecessor")
    jc.add_connection(1, 2)
    conn_road = jc.junction_roads[0]
    assert conn_road.planview.get_total_length() == 20

    assert len(conn_road.lanes.lanesections[0].leftlanes) == 2
    assert len(conn_road.lanes.lanesections[0].rightlanes) == 1


def test_connection_with_laneinput_leftlanes_no_suc_pred():
    road1 = xodr.create_road(xodr.Line(100), 1, left_lanes=2, right_lanes=2)
    road2 = xodr.create_road(xodr.Line(100), 2, left_lanes=2, right_lanes=1)
    jc = xodr.CommonJunctionCreator(100, "my junc")
    jc.add_incoming_road_circular_geometry(road1, 10, 0, "successor")
    jc.add_incoming_road_circular_geometry(road2, 10, np.pi, "predecessor")
    jc.add_connection(1, 2, 1, 1)
    conn_road = jc.junction_roads[0]
    assert conn_road.planview.get_total_length() == 20

    assert len(conn_road.lanes.lanesections[0].leftlanes) == 1
    assert len(conn_road.lanes.lanesections[0].rightlanes) == 0


def test_connection_with_laneinput_rightlanes_no_suc_pred():
    road1 = xodr.create_road(xodr.Line(100), 1, left_lanes=2, right_lanes=2)
    road2 = xodr.create_road(xodr.Line(100), 2, left_lanes=2, right_lanes=1)
    jc = xodr.CommonJunctionCreator(100, "my junc")
    jc.add_incoming_road_cartesian_geometry(road1, 0, 0, 0, "successor")
    jc.add_incoming_road_cartesian_geometry(road2, 20, 0, np.pi, "predecessor")
    jc.add_connection(1, 2, -1, -1)
    conn_road = jc.junction_roads[0]
    assert conn_road.planview.get_total_length() == 20

    assert len(conn_road.lanes.lanesections[0].leftlanes) == 0
    assert len(conn_road.lanes.lanesections[0].rightlanes) == 1


def test_connection_with_laneinput_rightlanes_suc_pred_wrong_input():
    road1 = xodr.create_road(xodr.Line(100), 1, left_lanes=2, right_lanes=2)
    road2 = xodr.create_road(xodr.Line(100), 2, left_lanes=2, right_lanes=1)
    jc = xodr.CommonJunctionCreator(100, "my junc")
    jc.add_incoming_road_cartesian_geometry(road1, 0, 0, 0, "successor")
    jc.add_incoming_road_cartesian_geometry(road2, 20, 0, np.pi, "predecessor")
    with pytest.raises(xodr.exceptions.MixingDrivingDirection) as e:
        jc.add_connection(1, 2, -1, 1)


def test_connection_with_laneinput_leftlanes_no_pred_pred():
    road1 = xodr.create_road(xodr.Line(100), 1, left_lanes=2, right_lanes=2)
    road2 = xodr.create_road(xodr.Line(100), 2, left_lanes=2, right_lanes=1)
    jc = xodr.CommonJunctionCreator(100, "my junc")
    jc.add_incoming_road_circular_geometry(road1, 10, 0, "predecessor")
    jc.add_incoming_road_circular_geometry(road2, 10, np.pi, "predecessor")
    jc.add_connection(1, 2, 1, -1)
    conn_road = jc.junction_roads[0]
    assert conn_road.planview.get_total_length() == 20

    assert len(conn_road.lanes.lanesections[0].leftlanes) == 0
    assert len(conn_road.lanes.lanesections[0].rightlanes) == 1


def test_connection_with_laneinput_rightlanes_no_pred_pred():
    road1 = xodr.create_road(xodr.Line(100), 1, left_lanes=2, right_lanes=2)
    road2 = xodr.create_road(xodr.Line(100), 2, left_lanes=2, right_lanes=1)
    jc = xodr.CommonJunctionCreator(100, "my junc")
    jc.add_incoming_road_circular_geometry(road1, 10, 0, "predecessor")
    jc.add_incoming_road_circular_geometry(road2, 10, np.pi, "predecessor")
    jc.add_connection(1, 2, -1, 1)
    conn_road = jc.junction_roads[0]
    assert conn_road.planview.get_total_length() == 20

    assert len(conn_road.lanes.lanesections[0].leftlanes) == 1
    assert len(conn_road.lanes.lanesections[0].rightlanes) == 0


def test_connection_with_laneinput_rightlanes_pred_pred_wrong_input():
    road1 = xodr.create_road(xodr.Line(100), 1, left_lanes=2, right_lanes=2)
    road2 = xodr.create_road(xodr.Line(100), 2, left_lanes=2, right_lanes=1)
    jc = xodr.CommonJunctionCreator(100, "my junc")
    jc.add_incoming_road_cartesian_geometry(road1, 0, 0, 0, "predecessor")
    jc.add_incoming_road_cartesian_geometry(road2, 20, 0, np.pi, "predecessor")
    with pytest.raises(xodr.exceptions.MixingDrivingDirection) as e:
        jc.add_connection(1, 2, 1, 1)


def test_elevation_before_road_creation():
    road1 = xodr.create_road(xodr.Line(100), 1, left_lanes=2, right_lanes=2)
    road2 = xodr.create_road(xodr.Line(100), 2, left_lanes=2, right_lanes=1)
    jc = xodr.CommonJunctionCreator(100, "my junc")
    jc.add_constant_elevation(1)
    jc.add_incoming_road_circular_geometry(road1, 10, 0, "predecessor")
    jc.add_incoming_road_circular_geometry(road2, 10, np.pi, "predecessor")
    jc.add_connection(1, 2, -1, 1)
    conn_road = jc.junction_roads[0]
    assert conn_road.planview.get_total_length() == 20

    assert conn_road.elevationprofile.elevations[0].a == 1


def test_elevation_after_road_creation():
    road1 = xodr.create_road(xodr.Line(100), 1, left_lanes=2, right_lanes=2)
    road2 = xodr.create_road(xodr.Line(100), 2, left_lanes=2, right_lanes=1)
    jc = xodr.CommonJunctionCreator(100, "my junc")

    jc.add_incoming_road_circular_geometry(road1, 10, 0, "predecessor")
    jc.add_incoming_road_circular_geometry(road2, 10, np.pi, "predecessor")
    jc.add_connection(1, 2, -1, 1)
    jc.add_constant_elevation(1.0)
    conn_road = jc.junction_roads[0]

    assert conn_road.elevationprofile.elevations[0].a == 1.0


@pytest.fixture
def direct_junction_left_lane_fixture():
    junction_creator_direct = xodr.DirectJunctionCreator(
        id=400, name="second_highway_connection"
    )

    main_road = xodr.create_road(
        xodr.Line(200), 1, right_lanes=3, left_lanes=3
    )
    small_road = xodr.create_road(
        xodr.Line(200), 2, right_lanes=0, left_lanes=1
    )

    return main_road, small_road, junction_creator_direct


def test_direct_junction_offsets_pre_suc_1_left(
    direct_junction_left_lane_fixture,
):
    main_road, small_road, junction_creator = direct_junction_left_lane_fixture
    main_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    junction_creator.add_connection(small_road, main_road, 1, 3)

    assert main_road.pred_direct_junction == {small_road.id: -2}
    assert small_road.succ_direct_junction == {main_road.id: 2}
    assert junction_creator.junction.connections[0].links[0] == (1, 3)


def test_direct_junction_offsets_pre_suc_2_left(
    direct_junction_left_lane_fixture,
):
    main_road, small_road, junction_creator = direct_junction_left_lane_fixture
    main_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    junction_creator.add_connection(main_road, small_road, 3, 1)

    assert main_road.pred_direct_junction == {small_road.id: -2}
    assert small_road.succ_direct_junction == {main_road.id: 2}
    assert junction_creator.junction.connections[0].links[0] == (3, 1)


def test_direct_junction_offsets_pre_suc_3_left(
    direct_junction_left_lane_fixture,
):
    main_road, small_road, junction_creator = direct_junction_left_lane_fixture
    main_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    junction_creator.add_connection(main_road, small_road)

    assert main_road.pred_direct_junction == {small_road.id: 0}
    assert small_road.succ_direct_junction == {main_road.id: 0}
    assert junction_creator.junction.connections[0].links[0] == (1, 1)


def test_direct_junction_offsets_suc_pre_1_left(
    direct_junction_left_lane_fixture,
):
    main_road, small_road, junction_creator = direct_junction_left_lane_fixture
    main_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(small_road, main_road, 1, 3)
    assert main_road.succ_direct_junction == {small_road.id: -2}
    assert small_road.pred_direct_junction == {main_road.id: 2}
    assert junction_creator.junction.connections[0].links[0] == (1, 3)


def test_direct_junction_offsets_suc_pre_2_left(
    direct_junction_left_lane_fixture,
):
    main_road, small_road, junction_creator = direct_junction_left_lane_fixture
    main_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(main_road, small_road, 3, 1)
    assert main_road.succ_direct_junction == {small_road.id: -2}
    assert small_road.pred_direct_junction == {main_road.id: 2}
    assert junction_creator.junction.connections[0].links[0] == (3, 1)


def test_direct_junction_offsets_suc_pre_3_left(
    direct_junction_left_lane_fixture,
):
    main_road, small_road, junction_creator = direct_junction_left_lane_fixture
    main_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(main_road, small_road)
    assert main_road.succ_direct_junction == {small_road.id: 0}
    assert small_road.pred_direct_junction == {main_road.id: 0}
    assert junction_creator.junction.connections[0].links[0] == (1, 1)


def test_direct_junction_offsets_suc_suc_1_left(
    direct_junction_left_lane_fixture,
):
    main_road, small_road, junction_creator = direct_junction_left_lane_fixture
    main_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_successor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(small_road, main_road, 1, -3)
    assert main_road.succ_direct_junction == {small_road.id: 2}
    assert small_road.succ_direct_junction == {main_road.id: 2}
    assert junction_creator.junction.connections[0].links[0] == (1, -3)


def test_direct_junction_offsets_suc_suc_2_left(
    direct_junction_left_lane_fixture,
):
    main_road, small_road, junction_creator = direct_junction_left_lane_fixture
    main_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_successor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(main_road, small_road, -3, 1)
    assert main_road.succ_direct_junction == {small_road.id: 2}
    assert small_road.succ_direct_junction == {main_road.id: 2}
    assert junction_creator.junction.connections[0].links[0] == (-3, 1)


def test_direct_junction_offsets_pre_pre_1_left(
    direct_junction_left_lane_fixture,
):
    main_road, small_road, junction_creator = direct_junction_left_lane_fixture
    main_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(small_road, main_road, 1, -3)
    assert main_road.pred_direct_junction == {small_road.id: 2}
    assert small_road.pred_direct_junction == {main_road.id: 2}
    assert junction_creator.junction.connections[0].links[0] == (1, -3)


def test_direct_junction_offsets_pre_pre_2_left(
    direct_junction_left_lane_fixture,
):
    main_road, small_road, junction_creator = direct_junction_left_lane_fixture
    main_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(main_road, small_road, -3, 1)
    assert main_road.pred_direct_junction == {small_road.id: 2}
    assert small_road.pred_direct_junction == {main_road.id: 2}
    assert junction_creator.junction.connections[0].links[0] == (-3, 1)


@pytest.fixture
def direct_junction_right_lane_fixture():
    junction_creator_direct = xodr.DirectJunctionCreator(
        id=400, name="second_highway_connection"
    )

    main_road = xodr.create_road(
        xodr.Line(200), 1, right_lanes=3, left_lanes=3
    )
    small_road = xodr.create_road(
        xodr.Line(200), 2, right_lanes=1, left_lanes=0
    )

    return main_road, small_road, junction_creator_direct


def test_direct_junction_offsets_pre_suc_1_right(
    direct_junction_right_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_right_lane_fixture
    main_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    junction_creator.add_connection(small_road, main_road, -1, -3)

    assert main_road.pred_direct_junction == {small_road.id: 2}
    assert small_road.succ_direct_junction == {main_road.id: -2}
    assert junction_creator.junction.connections[0].links[0] == (-1, -3)


def test_direct_junction_offsets_pre_suc_2_right(
    direct_junction_right_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_right_lane_fixture
    main_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    junction_creator.add_connection(main_road, small_road, -3, -1)

    assert main_road.pred_direct_junction == {small_road.id: 2}
    assert small_road.succ_direct_junction == {main_road.id: -2}
    assert junction_creator.junction.connections[0].links[0] == (-3, -1)


def test_direct_junction_offsets_pre_suc_3_right(
    direct_junction_right_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_right_lane_fixture
    main_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    junction_creator.add_connection(main_road, small_road)

    assert main_road.pred_direct_junction == {small_road.id: 0}
    assert small_road.succ_direct_junction == {main_road.id: 0}
    assert junction_creator.junction.connections[0].links[0] == (-1, -1)


def test_direct_junction_offsets_suc_pre_1_right(
    direct_junction_right_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_right_lane_fixture
    main_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(small_road, main_road, -1, -3)
    assert main_road.succ_direct_junction == {small_road.id: 2}
    assert small_road.pred_direct_junction == {main_road.id: -2}
    assert junction_creator.junction.connections[0].links[0] == (-1, -3)


def test_direct_junction_offsets_suc_pre_2_right(
    direct_junction_right_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_right_lane_fixture
    main_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(main_road, small_road, -3, -1)
    assert main_road.succ_direct_junction == {small_road.id: 2}
    assert small_road.pred_direct_junction == {main_road.id: -2}
    assert junction_creator.junction.connections[0].links[0] == (-3, -1)


def test_direct_junction_offsets_suc_pre_3_right(
    direct_junction_right_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_right_lane_fixture
    main_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(main_road, small_road)
    assert main_road.succ_direct_junction == {small_road.id: 0}
    assert small_road.pred_direct_junction == {main_road.id: 0}
    assert junction_creator.junction.connections[0].links[0] == (-1, -1)


def test_direct_junction_offsets_suc_suc_1_right(
    direct_junction_right_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_right_lane_fixture
    main_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_successor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(small_road, main_road, -1, 3)
    assert main_road.succ_direct_junction == {small_road.id: -2}
    assert small_road.succ_direct_junction == {main_road.id: -2}
    assert junction_creator.junction.connections[0].links[0] == (-1, 3)


def test_direct_junction_offsets_suc_suc_2_right(
    direct_junction_right_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_right_lane_fixture
    main_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_successor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(main_road, small_road, 3, -1)
    assert main_road.succ_direct_junction == {small_road.id: -2}
    assert small_road.succ_direct_junction == {main_road.id: -2}
    assert junction_creator.junction.connections[0].links[0] == (3, -1)


def test_direct_junction_offsets_pre_pre_1_right(
    direct_junction_right_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_right_lane_fixture
    main_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(small_road, main_road, -1, 3)
    assert main_road.pred_direct_junction == {small_road.id: -2}
    assert small_road.pred_direct_junction == {main_road.id: -2}
    assert junction_creator.junction.connections[0].links[0] == (-1, 3)


def test_direct_junction_offsets_pre_pre_2_right(
    direct_junction_right_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_right_lane_fixture
    main_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(main_road, small_road, 3, -1)
    assert main_road.pred_direct_junction == {small_road.id: -2}
    assert small_road.pred_direct_junction == {main_road.id: -2}
    assert junction_creator.junction.connections[0].links[0] == (3, -1)


# multilane offset checks


@pytest.fixture
def direct_junction_left_multi_lane_fixture():
    junction_creator_direct = xodr.DirectJunctionCreator(
        id=400, name="second_highway_connection"
    )

    main_road = xodr.create_road(
        xodr.Line(200), 1, right_lanes=3, left_lanes=3
    )
    small_road = xodr.create_road(
        xodr.Line(200), 2, right_lanes=0, left_lanes=1
    )

    return main_road, small_road, junction_creator_direct


def test_direct_junction_offsets_pre_suc_1_left(
    direct_junction_left_multi_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_left_multi_lane_fixture
    main_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    junction_creator.add_connection(small_road, main_road, [1, 2], [2, 3])

    assert main_road.pred_direct_junction == {small_road.id: -1}
    assert small_road.succ_direct_junction == {main_road.id: 1}
    # assert junction_creator.junction.connections[0].links[0] == (1, 3)


def test_direct_junction_offsets_pre_suc_2_left(
    direct_junction_left_multi_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_left_multi_lane_fixture
    main_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    junction_creator.add_connection(main_road, small_road, [2, 3], [1, 2])

    assert main_road.pred_direct_junction == {small_road.id: -1}
    assert small_road.succ_direct_junction == {main_road.id: 1}
    # assert junction_creator.junction.connections[0].links[0] == (3, 1)


def test_direct_junction_offsets_suc_pre_1_left(
    direct_junction_left_multi_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_left_multi_lane_fixture
    main_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(small_road, main_road, [1, 2], [2, 3])
    assert main_road.succ_direct_junction == {small_road.id: -1}
    assert small_road.pred_direct_junction == {main_road.id: 1}
    # assert junction_creator.junction.connections[0].links[0] == (1, 3)


def test_direct_junction_offsets_suc_pre_2_left(
    direct_junction_left_multi_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_left_multi_lane_fixture
    main_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(main_road, small_road, [2, 3], [1, 2])
    assert main_road.succ_direct_junction == {small_road.id: -1}
    assert small_road.pred_direct_junction == {main_road.id: 1}
    # assert junction_creator.junction.connections[0].links[0] == (3, 1)


def test_direct_junction_offsets_suc_suc_1_left(
    direct_junction_left_multi_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_left_multi_lane_fixture
    main_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_successor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(small_road, main_road, [1, 2], [-2, -3])
    assert main_road.succ_direct_junction == {small_road.id: 1}
    assert small_road.succ_direct_junction == {main_road.id: 1}
    # assert junction_creator.junction.connections[0].links[0] == (1, -3)


def test_direct_junction_offsets_suc_suc_2_left(
    direct_junction_left_multi_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_left_multi_lane_fixture
    main_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_successor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(main_road, small_road, [-2, -3], [1, 2])
    assert main_road.succ_direct_junction == {small_road.id: 1}
    assert small_road.succ_direct_junction == {main_road.id: 1}
    # assert junction_creator.junction.connections[0].links[0] == (-3, 1)


def test_direct_junction_offsets_pre_pre_1_left(
    direct_junction_left_multi_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_left_multi_lane_fixture
    main_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(small_road, main_road, [1, 2], [-2, -3])
    assert main_road.pred_direct_junction == {small_road.id: 1}
    assert small_road.pred_direct_junction == {main_road.id: 1}
    # assert junction_creator.junction.connections[0].links[0] == (1, -3)


def test_direct_junction_offsets_pre_pre_2_left(
    direct_junction_left_multi_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_left_multi_lane_fixture
    main_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(main_road, small_road, [-2, -3], [1, 2])
    assert main_road.pred_direct_junction == {small_road.id: 1}
    assert small_road.pred_direct_junction == {main_road.id: 1}
    # assert junction_creator.junction.connections[0].links[0] == (-3, 1)


@pytest.fixture
def direct_junction_right_multi_lane_fixture():
    junction_creator_direct = xodr.DirectJunctionCreator(
        id=400, name="second_highway_connection"
    )

    main_road = xodr.create_road(
        xodr.Line(200), 1, right_lanes=3, left_lanes=3
    )
    small_road = xodr.create_road(
        xodr.Line(200), 2, right_lanes=2, left_lanes=0
    )

    return main_road, small_road, junction_creator_direct


def test_direct_junction_offsets_pre_suc_1_right(
    direct_junction_right_multi_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_right_multi_lane_fixture
    main_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    junction_creator.add_connection(small_road, main_road, [-1, -2], [-2, -3])

    assert main_road.pred_direct_junction == {small_road.id: 1}
    assert small_road.succ_direct_junction == {main_road.id: -1}
    assert junction_creator.junction.connections[0].links[0] == (-1, -2)
    assert junction_creator.junction.connections[0].links[1] == (-2, -3)


def test_direct_junction_offsets_pre_suc_1_right_wrong_input(
    direct_junction_right_multi_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_right_multi_lane_fixture
    main_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    with pytest.raises(xodr.exceptions.MixingDrivingDirection) as e:
        junction_creator.add_connection(
            small_road, main_road, [1, 2], [-2, -3]
        )


def test_direct_junction_offsets_pre_suc_2_right(
    direct_junction_right_multi_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_right_multi_lane_fixture
    main_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    junction_creator.add_connection(main_road, small_road, [-2, -3], [-1, -2])

    assert main_road.pred_direct_junction == {small_road.id: 1}
    assert small_road.succ_direct_junction == {main_road.id: -1}
    assert junction_creator.junction.connections[0].links[0] == (-2, -1)
    assert junction_creator.junction.connections[0].links[1] == (-3, -2)


def test_direct_junction_offsets_suc_pre_1_right(
    direct_junction_right_multi_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_right_multi_lane_fixture
    main_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(small_road, main_road, [-1, -2], [-2, -3])
    assert main_road.succ_direct_junction == {small_road.id: 1}
    assert small_road.pred_direct_junction == {main_road.id: -1}
    assert junction_creator.junction.connections[0].links[0] == (-1, -2)
    assert junction_creator.junction.connections[0].links[1] == (-2, -3)


def test_direct_junction_offsets_suc_pre_2_right(
    direct_junction_right_multi_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_right_multi_lane_fixture
    main_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(main_road, small_road, [-2, -3], [-1, -2])
    assert main_road.succ_direct_junction == {small_road.id: 1}
    assert small_road.pred_direct_junction == {main_road.id: -1}
    assert junction_creator.junction.connections[0].links[0] == (-2, -1)
    assert junction_creator.junction.connections[0].links[1] == (-3, -2)


def test_direct_junction_offsets_suc_suc_1_right(
    direct_junction_right_multi_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_right_multi_lane_fixture
    main_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_successor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(small_road, main_road, [-1, -2], [2, 3])
    assert main_road.succ_direct_junction == {small_road.id: -1}
    assert small_road.succ_direct_junction == {main_road.id: -1}
    assert junction_creator.junction.connections[0].links[0] == (-1, 2)
    assert junction_creator.junction.connections[0].links[1] == (-2, 3)


def test_direct_junction_offsets_suc_suc_1_right_wrong_input(
    direct_junction_right_multi_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_right_multi_lane_fixture
    main_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    with pytest.raises(xodr.exceptions.MixingDrivingDirection) as e:
        junction_creator.add_connection(
            small_road, main_road, [-1, -2], [2, 3]
        )


def test_direct_junction_offsets_suc_suc_2_right(
    direct_junction_right_multi_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_right_multi_lane_fixture
    main_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_successor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(main_road, small_road, [2, 3], [-1, -2])
    assert main_road.succ_direct_junction == {small_road.id: -1}
    assert small_road.succ_direct_junction == {main_road.id: -1}
    assert junction_creator.junction.connections[0].links[0] == (2, -1)
    assert junction_creator.junction.connections[0].links[1] == (3, -2)


def test_direct_junction_offsets_pre_pre_1_right(
    direct_junction_right_multi_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_right_multi_lane_fixture
    main_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(small_road, main_road, [-1, -2], [2, 3])
    assert main_road.pred_direct_junction == {small_road.id: -1}
    assert small_road.pred_direct_junction == {main_road.id: -1}
    assert junction_creator.junction.connections[0].links[0] == (-1, 2)
    assert junction_creator.junction.connections[0].links[1] == (-2, 3)


def test_direct_junction_offsets_pre_pre_2_right(
    direct_junction_right_multi_lane_fixture,
):
    (
        main_road,
        small_road,
        junction_creator,
    ) = direct_junction_right_multi_lane_fixture
    main_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)

    junction_creator.add_connection(main_road, small_road, [2, 3], [-1, -2])
    assert main_road.pred_direct_junction == {small_road.id: -1}
    assert small_road.pred_direct_junction == {main_road.id: -1}
    assert junction_creator.junction.connections[0].links[0] == (2, -1)
    assert junction_creator.junction.connections[0].links[1] == (3, -2)


@pytest.fixture
def direct_junction_both_lane_fixture():
    junction_creator_direct = xodr.DirectJunctionCreator(
        id=400, name="second_highway_connection"
    )

    main_road = xodr.create_road(
        xodr.Line(200), 1, right_lanes=3, left_lanes=3
    )
    small_road = xodr.create_road(
        xodr.Line(200), 2, right_lanes=1, left_lanes=1
    )

    return main_road, small_road, junction_creator_direct


def test_direct_junction_minimum_connection_pre_suc(
    direct_junction_both_lane_fixture,
):
    main_road, small_road, junction_creator = direct_junction_both_lane_fixture
    main_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    junction_creator.add_connection(main_road, small_road)
    assert len(junction_creator.junction.connections) == 1
    assert len(junction_creator.junction.connections[0].links) == 2
    assert junction_creator.junction.connections[0].links[0] == (-1, -1)
    assert junction_creator.junction.connections[0].links[1] == (1, 1)


def test_direct_junction_minimum_connection_suc_pred(
    direct_junction_both_lane_fixture,
):
    main_road, small_road, junction_creator = direct_junction_both_lane_fixture
    main_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)
    junction_creator.add_connection(main_road, small_road)
    assert len(junction_creator.junction.connections) == 1
    assert len(junction_creator.junction.connections[0].links) == 2
    assert junction_creator.junction.connections[0].links[0] == (-1, -1)
    assert junction_creator.junction.connections[0].links[1] == (1, 1)


def test_direct_junction_minimum_connection_suc_suc(
    direct_junction_both_lane_fixture,
):
    main_road, small_road, junction_creator = direct_junction_both_lane_fixture
    main_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_successor(xodr.ElementType.junction, junction_creator.id)
    junction_creator.add_connection(main_road, small_road)
    assert len(junction_creator.junction.connections) == 1
    assert len(junction_creator.junction.connections[0].links) == 2
    assert junction_creator.junction.connections[0].links[0] == (1, -1)
    assert junction_creator.junction.connections[0].links[1] == (-1, 1)


def test_direct_junction_minimum_connection_pred_pred(
    direct_junction_both_lane_fixture,
):
    main_road, small_road, junction_creator = direct_junction_both_lane_fixture
    main_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)
    small_road.add_predecessor(xodr.ElementType.junction, junction_creator.id)
    junction_creator.add_connection(main_road, small_road)
    assert len(junction_creator.junction.connections) == 1
    assert len(junction_creator.junction.connections[0].links) == 2
    assert junction_creator.junction.connections[0].links[0] == (1, -1)
    assert junction_creator.junction.connections[0].links[1] == (-1, 1)


def _add_incoming(jc, road, geometry, road_connection=None):
    if geometry == "cartesian":
        jc.add_incoming_road_cartesian_geometry(road, 0, 0, 0, road_connection)
    else:
        jc.add_incoming_road_circular_geometry(road, 20, 0, road_connection)


@pytest.mark.parametrize("geometry", ["cartesian", "circular"])
def test_common_junction_adjustable_planview_with_its_start(geometry):
    road = xodr.create_road(xodr.AdjustablePlanview(), 1, 2, 2)
    jc = xodr.CommonJunctionCreator(100, "my junc")
    _add_incoming(jc, road, geometry, "predecessor")
    assert jc.incoming_roads == [road]


@pytest.mark.parametrize("already_linked", [False, True])
@pytest.mark.parametrize("geometry", ["cartesian", "circular"])
def test_common_junction_rejects_adjustable_planview_with_its_end(
    geometry, already_linked
):
    """the creator needs the length of the road to read its lanes at the end"""
    road = xodr.create_road(xodr.AdjustablePlanview(), 1, 2, 2)
    jc = xodr.CommonJunctionCreator(100, "my junc")
    if already_linked:
        road.add_successor(xodr.ElementType.junction, 100)
    with pytest.raises(xodr.GeneralIssueInputArguments):
        _add_incoming(
            jc, road, geometry, None if already_linked else "successor"
        )
    # nothing was added for the rejected road
    assert jc.incoming_roads == []
    assert road.predecessor is None
    assert (road.successor is not None) == already_linked


@pytest.mark.parametrize("road_connection", ["predecessor", "successor"])
def test_common_junction_rejects_adjustable_planview_without_lanes(
    road_connection,
):
    road = xodr.create_road(
        xodr.AdjustablePlanview(),
        1,
        left_lanes=None,
        right_lanes=None,
        center_road_mark=None,
    )
    jc = xodr.CommonJunctionCreator(100, "my junc")
    with pytest.raises(xodr.GeneralIssueInputArguments):
        _add_incoming(jc, road, "cartesian", road_connection)
    assert jc.incoming_roads == []


def _direct_junction_roads(adjustable, lanes=True, adjustable_end=True):
    kw = (
        {}
        if lanes
        else dict(left_lanes=None, right_lanes=None, center_road_mark=None)
    )
    road1 = xodr.create_road(xodr.Line(100), 1, 2, 2)
    road2 = xodr.create_road(xodr.Line(100), 2, 1, 1)
    if adjustable == "incoming":
        road1 = xodr.create_road(
            xodr.AdjustablePlanview(),
            1,
            **({"left_lanes": 2, "right_lanes": 2} if lanes else kw),
        )
        (road1.add_successor if adjustable_end else road1.add_predecessor)(
            xodr.ElementType.junction, 100
        )
        road2.add_predecessor(xodr.ElementType.junction, 100)
    else:
        road2 = xodr.create_road(
            xodr.AdjustablePlanview(),
            2,
            **({"left_lanes": 1, "right_lanes": 1} if lanes else kw),
        )
        road1.add_successor(xodr.ElementType.junction, 100)
        (road2.add_successor if adjustable_end else road2.add_predecessor)(
            xodr.ElementType.junction, 100
        )
    return road1, road2


@pytest.mark.parametrize("adjustable", ["incoming", "linked"])
@pytest.mark.parametrize("adjustable_end", [True, False])
@pytest.mark.parametrize("lane_ids", [None, "offset"])
def test_direct_junction_adjustable_planview(
    adjustable, adjustable_end, lane_ids
):
    road1, road2 = _direct_junction_roads(
        adjustable, adjustable_end=adjustable_end
    )
    jc = xodr.DirectJunctionCreator(100, "my exit")
    if lane_ids is None:
        jc.add_connection(road1, road2)
    else:
        # road1 lane -2 continues as the outer lane of road2
        end_to_end = (
            road2.successor is not None and road1.successor is not None
        )
        start_to_start = (
            road2.predecessor is not None and road1.predecessor is not None
        )
        jc.add_connection(
            road1, road2, -2, 1 if (end_to_end or start_to_start) else -1
        )
    assert len(jc.junction.connections) == 1


@pytest.mark.parametrize("adjustable", ["incoming", "linked"])
@pytest.mark.parametrize("lane_ids", [None, (-2, -1)])
def test_direct_junction_rejects_adjustable_planview_without_lanes(
    adjustable, lane_ids
):
    road1, road2 = _direct_junction_roads(
        adjustable, lanes=False, adjustable_end=False
    )
    jc = xodr.DirectJunctionCreator(100, "my exit")
    with pytest.raises(xodr.GeneralIssueInputArguments):
        if lane_ids is None:
            jc.add_connection(road1, road2)
        else:
            jc.add_connection(road1, road2, *lane_ids)
    # nothing was written to the roads or the junction
    assert (
        road1.succ_direct_junction == {} and road2.pred_direct_junction == {}
    )
    assert jc.junction.connections == []


def _lane_inner_edge(road, lane_id, at_end):
    """world (x, y) of the inner edge of a lane at the start or end of a road"""
    x, y, h = (
        road.planview.get_end_point()
        if at_end
        else road.planview.get_start_point()
    )
    lanesection = road.lanes.lanesections[-1 if at_end else 0]
    s = road.planview.get_total_length() - lanesection.s if at_end else 0
    lanes = lanesection.leftlanes if lane_id > 0 else lanesection.rightlanes
    t = sum(lane.get_width(s) for lane in lanes[: abs(lane_id) - 1])
    t = t if lane_id > 0 else -t
    return np.array([x - t * np.sin(h), y + t * np.cos(h)])


def _junction_lane_errors(odr, junction):
    """distance between every pair of lanes linked in a junction, at both
    ends of the connecting roads"""
    errors = []
    for connection in junction.connections:
        connecting = odr.roads[str(connection.connecting_road)]
        incoming = odr.roads[str(connection.incoming_road)]
        connecting_at_end = connection.contact_point == xodr.ContactPoint.end
        incoming_at_end = bool(
            incoming.successor
            and incoming.successor.element_type == xodr.ElementType.junction
            and incoming.successor.element_id == junction.id
        )
        for incoming_lane, connecting_lane in connection.links:
            errors.append(
                np.linalg.norm(
                    _lane_inner_edge(incoming, incoming_lane, incoming_at_end)
                    - _lane_inner_edge(
                        connecting, connecting_lane, connecting_at_end
                    )
                )
            )
    return errors


@pytest.mark.parametrize("road_connection", ["predecessor", "successor"])
def test_common_junction_lane_connection_places_road_after_it(
    road_connection,
):
    """the road after a lane-specific connecting road, which only has lanes
    on one side, is placed with the lane offset of the connection"""
    road1 = xodr.create_road(xodr.Line(50), 1, left_lanes=1, right_lanes=1)
    if road_connection == "predecessor":
        road2 = xodr.create_road(xodr.Line(50), 2, left_lanes=0, right_lanes=2)
        lane_two = -2
    else:
        road2 = xodr.create_road(xodr.Line(50), 2, left_lanes=2, right_lanes=0)
        lane_two = 2
    jc = xodr.CommonJunctionCreator(100, "junction")
    jc.add_incoming_road_cartesian_geometry(road1, 0, 0, 0, "successor")
    jc.add_incoming_road_cartesian_geometry(
        road2, 30, 20, -2.5, road_connection
    )
    jc.add_connection(1, 2, -1, lane_two)
    odr = xodr.OpenDrive("junction")
    odr.add_road(road1)
    odr.add_road(road2)
    odr.add_junction_creator(jc)
    odr.adjust_roads_and_lanes()
    errors = _junction_lane_errors(odr, jc.junction)
    assert errors and max(errors) < 1e-6, errors


def _roundabout(
    lanes=2,
    arm_lanes=((1, 1), (2, 2), (1, 1), (1, 1)),
    connections=("successor", "predecessor", "predecessor", "successor"),
    angles=(np.pi, np.pi / 2, 0, -np.pi / 2),
    rule=xodr.TrafficRule.RHT,
):
    roundabout = xodr.RoundaboutCreator(
        1, "roundabout", radius=30, lanes=lanes, startnum=100, rule=rule
    )
    roads = []
    for i, (left, right) in enumerate(arm_lanes):
        road = xodr.create_road(
            xodr.Line(50), i + 1, left_lanes=left, right_lanes=right, rule=rule
        )
        roundabout.add_incoming_road(road, angles[i], connections[i])
        roads.append(road)
    return roundabout, roads


def _roundabout_odr(roundabout, roads):
    odr = xodr.OpenDrive("roundabout")
    for road in roads:
        odr.add_road(road)
    odr.add_junction_creator(roundabout)
    odr.adjust_roads_and_lanes()
    return odr


RULES = [xodr.TrafficRule.RHT, xodr.TrafficRule.LHT]


class TestRoundaboutCreator:
    def test_structure(self):
        roundabout, roads = _roundabout()
        roundabout.create()
        # one junction per road, numbered from startnum in the order added
        assert [j.id for j in roundabout.junctions] == [100, 101, 102, 103]
        assert roundabout.junction_group.junctions == [100, 101, 102, 103]
        assert (
            roundabout.junction_group.junction_type
            == xodr.JunctionGroupType.roundabout
        )
        assert roads[0].successor.element_id == 100
        assert roads[1].predecessor.element_id == 101
        # the ring roads are normal roads between the junctions, ids after
        # the junction ids
        assert [r.id for r in roundabout.ring_roads] == [104, 105, 106, 107]
        for road in roundabout.ring_roads:
            assert road.road_type == -1
            assert road.predecessor.element_type == xodr.ElementType.junction
            assert road.successor.element_type == xodr.ElementType.junction
            assert len(road.lanes.lanesections[0].rightlanes) == 2
            assert len(road.lanes.lanesections[0].leftlanes) == 0
        # through, entry and exit per junction; road 2 has two lanes in and
        # out
        assert [len(j.connections) for j in roundabout.junctions] == [
            4,
            6,
            4,
            4,
        ]
        ids = [r.id for r in roundabout.get_connecting_roads()]
        assert len(ids) == len(set(ids))
        assert min(ids) == 104

    def test_create_twice(self):
        roundabout, _ = _roundabout()
        roundabout.create()
        n_roads = len(roundabout.get_connecting_roads())
        roundabout.create()
        assert len(roundabout.get_connecting_roads()) == n_roads

    @pytest.mark.parametrize("rule", RULES)
    @pytest.mark.parametrize("ring_lanes", [1, 2, 3])
    @pytest.mark.parametrize(
        "connections",
        [
            ("successor", "predecessor", "predecessor", "successor"),
            ("predecessor", "successor", "successor", "predecessor"),
        ],
    )
    def test_lanes_meet(self, ring_lanes, connections, rule):
        roundabout, roads = _roundabout(
            lanes=ring_lanes, connections=connections, rule=rule
        )
        odr = _roundabout_odr(roundabout, roads)
        for junction in roundabout.junctions:
            errors = _junction_lane_errors(odr, junction)
            assert errors and max(errors) < 1e-6, (junction.id, errors)

    @pytest.mark.parametrize("rule", RULES)
    def test_ring_is_closed(self, rule):
        roundabout, roads = _roundabout(rule=rule)
        odr = _roundabout_odr(roundabout, roads)
        # every ring road starts where the through road before it ends
        for junction in roundabout.junctions:
            through = odr.roads[str(junction.connections[0].connecting_road)]
            ring_after = odr.roads[str(through.successor.element_id)]
            np.testing.assert_allclose(
                through.planview.get_end_point(),
                ring_after.planview.get_start_point(),
                atol=1e-6,
            )

    @pytest.mark.parametrize(
        "rule, arm_lanes",
        [
            (xodr.TrafficRule.RHT, ((0, 1), (1, 0), (1, 1), (1, 1))),
            (xodr.TrafficRule.LHT, ((1, 0), (0, 1), (1, 1), (1, 1))),
        ],
    )
    def test_one_way_roads(self, rule, arm_lanes):
        """a road with lanes only into the roundabout only gets an entry,
        one with lanes only out of it only an exit"""
        roundabout, roads = _roundabout(arm_lanes=arm_lanes, rule=rule)
        odr = _roundabout_odr(roundabout, roads)
        # through road (2 connections) and the entry or the exit
        assert len(roundabout.junctions[0].connections) == 3
        assert len(roundabout.junctions[1].connections) == 3
        for junction in roundabout.junctions:
            errors = _junction_lane_errors(odr, junction)
            assert max(errors) < 1e-6

    def test_written(self):
        roundabout, roads = _roundabout()
        odr = _roundabout_odr(roundabout, roads)
        element = odr.get_element()
        groups = element.findall("junctionGroup")
        assert len(groups) == 1
        assert groups[0].attrib == {
            "name": "roundabout",
            "id": "1",
            "type": "roundabout",
        }
        assert [
            ref.attrib["junction"]
            for ref in groups[0].findall("junctionReference")
        ] == ["100", "101", "102", "103"]
        assert len(element.findall("junction")) == 4

    def test_constant_elevation(self):
        roundabout, _ = _roundabout()
        roundabout.add_constant_elevation(5)
        roundabout.create()
        for road in roundabout.get_connecting_roads():
            assert road.elevationprofile.elevations[0].a == 5

    def test_too_few_roads(self):
        roundabout = xodr.RoundaboutCreator(1, "roundabout", 30, 2)
        road = xodr.create_road(xodr.Line(50), 1)
        roundabout.add_incoming_road(road, 0, "successor")
        with pytest.raises(xodr.NotEnoughInputArguments):
            roundabout.create()

    def test_roads_too_close(self):
        roundabout, _ = _roundabout(
            arm_lanes=((1, 1), (1, 1)),
            connections=("successor", "successor"),
            angles=(0, 0.3),
        )
        with pytest.raises(xodr.GeneralIssueInputArguments):
            roundabout.create()

    def test_same_angle(self):
        roundabout = xodr.RoundaboutCreator(1, "roundabout", 30, 2)
        roundabout.add_incoming_road(
            xodr.create_road(xodr.Line(50), 1), 0, "successor"
        )
        with pytest.raises(xodr.GeneralIssueInputArguments):
            roundabout.add_incoming_road(
                xodr.create_road(xodr.Line(50), 2), 2 * np.pi, "successor"
            )

    def test_add_after_create(self):
        roundabout, _ = _roundabout()
        roundabout.create()
        with pytest.raises(xodr.GeneralIssueInputArguments):
            roundabout.add_incoming_road(
                xodr.create_road(xodr.Line(50), 9), 1, "successor"
            )

    @pytest.mark.parametrize(
        "radius, lanes, lane_width, clearance",
        [(5, 2, 3, 10), (30, 0, 3, 10), (30, 2, 0, 10), (30, 2, 3, 0)],
    )
    def test_bad_input(self, radius, lanes, lane_width, clearance):
        with pytest.raises(xodr.GeneralIssueInputArguments):
            roundabout = xodr.RoundaboutCreator(
                1, "roundabout", radius, lanes, lane_width
            )
            roundabout.add_incoming_road(
                xodr.create_road(xodr.Line(50), 1),
                0,
                "successor",
                clearance=clearance,
            )

    def test_left_hand_traffic(self):
        roundabout, roads = _roundabout(rule=xodr.TrafficRule.LHT)
        odr = _roundabout_odr(roundabout, roads)
        assert roundabout.rule == xodr.TrafficRule.LHT
        for road in roundabout.get_connecting_roads():
            assert road.rule == xodr.TrafficRule.LHT
        for road in roundabout.ring_roads:
            assert len(road.lanes.lanesections[0].leftlanes) == 2
            assert len(road.lanes.lanesections[0].rightlanes) == 0
            assert road.planview._raw_geometries[0].curvature < 0
        # road 1 ends in the roundabout: its left lane drives in, and gets
        # the outer lane of the ring
        entry = [
            c
            for c in roundabout.junctions[0].connections
            if c.incoming_road == 1
        ]
        assert [link[0] for c in entry for link in c.links] == [1]
        entry_road = odr.roads[str(entry[0].connecting_road)]
        assert entry_road.successor.element_id in [
            r.id for r in roundabout.ring_roads
        ]
        written = odr.get_element().findall("road")
        assert {road.attrib["rule"] for road in written} == {"LHT"}

    def test_left_hand_traffic_is_mirrored(self):
        """a left hand roundabout is the mirror image of a right hand one
        with mirrored roads"""
        angles = (np.pi, np.pi / 2, 0.3, -np.pi / 2)
        arm_lanes = ((1, 2), (2, 1), (1, 1), (0, 1))
        rht, rht_roads = _roundabout(arm_lanes=arm_lanes, angles=angles)
        lht, lht_roads = _roundabout(
            arm_lanes=[(right, left) for left, right in arm_lanes],
            angles=[-angle for angle in angles],
            rule=xodr.TrafficRule.LHT,
        )
        rht_odr = _roundabout_odr(rht, rht_roads)
        lht_odr = _roundabout_odr(lht, lht_roads)
        assert sorted(rht_odr.roads) == sorted(lht_odr.roads)
        for road_id, road in rht_odr.roads.items():
            mirrored = lht_odr.roads[road_id]
            for get in ("get_start_point", "get_end_point"):
                x, y, h = getattr(road.planview, get)()
                mx, my, mh = getattr(mirrored.planview, get)()
                np.testing.assert_allclose(
                    [mx, my, np.cos(mh), np.sin(mh)],
                    [x, -y, np.cos(h), -np.sin(h)],
                    atol=1e-6,
                    err_msg="road " + road_id,
                )

    def test_wrong_traffic_rule(self):
        roundabout = xodr.RoundaboutCreator(
            1, "roundabout", 30, 2, rule=xodr.TrafficRule.LHT
        )
        with pytest.raises(xodr.GeneralIssueInputArguments):
            roundabout.add_incoming_road(
                xodr.create_road(xodr.Line(50), 1), 0, "successor"
            )

    @pytest.mark.parametrize("rule", RULES)
    def test_roadmarks(self, rule):
        """only the inner edge of the ring and the outer edges of the
        entries and exits are solid in the junctions"""
        roundabout, _ = _roundabout(
            arm_lanes=((1, 1), (2, 2), (1, 1), (1, 1)), rule=rule
        )
        roundabout.create()

        def mark(lane):
            return lane.roadmark[0].marking_type

        solid, broken = xodr.RoadMarkType.solid, xodr.RoadMarkType.broken
        for junction in roundabout.junctions:
            roads = [
                road
                for road in roundabout.junction_roads
                if road.road_type == junction.id
            ]
            through, entries_exits = roads[0], roads[1:]
            lanesection = through.lanes.lanesections[0]
            assert mark(lanesection.centerlane) == solid
            ring_lanes = lanesection.leftlanes + lanesection.rightlanes
            assert [mark(lane) for lane in ring_lanes] == [broken, broken]
            for road in entries_exits:
                lanesection = road.lanes.lanesections[0]
                assert mark(lanesection.centerlane) == broken
            # one entry and one exit per lane of the road, the second of
            # two is the outermost
            lanes = 1 if len(entries_exits) == 2 else 2
            outer = [
                mark(
                    (
                        r.lanes.lanesections[0].leftlanes
                        + r.lanes.lanesections[0].rightlanes
                    )[0]
                )
                for r in entries_exits
            ]
            assert outer == ([broken] * (lanes - 1) + [solid]) * 2
