"""
scenariogeneration
https://github.com/pyoscx/scenariogeneration

This Source Code Form is subject to the terms of the Mozilla Public
License, v. 2.0. If a copy of the MPL was not distributed with this
file, You can obtain one at https://mozilla.org/MPL/2.0/.

Copyright (c) 2022 The scenariogeneration Authors.


  Example of how to create a roundabout using RoundaboutCreator

  Some features used:

  - create_road

  - RoundaboutCreator (one common junction per road, grouped in a
    junctionGroup of type roundabout)
"""

import os

import numpy as np

from scenariogeneration import ScenarioGenerator, prettyprint, xodr


class Scenario(ScenarioGenerator):
    def __init__(self):
        super().__init__()

    def road(self, **kwargs):
        # a two lane roundabout with an outer radius of 30 m
        roundabout = xodr.RoundaboutCreator(
            id=50, name="my_roundabout", radius=30, lanes=2, startnum=100
        )

        # four roads, connected to the roundabout with their end or start
        road1 = xodr.create_road(
            xodr.Line(100), id=1, left_lanes=2, right_lanes=2
        )
        road2 = xodr.create_road(
            xodr.Line(100), id=2, left_lanes=2, right_lanes=2
        )
        road3 = xodr.create_road(
            xodr.Line(100), id=3, left_lanes=1, right_lanes=1
        )
        road4 = xodr.create_road(
            xodr.Spiral(0.0001, 0.01, 100), id=4, left_lanes=1, right_lanes=1
        )

        roundabout.add_incoming_road(road1, np.pi, "successor")
        roundabout.add_incoming_road(
            road2, np.pi / 2, "predecessor", clearance=5
        )
        roundabout.add_incoming_road(road3, 0, "predecessor")
        roundabout.add_incoming_road(road4, -np.pi / 2, "successor")

        odr = xodr.OpenDrive("my_roundabout")
        for road in [road1, road2, road3, road4]:
            odr.add_road(road)

        # creates the roundabout (roundabout.create()) and adds its roads,
        # junctions and junction group
        odr.add_junction_creator(roundabout)

        odr.adjust_roads_and_lanes()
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
