"""
scenariogeneration
https://github.com/pyoscx/scenariogeneration

This Source Code Form is subject to the terms of the Mozilla Public
License, v. 2.0. If a copy of the MPL was not distributed with this
file, You can obtain one at https://mozilla.org/MPL/2.0/.

Copyright (c) 2022 The scenariogeneration Authors.

"""

import xml.etree.ElementTree as ET
from typing import Optional

import numpy as np

from .utils import XodrBase


class ElevationProfile(XodrBase):
    """Create the elevationProfile element of the road in OpenDRIVE.

    Attributes
    ----------
    elevations : list of _Poly3Profile
        List of elevation profiles.

    Methods
    -------
    get_element(elementname)
        Returns the full ElementTree of the class.
    add_elevation(elevation)
        Adds an elevation profile to the road.
    """

    def __init__(self) -> None:
        """Initialize the ElevationProfile class."""
        self.elevations = []
        super().__init__()

    def __eq__(self, other: object) -> bool:
        if isinstance(other, ElevationProfile) and super().__eq__(other):
            if self.elevations == other.elevations:
                return True
        return False

    def eval_at_s(self, s: float) -> float:
        return self.elevations[
            [i for i, x in enumerate(self.elevations) if x.s <= s][-1]
        ].eval_at_s(s)

    def eval_derivative_at_s(self, s: float) -> float:
        return self.elevations[
            [i for i, x in enumerate(self.elevations) if x.s <= s][-1]
        ].eval_derivative_at_s(s)

    def add_elevation(self, elevation: "_Poly3Profile") -> "ElevationProfile":
        """Add an elevation to the ElevationProfile.

        Parameters
        ----------
        elevation : _Poly3Profile
            The elevation profile to add to the ElevationProfile.

        Returns
        -------
        ElevationProfile
            The updated ElevationProfile object.
        """
        if not isinstance(elevation, _Poly3Profile):
            raise TypeError(
                "add_elevation requires an _Poly3Profile as input, not "
                + str(type(elevation))
            )
        self.elevations.append(elevation)
        return self

    def get_element(self) -> ET.Element:
        """Return the ElementTree of the ElevationProfile.

        Returns
        -------
        xml.etree.ElementTree.Element
            The elevationProfile element.
        """
        element = ET.Element("elevationProfile")
        self._add_additional_data_to_element(element)
        for i in self.elevations:
            element.append(i.get_element("elevation"))
        return element


class LateralProfile(XodrBase):
    """Create the lateralProfile element of the road in OpenDRIVE.

    Attributes
    ----------
    superelevations : list of _Poly3Profile
        List of superelevations of the road.
    shapes : list of _Poly3Profile
        List of shapes for the road.

    Methods
    -------
    get_element(elementname)
        Returns the full ElementTree of the class.
    add_superelevation(superelevation)
        Adds a superelevation profile to the road.
    add_shape(shape)
        Adds a shape to the lateral profile.
    """

    def __init__(self) -> None:
        """Initialize the LateralProfile class."""
        super().__init__()
        self.superelevations = []
        self.shapes = []

    def __eq__(self, other: object) -> bool:
        if isinstance(other, LateralProfile) and super().__eq__(other):
            if (
                self.superelevations == other.superelevations
                and self.shapes == other.shapes
            ):
                return True
        return False

    def add_superelevation(
        self, superelevation: "_Poly3Profile"
    ) -> "LateralProfile":
        """Add a superelevation to the LateralProfile.

        Parameters
        ----------
        superelevation : _Poly3Profile
            The superelevation profile to add to the LateralProfile.

        Returns
        -------
        LateralProfile
            The updated LateralProfile object.
        """
        if not isinstance(superelevation, _Poly3Profile):
            raise TypeError(
                "add_superelevation requires an _Poly3Profile as input, not "
                + str(type(superelevation))
            )
        self.superelevations.append(superelevation)
        return self

    def eval_superelevation_at_s(self, s: float) -> float:
        if self.superelevations:
            return self.superelevations[
                [i for i, x in enumerate(self.superelevations) if x.s <= s][-1]
            ].eval_at_s(s)
        return 0

    def eval_t_superelevation_at_s(self, s: float, t: float) -> float:
        if self.superelevations:
            return self.superelevations[
                [i for i, x in enumerate(self.superelevations) if x.s <= s][-1]
            ].eval_t_at_s(s, t)
        return 0

    def eval_superelevation_derivative_at_s(self, s: float) -> float:
        if self.superelevations:
            return self.superelevations[
                [i for i, x in enumerate(self.superelevations) if x.s <= s][-1]
            ].eval_derivative_at_s(s)
        return 0

    def add_shape(self, shape: "_Poly3Profile") -> "LateralProfile":
        """Add a shape to the LateralProfile.

        Parameters
        ----------
        shape : _Poly3Profile
            The shape profile to add to the LateralProfile.

        Returns
        -------
        LateralProfile
            The updated LateralProfile object.
        """
        if not isinstance(shape, _Poly3Profile):
            raise TypeError(
                "add_shape requires an _Poly3Profile as input, not "
                + str(type(shape))
            )
        self.shapes.append(shape)
        return self

    def get_element(self) -> ET.Element:
        """Return the ElementTree of the LateralProfile.

        Returns
        -------
        xml.etree.ElementTree.Element
            The lateralProfile element.
        """
        element = ET.Element("lateralProfile")
        self._add_additional_data_to_element(element)
        for i in self.superelevations:
            element.append(i.get_element("superelevation"))
        for i in self.shapes:
            element.append(i.get_element("shape"))
        return element


class _Poly3Profile:
    """The _Poly3Profile class describes a poly3 along the s-coordinate of a
    road. The elevation is described as a third-degree polynomial: elev(ds) = a
    + b*ds + c*ds^2 + d*ds^3 or (if t is used): shape(ds) = a + b*dt + c*dt^2 +
    d*dt^3.

    This class is used for elevation, superelevation, and shape.

    Parameters
    ----------
    s : float
        Start coordinate of the elevation.
    a : float
        Coefficient of the polynomial.
    b : float
        Coefficient of the polynomial.
    c : float
        Coefficient of the polynomial.
    d : float
        Coefficient of the polynomial.
    t : float, optional
        Variable used only for shape. Default is None.

    Attributes
    ----------
    s : float
        Start coordinate of the elevation.
    a : float
        Coefficient of the polynomial.
    b : float
        Coefficient of the polynomial.
    c : float
        Coefficient of the polynomial.
    d : float
        Coefficient of the polynomial.
    t : float
        Variable used only for shape.

    Methods
    -------
    get_element(elementname)
        Returns the full ElementTree of the class.
    get_attributes()
        Returns the attributes of the class.
    """

    def __init__(
        self,
        s: float,
        a: float,
        b: float,
        c: float,
        d: float,
        t: Optional[float] = None,
        elevation_type: str = "elevation",
    ) -> None:
        """Initialize the _Poly3Profile class.

        Parameters
        ----------
        s : float
            Start coordinate of the elevation.
        a : float
            Coefficient of the polynomial.
        b : float
            Coefficient of the polynomial.
        c : float
            Coefficient of the polynomial.
        d : float
            Coefficient of the polynomial.
        t : float, optional
            Variable used only for shape. Default is None.
        elevation_type : str, optional
            Type of elevation for t-value evaluations. Default is
            "elevation".
        """
        self.s = s
        self.a = a
        self.b = b
        self.c = c
        self.d = d
        self.t = t
        if elevation_type not in ["elevation", "superelevation", "shape"]:
            raise ValueError(
                "elevation_type can only be: elevation, superelevation, "
                "or shape, not " + elevation_type
            )
        self.elevation_type = elevation_type

    def __eq__(self, other: object) -> bool:
        if isinstance(other, _Poly3Profile):
            if self.get_attributes() == other.get_attributes():
                return True
        return False

    def eval_at_s(self, s: float) -> float:
        if s < self.s:
            raise ValueError(
                "When evaluating elevation, s must be larger than s_start."
            )
        return (
            self.a
            + self.b * (s - self.s)
            + self.c * (s - self.s) ** 2
            + self.d * (s - self.s) ** 3
        )

    def eval_t_at_s(self, s: float, t: float) -> float:
        if self.elevation_type == "elevation":
            return self.eval_at_s(s)
        elif self.elevation_type == "superelevation":
            # t is measured in the plane, the tilted surface is projected
            # along z
            return t * np.tan(self.eval_at_s(s))
        elif self.elevation_type == "shape":
            raise NotImplementedError(
                "t calculations for shape are not implemented yet."
            )
        else:
            raise ValueError(
                "elevation_type can only be: elevation, superelevation, "
                "or shape, not " + self.elevation_type
            )

    def eval_derivative_at_s(self, s: float) -> float:
        if s < self.s:
            raise ValueError(
                "When evaluating elevation, s must be larger than s_start."
            )
        return (
            self.b + 2 * self.c * (s - self.s) + 3 * self.d * (s - self.s) ** 2
        )

    def get_attributes(self) -> dict[str, str]:
        """Return the attributes of the _Poly3Profile.

        Returns
        -------
        dict
            A dictionary containing the attributes of the profile.
        """
        retdict = {}
        retdict["s"] = str(self.s)
        if self.t is not None:
            retdict["t"] = str(self.t)
        retdict["a"] = str(self.a)
        retdict["b"] = str(self.b)
        retdict["c"] = str(self.c)
        retdict["d"] = str(self.d)
        return retdict

    def get_element(self, elementname: Optional[str] = None) -> ET.Element:
        """Return the ElementTree of the _Poly3Profile.

        Parameters
        ----------
        elementname : str, optional
            Name of the element. Can be "elevation", "superelevation", or
            "shape". Default is the same as elevation_type.

        Returns
        -------
        xml.etree.ElementTree.Element
            The element representing the profile.
        """
        if elementname is None:
            elementname = self.elevation_type

        if elementname == "shape" and self.t is None:
            raise ValueError("When shape is used, the t value has to be set.")
        elif elementname != "shape" and self.t is not None:
            raise ValueError(
                "When shape is not used, the t value should not be set."
            )

        element = ET.Element(elementname, attrib=self.get_attributes())
        return element
