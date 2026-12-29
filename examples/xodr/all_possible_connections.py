"""
scenariogeneration
https://github.com/pyoscx/scenariogeneration

This Source Code Form is subject to the terms of the Mozilla Public
License, v. 2.0. If a copy of the MPL was not distributed with this
file, You can obtain one at https://mozilla.org/MPL/2.0/.

Copyright (c) 2022 The scenariogeneration Authors.

  Example of a road network that contains every kind of connection that
  adjust_roads_and_lanes can patch together, in every direction.

  Only road 1 has a fixed position. Every other road is placed from a
  neighbor that is already placed, so each connection below is listed as
  "placed road <- road it is placed from", with the ends that meet. The roads
  are defined in different directions so that every combination of ends is
  used (start/end of the placed road, start/end of the road it is placed from).

  Part 1, normal road to road links:
    - road 2 start <- road 1 end
    - road 3 end   <- road 2 end
    - road 4 end   <- road 3 start
    - road 5 start <- road 4 start
    - road 9 end   <- road 6 end

  Part 2, common junctions (CommonJunctionCreator):
    junction 100, roads 5 (west), 6 (east), 7 (north), 8 (south) and 13 (north east)
    - road 100: road 5 -> road 6, straight, all lanes
    - road 101: road 5 -> road 8, right turn between the outer lanes (lane offsets)
    - road 102: road 7 -> road 5, right turn between the outer lanes (lane offsets)
    - road 103: road 13 -> road 5, turn between the inner lanes
    - road 104: road 7 -> road 8, straight, all lanes
    - road 105: road 8 -> road 13, all lanes
    junction 110, roads 9 (west), 10 (east), 11 (north), 14 (south) and 15 (north east)
    - road 110: road 9 -> road 10, straight, all lanes
    - road 111: road 9 -> road 14, right turn between the outer lanes (lane offsets)
    - road 112: road 11 -> road 9, right turn between the outer lanes (lane offsets)
    - road 113: road 15 -> road 9, turn between the inner lanes
    - road 114: road 11 -> road 14, straight, all lanes
    - road 115: road 14 -> road 15, all lanes
    Roads 104, 105, 114 and 115 make sure that every lane entering or leaving
    a junction is connected to another road.
    This places connecting roads from both ends of incoming roads, with both
    their start and their end, and incoming roads with both their start and
    their end from both ends of connecting roads.

  Part 3, direct junctions (DirectJunctionCreator), four exit ramps. Each ramp
  leaves a two way road from its outer lane and joins the outer lane of a new
  road at its other end:
    - road 20: road 10 end   -> ramp start, ramp end   -> road 21 start
               (road 10 also continues into road 12, all lanes)
    - road 22: road 7 end    -> ramp end,   ramp start -> road 23 end
    - road 24: road 8 start  -> ramp start, ramp end   -> road 25 end
    - road 26: road 1 start  -> ramp end,   ramp start -> road 27 start
    Together, the ramps are placed from both ends of the wide roads with both
    their own ends, and the wide roads after them in the same way.

  Part 4, AdjustablePlanviews (geometry and lanes created from the neighbors,
  once both of them are placed):
    - road 30: from the end of road 21 to the start of road 18
    - road 31: from the start of road 23 to the end of road 15

  Some features used:

  - create_road
  - CommonJunctionCreator
  - DirectJunctionCreator
  - AdjustablePlanview

"""

import os

import numpy as np

from scenariogeneration import ScenarioGenerator, prettyprint, xodr

JUNCTION = xodr.ElementType.junction
ROAD = xodr.ElementType.road
START = xodr.ContactPoint.start
END = xodr.ContactPoint.end


def two_way_road(length, id):
    return xodr.create_road(xodr.Line(length), id, left_lanes=2, right_lanes=2)


def ramp(curvature, id, lane_on_left):
    """a 90 degree ramp with one lane"""
    return xodr.create_road(
        xodr.Arc(curvature, angle=np.pi / 2),
        id,
        left_lanes=1 if lane_on_left else 0,
        right_lanes=0 if lane_on_left else 1,
    )


class Scenario(ScenarioGenerator):
    def __init__(self):
        super().__init__()

    def road(self, **kwargs):
        odr = xodr.OpenDrive("all possible connections")
        roads = []

        # ---------------- Part 1: normal roads, road 1 is the only fixed road
        road1 = two_way_road(50, 1)
        road2 = two_way_road(50, 2)
        road3 = two_way_road(50, 3)  # defined east to west
        road4 = two_way_road(50, 4)  # defined east to west
        road5 = two_way_road(50, 5)
        road1.planview.set_start_point(0, 0, 0)

        road1.add_successor(ROAD, 2, START)
        road2.add_predecessor(ROAD, 1, END)
        road2.add_successor(ROAD, 3, END)
        road3.add_successor(ROAD, 2, END)
        road3.add_predecessor(ROAD, 4, END)
        road4.add_successor(ROAD, 3, START)
        road4.add_predecessor(ROAD, 5, START)
        road5.add_predecessor(ROAD, 4, START)
        roads += [road1, road2, road3, road4, road5]

        # ---------------- Part 2: common junctions
        # Each junction has one arm that is placed before the junction (road 5
        # and road 9), all connections go to or from it. The other arms are
        # only connected through the junction.
        road6 = two_way_road(40, 6)
        road7 = two_way_road(60, 7)  # defined from the junction to the north
        road8 = two_way_road(60, 8)  # defined from the south to the junction
        road13 = two_way_road(
            40, 13
        )  # defined from the north east to the junction
        road9 = two_way_road(40, 9)  # defined from junction 110 to the west
        road10 = two_way_road(50, 10)  # defined from the east to the junction
        road11 = two_way_road(60, 11)  # defined from the north to the junction
        road14 = two_way_road(
            120, 14
        )  # defined from the junction to the south
        road15 = two_way_road(
            40, 15
        )  # defined from the junction to the north east
        road6.add_successor(ROAD, 9, END)
        road9.add_successor(ROAD, 6, END)
        roads += [
            road6,
            road7,
            road8,
            road13,
            road9,
            road10,
            road11,
            road14,
            road15,
        ]

        # local coordinates of the junctions, the headings point into the junction
        north_east = (
            20 + 20 * np.cos(np.pi / 4),
            20 * np.sin(np.pi / 4),
            -3 * np.pi / 4,
        )
        junction100 = xodr.CommonJunctionCreator(
            100, "junction 100", startnum=100
        )
        junction100.add_incoming_road_cartesian_geometry(
            road5, 0, 0, 0, "successor"
        )
        junction100.add_incoming_road_cartesian_geometry(
            road6, 40, 0, np.pi, "predecessor"
        )
        junction100.add_incoming_road_cartesian_geometry(
            road7, 20, 20, -np.pi / 2, "predecessor"
        )
        junction100.add_incoming_road_cartesian_geometry(
            road8, 20, -20, np.pi / 2, "successor"
        )
        junction100.add_incoming_road_cartesian_geometry(
            road13, *north_east, "successor"
        )
        # road 100: straight, all lanes
        junction100.add_connection(5, 6)
        # road 101: right turn between the outer lanes (lane offsets)
        junction100.add_connection(5, 8, -2, 2)
        # road 102: right turn between the outer lanes (lane offsets)
        junction100.add_connection(7, 5, 2, 2)
        # road 103: turn between the inner lanes (no lane offsets)
        junction100.add_connection(13, 5, -1, 1)
        # road 104 and 105: all lanes, so that no lane of roads 7, 8 and 13
        # ends in the junction
        junction100.add_connection(7, 8)
        junction100.add_connection(8, 13)

        junction110 = xodr.CommonJunctionCreator(
            110, "junction 110", startnum=110
        )
        junction110.add_incoming_road_cartesian_geometry(
            road9, 0, 0, 0, "predecessor"
        )
        junction110.add_incoming_road_cartesian_geometry(
            road10, 40, 0, np.pi, "successor"
        )
        junction110.add_incoming_road_cartesian_geometry(
            road11, 20, 20, -np.pi / 2, "successor"
        )
        junction110.add_incoming_road_cartesian_geometry(
            road14, 20, -20, np.pi / 2, "predecessor"
        )
        junction110.add_incoming_road_cartesian_geometry(
            road15, *north_east, "predecessor"
        )
        # road 110: straight, all lanes
        junction110.add_connection(9, 10)
        # road 111: right turn between the outer lanes (lane offsets)
        junction110.add_connection(9, 14, 2, -2)
        # road 112: right turn between the outer lanes (lane offsets)
        junction110.add_connection(11, 9, -2, -2)
        # road 113: turn between the inner lanes (no lane offsets)
        junction110.add_connection(15, 9, 1, -1)
        # road 114 and 115: all lanes, so that no lane of roads 11, 14 and 15
        # ends in the junction
        junction110.add_connection(11, 14)
        junction110.add_connection(14, 15)

        # ---------------- Part 3: direct junctions, four exit ramps
        # ramp 20, leaves the end of road 14, which continues into road 16 (head on)
        road16 = two_way_road(50, 16)  # defined towards road 14
        road20 = ramp(-1 / 40, 20, lane_on_left=False)
        road21 = two_way_road(50, 21)
        road14.add_successor(JUNCTION, 200)
        road16.add_successor(JUNCTION, 200)
        road20.add_predecessor(JUNCTION, 200)
        road20.add_successor(JUNCTION, 201)
        road21.add_predecessor(JUNCTION, 201)
        junction200 = xodr.DirectJunctionCreator(200, "exit from road 14")
        junction200.add_connection(road14, road16)
        junction200.add_connection(road14, road20, -2, -1)
        junction201 = xodr.DirectJunctionCreator(201, "ramp 20 into road 21")
        junction201.add_connection(road20, road21, -1, -2)

        # ramp 22, defined backwards: leaves the end of road 7 (which continues
        # into road 17) with its end
        road17 = two_way_road(50, 17)
        road22 = ramp(1 / 40, 22, lane_on_left=True)
        road23 = two_way_road(50, 23)  # defined towards the ramp
        road7.add_successor(JUNCTION, 202)
        road17.add_predecessor(JUNCTION, 202)
        road22.add_successor(JUNCTION, 202)
        road22.add_predecessor(JUNCTION, 203)
        road23.add_successor(JUNCTION, 203)
        junction202 = xodr.DirectJunctionCreator(202, "exit from road 7")
        junction202.add_connection(road7, road17)
        junction202.add_connection(road7, road22, -2, 1)
        junction203 = xodr.DirectJunctionCreator(203, "ramp 22 into road 23")
        junction203.add_connection(road22, road23, 1, 2)

        # ramp 24, leaves the start of road 8 (which continues into road 18)
        road18 = two_way_road(50, 18)  # defined towards road 8
        road24 = ramp(-1 / 40, 24, lane_on_left=False)
        road25 = two_way_road(50, 25)  # defined towards the ramp
        road8.add_predecessor(JUNCTION, 204)
        road18.add_successor(JUNCTION, 204)
        road24.add_predecessor(JUNCTION, 204)
        road24.add_successor(JUNCTION, 205)
        road25.add_successor(JUNCTION, 205)
        junction204 = xodr.DirectJunctionCreator(204, "exit from road 8")
        junction204.add_connection(road18, road8)
        junction204.add_connection(road8, road24, 2, -1)
        junction205 = xodr.DirectJunctionCreator(205, "ramp 24 into road 25")
        junction205.add_connection(road24, road25, -1, 2)

        # ramp 26, defined backwards: leaves the start of road 1 (which continues
        # into road 19, head on) with its end
        road19 = two_way_road(50, 19)  # defined from road 1 to the west
        road26 = ramp(1 / 40, 26, lane_on_left=True)
        road27 = two_way_road(50, 27)
        road1.add_predecessor(JUNCTION, 206)
        road19.add_predecessor(JUNCTION, 206)
        road26.add_successor(JUNCTION, 206)
        road26.add_predecessor(JUNCTION, 207)
        road27.add_predecessor(JUNCTION, 207)
        junction206 = xodr.DirectJunctionCreator(206, "exit from road 1")
        junction206.add_connection(road1, road19)
        junction206.add_connection(road1, road26, 2, 1)
        junction207 = xodr.DirectJunctionCreator(207, "ramp 26 into road 27")
        junction207.add_connection(road26, road27, 1, -2)

        roads += [road16, road17, road18, road19]
        roads += [
            road20,
            road21,
            road22,
            road23,
            road24,
            road25,
            road26,
            road27,
        ]
        junction_creators = [junction100, junction110] + [
            junction200,
            junction201,
            junction202,
            junction203,
            junction204,
            junction205,
            junction206,
            junction207,
        ]

        # ---------------- Part 4: AdjustablePlanviews between roads that are placed
        # road 30: from the end of road 21 to the start of road 18
        road30 = xodr.create_road(
            xodr.AdjustablePlanview(),
            30,
            left_lanes=None,
            right_lanes=None,
            center_road_mark=None,
        )
        road30.add_predecessor(ROAD, 21, END)
        road30.add_successor(ROAD, 18, START)
        road21.add_successor(ROAD, 30, START)
        road18.add_predecessor(ROAD, 30, END)

        # road 31: from the start of road 23 to the end of road 15
        road31 = xodr.create_road(
            xodr.AdjustablePlanview(),
            31,
            left_lanes=None,
            right_lanes=None,
            center_road_mark=None,
        )
        road31.add_predecessor(ROAD, 23, START)
        road31.add_successor(ROAD, 15, END)
        road23.add_predecessor(ROAD, 31, START)
        road15.add_successor(ROAD, 31, END)
        roads += [road30, road31]

        # ---------------- Finalize
        for road in roads:
            odr.add_road(road)
        for junction_creator in junction_creators:
            odr.add_junction_creator(junction_creator)

        odr.adjust_roads_and_lanes()

        # adjust the broken roadmarks so they continue between roads
        odr.adjust_roadmarks()

        return odr


if __name__ == "__main__":
    sce = Scenario()
    # Print the resulting xml
    prettyprint(sce.road().get_element())

    # write the OpenDRIVE file as xosc using current script name
    sce.generate(".")

    # uncomment the following lines to display the scenario using esmini
    from scenariogeneration import esmini

    esmini(sce, os.path.join("../esmini-demo"))
