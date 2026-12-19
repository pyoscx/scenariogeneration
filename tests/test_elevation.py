"""
scenariogeneration
https://github.com/pyoscx/scenariogeneration

This Source Code Form is subject to the terms of the Mozilla Public
License, v. 2.0. If a copy of the MPL was not distributed with this
file, You can obtain one at https://mozilla.org/MPL/2.0/.

Copyright (c) 2022 The scenariogeneration Authors.

"""

import numpy as np
import pytest

from scenariogeneration import prettyprint, xodr

from .xml_validator import ValidationResponse, version_validation


def test_poly3profile():
    profile = xodr.elevation._Poly3Profile(0, 0, 0, 0, 0)

    prettyprint(profile.get_element("elevation"))

    prettyprint(profile.get_element("superelevation"))

    profile1 = xodr.elevation._Poly3Profile(0, 0, 0, 0, 0, 0)
    with pytest.raises(ValueError):
        prettyprint(profile1.get_element("superelevation"))
    profile2 = xodr.elevation._Poly3Profile(0, 0, 0, 0, 0)
    profile3 = xodr.elevation._Poly3Profile(0, 0, 0, 0, 1)
    assert profile == profile2
    assert profile != profile3
    assert profile != profile1


def test_poly3profile_eval():
    profile = xodr.elevation._Poly3Profile(0, 1, 1, 0, 0)
    assert profile.eval_at_s(3) == 4
    assert profile.eval_derivative_at_s(3) == 1

    profile = xodr.elevation._Poly3Profile(5, 1, 1, 0, 0)
    assert profile.eval_at_s(8) == 4
    assert profile.eval_derivative_at_s(8) == 1


def test_poly3profile_eval():
    profile = xodr.elevation._Poly3Profile(0, 1, 1, 0, 0)
    assert profile.eval_at_s(3) == 4
    assert profile.eval_derivative_at_s(3) == 1

    profile = xodr.elevation._Poly3Profile(5, 1, 1, 0, 0)
    assert profile.eval_at_s(8) == 4
    assert profile.eval_derivative_at_s(8) == 1

    profile.elevation_type = "elevation"
    assert profile.eval_t_at_s(8, 1) == 4

    profile = xodr.elevation._Poly3Profile(
        0, np.pi / 4, 0, 0, 0, elevation_type="superelevation"
    )

    assert profile.eval_t_at_s(3, 1) == pytest.approx(1)
    assert profile.eval_t_at_s(3, -1) == pytest.approx(-1)


def test_poly3profileshape():
    profile = xodr.elevation._Poly3Profile(0, 0, 0, 0, 0, 0)

    prettyprint(profile.get_element("shape"))

    profile = xodr.elevation._Poly3Profile(0, 0, 0, 0, 0)
    with pytest.raises(ValueError):
        prettyprint(profile.get_element("shape"))


def test_elevationprofile():
    elevation = xodr.ElevationProfile()
    prettyprint(elevation.get_element())
    elevation.add_elevation(xodr.elevation._Poly3Profile(0, 0, 0, 0, 0))
    prettyprint(elevation.get_element())

    elevation2 = xodr.ElevationProfile()
    elevation2.add_elevation(xodr.elevation._Poly3Profile(0, 0, 0, 0, 0))

    elevation3 = xodr.ElevationProfile()
    elevation3.add_elevation(xodr.elevation._Poly3Profile(0, 0, 0, 0, 0))
    elevation3.add_userdata(xodr.UserData("stuffs", "morestuffs"))
    prettyprint(elevation3)
    assert elevation == elevation2
    assert elevation != elevation3

    assert (
        version_validation(
            "t_road_elevationProfile", elevation, wanted_schema="xodr"
        )
        == ValidationResponse.OK
    )


def test_elevationprofile_evaluation():
    elevation = xodr.ElevationProfile()
    elevation.add_elevation(xodr.elevation._Poly3Profile(0, 0, 0, 0, 0))
    elevation.add_elevation(xodr.elevation._Poly3Profile(10, 0, 1, 0, 0))
    elevation.add_elevation(xodr.elevation._Poly3Profile(20, 10, 2, 0, 0))
    assert elevation.eval_at_s(3) == 0
    assert elevation.eval_derivative_at_s(3) == 0
    assert elevation.eval_at_s(10) == 0
    assert elevation.eval_derivative_at_s(10) == 1
    assert elevation.eval_at_s(11) == 1
    assert elevation.eval_derivative_at_s(11) == 1
    assert elevation.eval_at_s(21) == 12
    assert elevation.eval_derivative_at_s(21) == 2


def test_elevationprofile_evaluation():
    elevation = xodr.ElevationProfile()
    elevation.add_elevation(xodr.elevation._Poly3Profile(0, 0, 0, 0, 0))
    elevation.add_elevation(xodr.elevation._Poly3Profile(10, 0, 1, 0, 0))
    elevation.add_elevation(xodr.elevation._Poly3Profile(20, 10, 2, 0, 0))
    assert elevation.eval_at_s(3) == 0
    assert elevation.eval_derivative_at_s(3) == 0
    assert elevation.eval_at_s(10) == 0
    assert elevation.eval_derivative_at_s(10) == 1
    assert elevation.eval_at_s(11) == 1
    assert elevation.eval_derivative_at_s(11) == 1
    assert elevation.eval_at_s(21) == 12
    assert elevation.eval_derivative_at_s(21) == 2


def test_lateralprofile():
    latprofile = xodr.LateralProfile()
    prettyprint(latprofile.get_element())
    latprofile.add_shape(xodr.elevation._Poly3Profile(0, 0, 0, 0, 0, 0))
    prettyprint(latprofile.get_element())
    latprofile.add_superelevation(xodr.elevation._Poly3Profile(0, 0, 0, 0, 0))
    prettyprint(latprofile.get_element())

    latprofile2 = xodr.LateralProfile()
    latprofile2.add_shape(xodr.elevation._Poly3Profile(0, 0, 0, 0, 0, 0))
    latprofile2.add_superelevation(xodr.elevation._Poly3Profile(0, 0, 0, 0, 0))

    latprofile3 = xodr.LateralProfile()
    latprofile3.add_userdata(xodr.UserData("stuffs", "morestuffs"))
    latprofile3.add_shape(xodr.elevation._Poly3Profile(0, 0, 0, 0, 0, 0))
    latprofile3.add_superelevation(xodr.elevation._Poly3Profile(0, 0, 0, 0, 3))
    prettyprint(latprofile3)

    assert latprofile2 == latprofile
    assert latprofile != latprofile3
    assert (
        version_validation(
            "t_road_lateralProfile", latprofile, wanted_schema="xodr"
        )
        == ValidationResponse.OK
    )
