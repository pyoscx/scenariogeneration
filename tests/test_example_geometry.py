"""
scenariogeneration
https://github.com/pyoscx/scenariogeneration

This Source Code Form is subject to the terms of the Mozilla Public
License, v. 2.0. If a copy of the MPL was not distributed with this
file, You can obtain one at https://mozilla.org/MPL/2.0/.

Copyright (c) 2022 The scenariogeneration Authors.

Regression test for the placement of roads (OpenDrive.adjust_startpoints).

data/xodr_example_geometry.json holds the start and end pose (x, y, heading)
of every road in every example in examples/xodr. It was made when the
road_linkers classes replaced the old placement algorithm:

- all examples except all_possible_connections: the result of the old
  algorithm, which the new one reproduces;
- all_possible_connections: the result of the new algorithm. The old one
  placed 13 of its roads wrongly; for these values every pair of linked lanes
  was checked to meet.

If an example is changed on purpose, regenerate its entry.
"""

import importlib
import json
import os
import sys
from pathlib import Path

import numpy as np
import pytest

EXAMPLES = Path(__file__).parent.parent / "examples" / "xodr"
REFERENCE = json.loads(
    (Path(__file__).parent / "data" / "xodr_example_geometry.json").read_text()
)


def test_all_examples_have_a_reference():
    assert sorted(REFERENCE) == sorted(p.stem for p in EXAMPLES.glob("*.py"))


@pytest.mark.parametrize("example", sorted(REFERENCE))
def test_example_geometry(example):
    sys.path.insert(1, str(EXAMPLES))
    odr = importlib.import_module(example).Scenario().road()
    if not all(road.is_adjusted("planview") for road in odr.roads.values()):
        odr.adjust_startpoints()

    reference = REFERENCE[example]
    assert sorted(odr.roads) == sorted(reference)
    for road_id, poses in reference.items():
        road = odr.roads[road_id]
        for actual, expected in zip(
            (road.planview.get_start_point(), road.planview.get_end_point()),
            poses,
        ):
            np.testing.assert_allclose(
                actual[:2], expected[:2], atol=1e-5, err_msg=f"road {road_id}"
            )
            # compare headings independent of multiples of 2*pi
            np.testing.assert_allclose(
                [np.cos(actual[2]), np.sin(actual[2])],
                [np.cos(expected[2]), np.sin(expected[2])],
                atol=1e-6,
                err_msg=f"heading of road {road_id}",
            )
