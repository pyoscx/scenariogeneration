"""
scenariogeneration
https://github.com/pyoscx/scenariogeneration

This Source Code Form is subject to the terms of the Mozilla Public
License, v. 2.0. If a copy of the MPL was not distributed with this
file, You can obtain one at https://mozilla.org/MPL/2.0/.

Copyright (c) 2022 The scenariogeneration Authors.

"""

import pytest

from scenariogeneration import prettify, prettyprint, xodr

from .xml_validator import ValidationResponse, version_validation, xodr_schema


def test_opendrive_1_9_object_and_signal_attributes():
    signal = xodr.Signal(
        0, 0, "DE", "1", id="1", temporary=True, invalidated=False
    )
    signal.add_validity(-2, -1, layer=xodr.LaneLayer.temporary)
    assert signal.get_attributes()["temporary"] == "true"
    assert signal.get_attributes()["invalidated"] == "false"
    assert "temporary" not in xodr.Signal(0, 0, "DE", "1").get_attributes()
    assert signal.get_element().find("validity").get("layer") == "temporary"
    xodr_schema.create_element(
        "signal", type="t_road_signals_signal_road"
    ).validate(signal.get_element())

    obj = xodr.Object(
        0, 0, id="2", height=1, temporary=False, invalidated=True
    )
    obj.repeat(10, 0, bT=0, cT=0.1, dT=0.01)
    element = obj.get_element()
    assert element.attrib["temporary"] == "false"
    assert element.attrib["invalidated"] == "true"
    repeat = element.find("repeat")
    assert repeat is not None
    assert [repeat.attrib[name] for name in ("bT", "cT", "dT")] == [
        "0",
        "0.1",
        "0.01",
    ]
    xodr_schema.create_element(
        "object", type="t_road_objects_object"
    ).validate(element)


@pytest.mark.parametrize(
    "geometry,tag",
    [
        (xodr.Line(5), "line"),
        (xodr.Arc(0.1, length=5), "arc"),
        (xodr.ParamPoly3(0, 5, 0, 0, 0, 0, 0, 0), "paramPoly3"),
    ],
)
def test_opendrive_1_9_outline_curves(geometry, tag):
    curve = xodr.CurveLocal(0, 0, 0, 0, 5, 0, geometry, id=1)
    outline = xodr.Outline().add_curve(curve)
    outline.add_marking(
        xodr.Marking(
            xodr.RoadMarkColor.white, 0.2, xodr.SideType.front, 0.3, 0, 0
        )
    )
    element = outline.get_element()
    assert element.find(f"curveLocal/{tag}") is not None
    assert element.find("markings/marking") is not None
    xodr_schema.create_element(
        "outline", type="t_road_objects_object_outlines_outline"
    ).validate(element)
    with pytest.raises(
        xodr.GeneralIssueInputArguments, match="mix outline corners and curves"
    ):
        outline.add_corner(xodr.CornerLocal(0, 0, 0, 0))


def test_opendrive_1_9_signal_semantics():
    semantics = xodr.SignalSemantics().add_lane(xodr.SignalLaneSemantic.other)
    for restriction in reversed(list(xodr.SignalRestrictionType)):
        semantics.add_restriction(
            restriction,
            animal=True,
            persons=[xodr.PersonCategory.pedestrian],
            vehicles=[xodr.VehicleCategory.bicycle],
        )
    signal = xodr.Signal(0, 0, "DE", "1", id="1").set_semantics(semantics)
    element = signal.get_element()
    assert element.find("semantics/lane").get("type") == "other"
    assert element.find("semantics/prohibited/animal") is not None
    assert element.findtext("semantics/prohibited/person/type") == "pedestrian"
    assert (
        element.findtext("semantics/supplementaryAllows/vehicle/type")
        == "bicycle"
    )
    xodr_schema.create_element(
        "signal", type="t_road_signals_signal_road"
    ).validate(element)


def test_opendrive_1_9_static_board_sign():
    sign = xodr.Signal(
        0, 0, "DE", "1", id="sign", temporary=True, invalidated=False
    )
    board = xodr.StaticBoard().add_sign(sign, v=0, z=1)
    assert board == xodr.StaticBoard().add_sign(sign, v=0, z=1)
    assert board != xodr.StaticBoard().add_sign(sign, v=1, z=1)
    signal = xodr.Signal(0, 0, "DE", "board", id="board")
    element = signal.add_static_board(board).get_element()
    sign_element = element.find("staticBoard/sign")
    assert sign_element is not None
    assert sign_element.get("s") is None
    assert sign_element.get("v") == "0"
    assert sign_element.get("temporary") == "true"
    assert sign_element.get("invalidated") == "false"
    xodr_schema.create_element(
        "signal", type="t_road_signals_signal_road"
    ).validate(element)


@pytest.mark.parametrize("vertex_type", [xodr.VertexLocal, xodr.VertexRoad])
def test_skeleton_schema_validation(vertex_type):
    polyline = xodr.SkeletonPolyline(1)
    polyline.add_vertex(
        vertex_type(0, 0, 0, id=1, radius=0.1, intersection_point=True)
    )
    polyline.add_vertex(vertex_type(0, 0, 1, id=2, radius=0.1))
    polyline.add_userdata(xodr.UserData("polyline", "metadata"))
    skeleton = xodr.Skeleton().add_polyline(polyline)
    skeleton.add_userdata(xodr.UserData("skeleton", "metadata"))
    equivalent = xodr.Skeleton().add_polyline(polyline)
    equivalent.add_userdata(xodr.UserData("skeleton", "metadata"))
    assert skeleton == equivalent
    assert skeleton != xodr.Skeleton()
    assert (
        version_validation(
            "t_road_objects_object_skeleton", skeleton, wanted_schema="xodr"
        )
        == ValidationResponse.OK
    )
    road_object = xodr.Object(
        0, 0, Type=xodr.ObjectType.pole, height=2, length=1, width=1
    )
    road_object.set_skeleton(skeleton)
    assert (
        version_validation(
            "t_road_objects_object", road_object, wanted_schema="xodr"
        )
        == ValidationResponse.OK
    )


@pytest.mark.parametrize(
    "first, second",
    [
        (xodr.VertexLocal(0, 0, 0), xodr.VertexRoad(0, 0, 1)),
        (xodr.VertexRoad(0, 0, 0), xodr.VertexLocal(0, 0, 1)),
    ],
)
def test_skeleton_rejects_mixed_coordinate_systems(first, second):
    polyline = xodr.SkeletonPolyline().add_vertex(first)
    with pytest.raises(xodr.GeneralIssueInputArguments, match="Mix"):
        polyline.add_vertex(second)
    assert polyline.vertices == [first]


def test_skeleton_minimum_counts_and_types():
    with pytest.raises(ValueError, match="one polyline"):
        xodr.Skeleton().get_element()
    polyline = xodr.SkeletonPolyline()
    with pytest.raises(ValueError, match="two vertices"):
        polyline.get_element()
    polyline.add_vertex(xodr.VertexLocal(0, 0, 0))
    with pytest.raises(ValueError, match="two vertices"):
        polyline.get_element()
    with pytest.raises(TypeError):
        polyline.add_vertex("invalid")
    with pytest.raises(TypeError):
        xodr.Skeleton().add_polyline("invalid")


def test_signal_validity():
    signal = xodr.Signal(s=98.0, t=-4, country="USA", Type="R1", subtype="1")
    signal.add_validity(1, 1)
    road = xodr.create_road(xodr.Line(100), 0)
    road.add_signal(signal)
    prettyprint(road.get_element())
    assert (
        version_validation(
            "t_road_signals_signal_road", signal, wanted_schema="xodr"
        )
        == ValidationResponse.OK
    )
    with pytest.raises(TypeError):
        xodr.Signal(0, 0, "US", "R1", dynamic="dummy")
    with pytest.raises(TypeError):
        xodr.Signal(0, 0, "US", "R1", orientation="dummy")


def test_object_validity():
    guardrail = xodr.Object(
        s=0,
        t=0,
        height=0.3,
        zOffset=0.4,
        Type=xodr.ObjectType.barrier,
        name="guardRail",
    )
    guardrail.add_validity(1, 1)
    road = xodr.create_road(xodr.Line(100), 0)
    road.add_object(guardrail)
    prettyprint(road.get_element())
    assert (
        version_validation(
            "t_road_objects_object", guardrail, wanted_schema="xodr"
        )
        == ValidationResponse.OK
    )


def test_object_parking_space():
    parking_space_object = xodr.Object(
        s=0,
        t=0,
        length=5,
        width=3,
        height=0.0,
        Type=xodr.ObjectType.parkingSpace,
        name="parkingSpace",
    )
    parking_space = xodr.ParkingSpace(xodr.Access.all, "test string")
    parking_space_object.add_parking_space(parking_space)
    road = xodr.create_road(xodr.Line(100), 0)
    road.add_object(parking_space_object)
    prettyprint(road.get_element())
    assert (
        version_validation(
            "t_road_objects_object", parking_space_object, wanted_schema="xodr"
        )
        == ValidationResponse.OK
    )

    with pytest.raises(TypeError):
        xodr.ParkingSpace("dummy", "test")


def test_signal():
    signal1 = xodr.Signal(
        s=10.0,
        t=-2,
        dynamic=xodr.Dynamic.no,
        orientation=xodr.Orientation.positive,
        zOffset=0.00,
        country="US",
        Type="R1",
        subtype="1",
    )

    signal2 = xodr.Signal(
        s=20.0,
        t=-2,
        dynamic=xodr.Dynamic.no,
        orientation=xodr.Orientation.positive,
        country="DEU",
        Type="274",
        subtype="120",
        value=120,
        unit="km/h",
    )

    signal2_wRev = xodr.Signal(
        s=20.0,
        t=-2,
        dynamic=xodr.Dynamic.no,
        orientation=xodr.Orientation.positive,
        country="DEU",
        countryRevision="2017",
        Type="274",
        subtype="120",
        value=120,
        unit="km/h",
    )

    road = xodr.create_road(xodr.Line(100), 0)
    road.add_signal(signal1)
    road.add_signal(signal2)
    road.add_signal(signal2_wRev)
    prettyprint(road.get_element())
    signal3 = xodr.Signal(
        s=10.0,
        t=-2,
        dynamic=xodr.Dynamic.no,
        orientation=xodr.Orientation.positive,
        zOffset=0.00,
        country="US",
        Type="R1",
        subtype="1",
    )
    # unique fixer
    signal3.id = signal1.id
    assert signal1 == signal3
    assert signal1 != signal2
    assert signal2 != signal2_wRev
    road.planview.adjust_geometries()
    assert (
        version_validation("t_road", road, wanted_schema="xodr")
        == ValidationResponse.OK
    )
    with pytest.raises(xodr.NotEnoughInputArguments):
        sig = xodr.Signal(100, 2, "se", "c", "31", value="10")
        sig.get_attributes()


def test_signal_reference():
    signal1 = xodr.SignalReference(
        s=10.0,
        t=-2,
        orientation=xodr.Orientation.positive,
    )

    signal2 = xodr.SignalReference(
        s=20.0,
        t=-2,
        orientation=xodr.Orientation.positive,
    )

    signal2_wRev = xodr.SignalReference(
        s=20.0,
        t=-2,
        orientation=xodr.Orientation.positive,
    )

    road = xodr.create_road(xodr.Line(100), 0)
    road.add_signal(signal1)
    road.add_signal(signal2)
    road.add_signal(signal2_wRev)
    prettyprint(road.get_element())
    signal3 = xodr.SignalReference(
        s=10.0,
        t=-2,
        orientation=xodr.Orientation.positive,
    )
    # unique fixer
    signal3.id = signal1.id
    assert signal1 == signal3
    assert signal1 != signal2
    assert signal2 != signal2_wRev
    road.planview.adjust_geometries()
    assert (
        version_validation("t_road", road, wanted_schema="xodr")
        == ValidationResponse.OK
    )

    with pytest.raises(TypeError):
        xodr.SignalReference(1, 1, 1, "dummy")


def test_signal_reference_element():
    signal = xodr.Signal(
        s=10.0,
        t=-2,
        dynamic=xodr.Dynamic.no,
        orientation=xodr.Orientation.positive,
        zOffset=0.00,
        country="US",
        Type="R1",
        subtype="1",
    )

    reference = xodr.Reference(
        element_id="7",
        element_type="signal",
        type="stopline",
    )
    signal.add_reference(reference)

    road = xodr.create_road(xodr.Line(100), 0)
    road.add_signal(signal)
    prettyprint(road.get_element())

    assert (
        version_validation(
            "t_road_signals_signal_road", signal, wanted_schema="xodr"
        )
        == ValidationResponse.OK
    )

    signal_element = signal.get_element()
    reference_elements = signal_element.findall("reference")
    assert len(reference_elements) == 1
    assert reference_elements[0].attrib["elementId"] == "7"
    assert reference_elements[0].attrib["elementType"] == "signal"
    assert reference_elements[0].attrib["type"] == "stopline"

    with pytest.raises(TypeError):
        signal.add_reference("dummy")


def test_object_reference_element():
    object_reference = xodr.ObjectReference(
        s=13.1,
        t=0.0,
        id="7",
        orientation=xodr.Orientation.negative,
        validLength=0.0,
        zOffset=0.0,
    )
    object_reference.add_validity(-1, -1)

    road = xodr.create_road(xodr.Line(100), 0)
    road.add_object(object_reference)
    prettyprint(road.get_element())
    road.planview.adjust_geometries()

    assert (
        version_validation("t_road", road, wanted_schema="xodr")
        == ValidationResponse.OK
    )

    road_element = road.get_element()
    object_reference_elements = road_element.findall(
        "./objects/objectReference"
    )
    assert len(object_reference_elements) == 1
    assert object_reference_elements[0].attrib["id"] == "7"
    assert object_reference_elements[0].attrib["orientation"] == "-"
    assert object_reference_elements[0].attrib["s"] == "13.1"
    assert object_reference_elements[0].attrib["t"] == "0.0"
    assert object_reference_elements[0].attrib["validLength"] == "0.0"
    assert object_reference_elements[0].attrib["zOffset"] == "0.0"

    validity = object_reference_elements[0].find("validity")
    assert validity is not None
    assert validity.attrib["fromLane"] == "-1"
    assert validity.attrib["toLane"] == "-1"

    with pytest.raises(ValueError):
        object_reference.add_validity(1, 1)


def test_object():
    object1 = xodr.Object(
        s=10.0,
        t=-2,
        dynamic=xodr.Dynamic.no,
        orientation=xodr.Orientation.positive,
        zOffset=0.00,
        id="1",
        height=1.0,
        Type=xodr.ObjectType.pole,
    )

    # same chosen ID should cause warning and be resolved automatically
    object2 = xodr.Object(
        s=20.0,
        t=-2,
        dynamic=xodr.Dynamic.no,
        orientation=xodr.Orientation.positive,
        zOffset=0.00,
        height=10,
        id="1",
        Type=xodr.ObjectType.streetLamp,
    )

    road = xodr.create_road(xodr.Line(100), 0)
    road.add_object([object1, object2])
    prettyprint(road.get_element())
    object3 = xodr.Object(
        s=10.0,
        t=-2,
        dynamic=xodr.Dynamic.no,
        orientation=xodr.Orientation.positive,
        zOffset=0.00,
        id="1",
        height=1.0,
        Type=xodr.ObjectType.pole,
    )

    outline = xodr.Outline(id=1)
    outline.add_corner(xodr.CornerLocal(1, 2, 3, 4, 1))
    outline.add_corner(xodr.CornerLocal(1, 2, 3, 5, 2))
    object2.add_outline(outline)
    prettyprint(object2)
    object3.id = object1.id
    assert object1 == object3
    assert object2 != object1
    road.planview.adjust_geometries()
    assert (
        version_validation("t_road", road, wanted_schema="xodr")
        == ValidationResponse.OK
    )

    marking1 = xodr.Marking(
        color=xodr.RoadMarkColor.white,
        lineLength=0.2,
        side=xodr.SideType.front,
        spaceLength=0.3,
        startOffset=0.0,
        stopOffset=0.0,
        weight=xodr.RoadMarkWeight.standard,
        width=0.15,
        zOffset=0.0,
    )
    assert (
        version_validation(
            "t_road_objects_object_markings_marking",
            marking1,
            wanted_schema="xodr",
        )
        == ValidationResponse.OK
    )

    object2.add_marking(marking1)

    marking2 = xodr.Marking(
        color=xodr.RoadMarkColor.white,
        lineLength=0.2,
        side=xodr.SideType.front,
        spaceLength=0.3,
        startOffset=0.0,
        stopOffset=0.0,
        weight=xodr.RoadMarkWeight.standard,
        width=0.15,
        zOffset=0.0,
    )
    marking3 = xodr.Marking(
        color=xodr.RoadMarkColor.white,
        lineLength=0.2,
        side=xodr.SideType.rear,
        spaceLength=0.3,
        startOffset=0.0,
        stopOffset=0.0,
        weight=xodr.RoadMarkWeight.standard,
        width=0.15,
        zOffset=0.0,
    )

    assert marking1 == marking2
    assert marking2 != marking3
    marking1.add_cornerReference(cornerReference=1)
    marking1.add_cornerReference(cornerReference=2)
    prettyprint(object2)
    assert (
        version_validation(
            "t_road_objects_object", object1, wanted_schema="xodr"
        )
        == ValidationResponse.OK
    )
    object2.add_marking(marking2)
    assert marking1 != marking2


def test_object_material():
    object1 = xodr.Object(
        s=10.0,
        t=-2,
        dynamic=xodr.Dynamic.no,
        orientation=xodr.Orientation.positive,
        zOffset=0.00,
        id="1",
        height=1.0,
        Type=xodr.ObjectType.crosswalk,
    )
    object2 = xodr.Object(
        s=10.0,
        t=-2,
        dynamic=xodr.Dynamic.no,
        orientation=xodr.Orientation.positive,
        zOffset=0.00,
        id="1",
        height=1.0,
        Type=xodr.ObjectType.crosswalk,
    )
    object1.add_material(
        friction=0.8,
        roadMarkColor=xodr.RoadMarkColor.white,
        roughness=0.1,
        surface="asphalt",
    )
    object2.add_material(
        friction=0.8,
        roadMarkColor=xodr.RoadMarkColor.white,
        roughness=0.1,
        surface="asphalt",
    )
    assert object1 == object2
    object1.add_material(
        friction=0.9,
        roadMarkColor=xodr.RoadMarkColor.white,
        roughness=0.1,
        surface="asphalt",
    )
    assert object1 != object2
    prettyprint(object1)

    object3 = xodr.Object(
        s=10.0,
        t=-2,
        dynamic=xodr.Dynamic.no,
        orientation=xodr.Orientation.positive,
        zOffset=0.00,
        id="1",
        height=1.0,
        Type=xodr.ObjectType.crosswalk,
    )
    object3.add_material(friction=0.8, roughness=0.1, surface="asphalt")
    assert (
        version_validation(
            "t_road_objects_object", object3, wanted_schema="xodr"
        )
        == ValidationResponse.OK
    )


def test_tunnel():
    tunnel1 = xodr.Tunnel(
        s=10.0,
        length=10.0,
        tunnel_type=xodr.TunnelType.standard,
        id="1",
        name="Tunnel 1",
        daylight=0.79,
        lighting=0.34,
    )
    prettyprint(tunnel1)

    tunnel1_copy = xodr.Tunnel(
        s=10.0,
        length=10.0,
        tunnel_type=xodr.TunnelType.standard,
        id="1",
        name="Tunnel 1",
        daylight=0.79,
        lighting=0.34,
    )
    assert tunnel1 == tunnel1_copy

    tunnel2 = xodr.Tunnel(
        s=50.0,
        length=20.0,
        tunnel_type=xodr.TunnelType.standard,
        id="2",
        name="Tunnel 2",
        daylight=0.79,
        lighting=0.34,
    )
    assert tunnel1 != tunnel2

    assert (
        version_validation(
            "t_road_objects_tunnel", tunnel1, wanted_schema="xodr"
        )
        == ValidationResponse.OK
    )

    road = xodr.create_road(xodr.Line(100), 0)
    road.add_tunnel([tunnel1, tunnel2])
    road.planview.adjust_geometries()
    prettyprint(road)
    assert (
        version_validation("t_road", road, wanted_schema="xodr")
        == ValidationResponse.OK
    )

    assert _is_sub_element_written(tunnel1, road)
    assert _is_sub_element_written(tunnel2, road)

    tunnel1.id = 999
    assert _is_sub_element_written(tunnel1, road)

    new_tunnel = xodr.Tunnel(
        s=1.0,
        length=19.0,
        tunnel_type=xodr.TunnelType.standard,
        id="777",
        name="Tunnel",
        daylight=0.79,
        lighting=0.34,
    )
    assert not _is_sub_element_written(new_tunnel, road)

    road.add_tunnel(new_tunnel)
    assert _is_sub_element_written(new_tunnel, road)

    with pytest.raises(TypeError):
        xodr.Tunnel(1, 1, 1, "", tunnel_type="dummy")


def _is_sub_element_written(sub_element, element):
    return prettify(
        sub_element.get_element(), xml_declaration=False
    ) in prettify(element.get_element(), xml_declaration=True)


def test_repeated_object():
    object1 = xodr.Object(
        s=10.0,
        t=-2,
        dynamic=xodr.Dynamic.no,
        orientation=xodr.Orientation.positive,
        zOffset=0.00,
        height=1.0,
        Type=xodr.ObjectType.pole,
    )
    object1.repeat(100, 50)
    road = xodr.create_road(xodr.Line(100), 0)
    road.add_object(object1)
    prettyprint(road.get_element())

    object2 = xodr.Object(
        s=10.0,
        t=-2,
        dynamic=xodr.Dynamic.no,
        orientation=xodr.Orientation.positive,
        zOffset=0.00,
        height=1.0,
        Type=xodr.ObjectType.pole,
    )
    object2.repeat(100, 50)

    object3 = xodr.Object(
        s=10.0,
        t=-2,
        dynamic=xodr.Dynamic.no,
        orientation=xodr.Orientation.positive,
        zOffset=0.00,
        height=1.0,
        Type=xodr.ObjectType.pole,
    )
    object3.repeat(100, 50)

    object3.id = object1.id
    assert object1 == object3
    assert object2 != object1


def test_object_roadside():
    road = xodr.create_road(xodr.Line(100), 0)
    odr = xodr.OpenDrive("myroad")
    odr.add_road(road)
    odr.adjust_roads_and_lanes()
    object1 = xodr.Object(
        s=0,
        t=0,
        dynamic=xodr.Dynamic.no,
        orientation=xodr.Orientation.positive,
        zOffset=0.00,
        height=1.0,
        Type=xodr.ObjectType.pole,
    )
    road.add_object_roadside(object1, 50, tOffset=0.85)
    prettyprint(road.get_element())
    road.planview.adjust_geometries()
    assert (
        version_validation("t_road", road, wanted_schema="xodr")
        == ValidationResponse.OK
    )


def _get_roadside_repeats(road, distance=0, **kwargs):
    odr = xodr.OpenDrive("myroad")
    odr.add_road(road)
    odr.adjust_roads_and_lanes()
    pole = xodr.Object(0, 0, Type=xodr.ObjectType.pole, zOffset=0, height=1)
    road.add_object_roadside(pole, distance, **kwargs)
    return [
        [
            tuple(
                float(repeat.get(name))
                for name in ("s", "length", "tStart", "tEnd")
            )
            for repeat in road_object.get_element().findall("repeat")
        ]
        for road_object in road.objects
    ]


def test_object_roadside_changing_lane_width():
    road = xodr.create_road(
        xodr.Line(100), 1, 1, 1, lane_width=3, lane_width_end=6
    )
    left, right = _get_roadside_repeats(road, tOffset=0.5)
    assert left == [pytest.approx((0, 100, 3.5, 6.5))]
    assert right == [pytest.approx((0, 100, -3.5, -6.5))]


def test_object_roadside_lane_offset():
    road = xodr.create_road(xodr.Line(100), 1, 1, 1, lane_width=3)
    road.lanes.add_laneoffset(xodr.LaneOffset(0, 2))
    road.lanes.add_laneoffset(xodr.LaneOffset(40, 2, -0.1))
    road.lanes.add_laneoffset(xodr.LaneOffset(60, 0))
    left, right = _get_roadside_repeats(road, tOffset=0.5)
    assert left == [
        pytest.approx((0, 40, 5.5, 5.5)),
        pytest.approx((40, 20, 5.5, 3.5)),
        pytest.approx((60, 40, 3.5, 3.5)),
    ]
    assert right == [
        pytest.approx((0, 40, -1.5, -1.5)),
        pytest.approx((40, 20, -1.5, -3.5)),
        pytest.approx((60, 40, -3.5, -3.5)),
    ]


def test_object_roadside_lane_split():
    lanes = xodr.LaneDef(20, 60, 1, 2, -2)
    road = xodr.create_road(xodr.Line(100), 1, 1, lanes, lane_width=3)
    left, right = _get_roadside_repeats(road)
    assert left == [pytest.approx((0, 100, 3, 3))]
    assert right == [
        pytest.approx((0, 20, -3, -3)),
        pytest.approx((20, 40, -3, -6)),
        pytest.approx((60, 40, -6, -6)),
    ]


def test_object_roadside_keeps_distance():
    # objects every 25 m, no matter where the lanes change
    lanes = xodr.LaneDef(20, 60, 1, 2, -2)
    road = xodr.create_road(xodr.Line(100), 1, 1, lanes, lane_width=3)
    _, right = _get_roadside_repeats(road, 25)
    assert [repeat[0] for repeat in right] == [0, 25, 75]
    assert [repeat[0] + repeat[1] for repeat in right] == [20, 60, 100]


def test_object_roadside_offset_after_first_lanesection():
    lanes = xodr.LaneDef(20, 60, 1, 2, -2)
    road = xodr.create_road(xodr.Line(100), 1, 1, lanes, lane_width=3)
    (right,) = _get_roadside_repeats(
        road, sOffset=70, side=xodr.RoadSide.right
    )
    assert right == [pytest.approx((70, 30, -6, -6))]
    assert road.objects[0].t == pytest.approx(-6)


@pytest.mark.parametrize("s_offset", [-1, 100, 150])
def test_object_roadside_offset_outside_road(s_offset):
    road = xodr.create_road(xodr.Line(100), 1)
    with pytest.raises(ValueError):
        _get_roadside_repeats(road, sOffset=s_offset)


def test_corner_local():
    cl = xodr.CornerLocal(1, 2, 3, 4)
    cl2 = xodr.CornerLocal(1, 2, 3, 4)
    cl3 = xodr.CornerLocal(1, 2, 3, 3)
    assert cl == cl2
    assert cl != cl3
    prettyprint(cl)
    assert (
        version_validation(
            "t_road_objects_object_outlines_outline_cornerLocal",
            cl,
            wanted_schema="xodr",
        )
        == ValidationResponse.OK
    )


def test_corner_road():
    cr = xodr.CornerRoad(1, 2, 3, 4)
    cr2 = xodr.CornerRoad(1, 2, 3, 4)
    cr3 = xodr.CornerRoad(1, 2, 3, 3)
    assert cr == cr2
    assert cr != cr3
    prettyprint(cr)
    assert (
        version_validation(
            "t_road_objects_object_outlines_outline_cornerRoad",
            cr,
            wanted_schema="xodr",
        )
        == ValidationResponse.OK
    )


def test_outline():
    cr = xodr.CornerRoad(1, 2, 3, 4)
    cr_extra = xodr.CornerRoad(5, 6, 7, 8)
    cr2 = xodr.CornerLocal(1, 2, 3, 4)

    outline = xodr.Outline()
    outline.add_corner(cr)
    outline.add_corner(cr_extra)
    outline2 = xodr.Outline()
    outline2.add_corner(cr)
    outline2.add_corner(cr_extra)

    outline3 = xodr.Outline()
    outline3.add_corner(cr2)
    outline4 = xodr.Outline(
        True, xodr.FillType.asphalt, xodr.LaneType.bidirectional, False, 1
    )
    outline4.add_corner(cr2)
    prettyprint(outline)
    prettyprint(outline4)
    assert outline == outline2
    assert outline != outline3
    assert outline != outline4
    assert (
        version_validation(
            "t_road_objects_object_outlines_outline",
            outline,
            wanted_schema="xodr",
        )
        == ValidationResponse.OK
    )
