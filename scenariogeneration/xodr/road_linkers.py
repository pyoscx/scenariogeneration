from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING, Optional, Union
from warnings import warn

import numpy as np
import pyclothoids as pcloth

from scenariogeneration.xodr.enumerations import (
    ContactPoint,
    ElementType,
    RoadMarkType,
)
from scenariogeneration.xodr.exceptions import (
    MixingDrivingDirection,
    UndefinedRoadNetwork,
)
from scenariogeneration.xodr.geometry import (
    AdjustablePlanview,
    PlanView,
    Spiral,
)
from scenariogeneration.xodr.lane_def import LaneDef, create_lanes_merge_split
from scenariogeneration.xodr.lane import (
    ExplicitRoadLine,
    Lane,
    Lanes,
    LaneSection,
    RoadLine,
    RoadMark,
)

if TYPE_CHECKING:
    # only for type hints: opendrive imports this module
    from scenariogeneration.xodr.opendrive import Road


PROFILE_DOMAINS = ("superelevation", "elevation")


def wrap_pi(angle):
    return angle % (2 * np.pi)


# ---------------------------------------------------------------- data types
# Small value types passed between the classes below, instead of tuples.


@dataclass(frozen=True)
class Pose:
    """A position and a heading, as PlanView.set_start_point takes them.

    Attributes
    ----------
    x, y : float
        the position
    h : float
        the heading
    """

    x: float
    y: float
    h: float

    @classmethod
    def of(cls, road: Road, at_end: bool) -> Pose:
        """The start or end point of a placed road"""
        planview = road.planview
        point = (
            planview.get_end_point() if at_end else planview.get_start_point()
        )
        return cls(*point)

    def turned(self, angle: float) -> Pose:
        """The same position with the heading turned by angle"""
        return Pose(self.x, self.y, wrap_pi(self.h + angle))

    def shifted(self, t: float) -> Pose:
        """Moved t to the left, perpendicular to the heading"""
        return Pose(
            self.x - t * np.sin(self.h), self.y + t * np.cos(self.h), self.h
        )

    def along(self, other: Pose) -> float:
        """How far other is ahead of this pose, along its heading"""
        return (other.x - self.x) * np.cos(self.h) + (
            other.y - self.y
        ) * np.sin(self.h)

    def lateral(self, other: Pose) -> float:
        """How far other is to the left of this pose (t)"""
        return -(other.x - self.x) * np.sin(self.h) + (
            other.y - self.y
        ) * np.cos(self.h)


@dataclass(frozen=True)
class Contact:
    """One end of a road, where it meets another road.

    Attributes
    ----------
    road : Road
        the road
    at_end : bool
        True for the end of the road, False for its start
    """

    road: Road
    at_end: bool

    @property
    def s(self) -> float:
        """The s of the contact point along the road"""
        return self.road.planview.get_total_length() if self.at_end else 0.0

    @property
    def lanesection_index(self) -> int:
        """The index of the lane section at this end"""
        return len(self.road.lanes.lanesections) - 1 if self.at_end else 0

    def pose(self) -> Pose:
        """The pose of the contact point (the road must be placed)"""
        return Pose.of(self.road, self.at_end)


@dataclass(frozen=True)
class Profile:
    """A profile (elevation or superelevation) at one point of a road.

    Attributes
    ----------
    value : float
        the value
    slope : float
        its derivative along the road's s
    """

    value: float
    slope: float


@dataclass(frozen=True)
class LaneBoundary:
    """The boundary a lane's roadmark is on: the reference line (plus the
    lane offset) for the center lane, the outer edge for the others.

    Attributes
    ----------
    lane : Lane
        the lane
    position : float or np.ndarray
        its lateral position t, or its world position (x, y)
    """

    lane: Lane
    position: Union[float, np.ndarray]

    def meets(self, other: LaneBoundary) -> bool:
        """True if the two boundaries are at the same place"""
        return (
            np.linalg.norm(np.subtract(self.position, other.position))
            < _RoadmarkJoint.TOLERANCE
        )


@dataclass(frozen=True)
class ContinuedLine:
    """A broken line that continues a broken line on the other side of a
    joint.

    Attributes
    ----------
    lane : Lane
        the lane the line belongs to
    line : RoadLine
        the line
    value : float
        the other line's value at the joint: its soffset if it touches the
        joint with its start, its remainder if with its end
    """

    lane: Lane
    line: RoadLine
    value: float


# ----------------------------------------------------------------- roadmarks
# A broken line has one free parameter: where its pattern starts (soffset at
# the start of its lane section, _remainder at the end). Two broken lines
# continue each other at a joint if they lie on lane boundaries at the same
# place, at the same toffset, have the same length and space, and their gaps
# add up to one space there. Lane data only stores the lines; everything
# that decides what continues what lives here.


class _RoadmarkJoint:
    """Pairs the broken lines on the two sides of a joint: between two lane
    sections of a road, or between two roads.

    Parameters
    ----------
    target : list[LaneBoundary]
        the boundaries of the side being adjusted
    target_from_end : bool
        the target side touches the joint with its end
    source : list[LaneBoundary]
        the boundaries of the side it continues
    source_from_end : bool
        the source side touches the joint with its end
    preferred : dict[int, int], optional
        target lane id -> source lane id to try first, where boundaries are
        at the same place (lanes of zero width)
    """

    BROKEN_MARK_TYPES = (
        RoadMarkType.broken,
        RoadMarkType.broken_broken,
        RoadMarkType.solid_broken,
        RoadMarkType.broken_solid,
    )

    # two lane boundaries closer than this (m) at a joint continue each other
    TOLERANCE = 1e-3

    def __init__(
        self,
        target: list[LaneBoundary],
        target_from_end: bool,
        source: list[LaneBoundary],
        source_from_end: bool,
        preferred: Optional[dict[int, int]] = None,
    ):
        self.target = target
        self.target_from_end = target_from_end
        self.source = source
        self.source_from_end = source_from_end
        self.preferred = preferred or {}

    @classmethod
    def between_lanesections(
        cls, lanes: Lanes, index: int, previous: int, s: float
    ) -> _RoadmarkJoint:
        """The joint at s where lane section index continues previous (the
        one before it, or after it when adjusting from the end)"""
        from_end = previous > index
        preferred = {}
        for lane in lanes.lanesections[index].leftlanes + (
            lanes.lanesections[index].rightlanes
        ):
            linked = lane.get_linked_lane_id(
                "successor" if from_end else "predecessor"
            )
            if linked is not None:
                preferred[lane.lane_id] = int(linked)
        return cls(
            cls.lane_boundaries(lanes, index, s),
            from_end,
            cls.lane_boundaries(lanes, previous, s),
            not from_end,
            preferred,
        )

    @classmethod
    def between_roads(cls, target: Contact, source: Contact) -> _RoadmarkJoint:
        """The joint where an end of one road (target) meets an end of
        another (source)"""
        return cls(
            cls.road_end_boundaries(target),
            target.at_end,
            cls.road_end_boundaries(source),
            source.at_end,
        )

    def continued_lines(self) -> list[ContinuedLine]:
        """Every broken line of the target side that continues a line of the
        source side, with the source line's value at the joint"""
        # with both ends at the joint, t points the other way
        flipped = self.target_from_end == self.source_from_end
        found = []
        for boundary in self.target:
            lines = self.broken_lines(boundary.lane)
            if not lines:
                continue
            preferred = self.preferred.get(
                boundary.lane.lane_id, boundary.lane.lane_id
            )
            candidates = sorted(
                (other.lane for other in self.source if boundary.meets(other)),
                key=lambda other_lane: other_lane.lane_id != preferred,
            )
            for line in lines:
                for other_lane in candidates:
                    other = next(
                        (
                            other
                            for other in self.broken_lines(other_lane)
                            if abs(
                                (-other.toffset if flipped else other.toffset)
                                - line.toffset
                            )
                            < self.TOLERANCE
                            and self.same_pattern(line, other)
                        ),
                        None,
                    )
                    if other is not None:
                        value = (
                            other._remainder
                            if self.source_from_end
                            else other.soffset
                        )
                        found.append(ContinuedLine(boundary.lane, line, value))
                        break
        return found

    @staticmethod
    def broken_lines(lane: Lane) -> list[RoadLine]:
        """The broken lines of a lane's roadmark that can be continued.

        A lane qualifies if it has exactly one roadmark, of a type with a
        broken line (broken, broken_broken, solid_broken, broken_solid). Only
        its lines with a length and a space are returned, so the solid line
        of solid_broken is left alone.
        """
        if len(lane.roadmark) != 1:
            return []
        roadmark = lane.roadmark[0]
        if roadmark.marking_type not in _RoadmarkJoint.BROKEN_MARK_TYPES:
            return []
        return [
            line
            for line in roadmark._line
            if line.length > 0 and line.space > 0
        ]

    @staticmethod
    def same_pattern(line: RoadLine, other: RoadLine) -> bool:
        """True if two broken lines have the same length and space"""
        return (
            abs(line.length - other.length) < 1e-9
            and abs(line.space - other.space) < 1e-9
        )

    @staticmethod
    def continued_offset(line: RoadLine, value: float) -> float:
        """The value (soffset at a start, remainder at an end) line gets to
        continue a line with the same pattern that has value at the joint.

        The two add up to one space. The result is in (-length, space]: a
        negative offset means the line starts with the end of a mark (see
        RoadmarkRoadAdjuster._add_partial_marks).
        """
        period = line.space + line.length
        offset = (line.space - value) % period
        if offset > line.space + 1e-9:
            offset -= period
        return offset

    @staticmethod
    def pattern_shift(
        line: RoadLine, value: float, other_value: float
    ) -> float:
        """How far two lines with the same pattern are from continuing each
        other at a joint (0 if they do), given both their values there;
        between 0 and half a period"""
        period = line.space + line.length
        difference = (value + other_value - line.space) % period
        return min(difference, period - difference)

    @staticmethod
    def lane_boundaries(
        lanes: Lanes, index: int, s: float
    ) -> list[LaneBoundary]:
        """The boundary of every lane of a lane section at s along the road,
        as lateral positions (t)"""
        lanesection = lanes.lanesections[index]
        center = lanes.eval_laneoffset_at_s(s)
        boundaries = [LaneBoundary(lanesection.centerlane, center)]
        for side, sign in (
            (lanesection.leftlanes, 1),
            (lanesection.rightlanes, -1),
        ):
            t = center
            for lane in sorted(side, key=lambda lane: abs(lane.lane_id)):
                t += sign * lane.get_width(s - lanesection.s)
                boundaries.append(LaneBoundary(lane, t))
        return boundaries

    @staticmethod
    def road_end_boundaries(contact: Contact) -> list[LaneBoundary]:
        """The boundaries of the lane section at one end of a placed road, as
        world positions"""
        pose = contact.pose()
        boundaries = []
        for boundary in _RoadmarkJoint.lane_boundaries(
            contact.road.lanes, contact.lanesection_index, contact.s
        ):
            point = pose.shifted(boundary.position)
            boundaries.append(
                LaneBoundary(boundary.lane, np.array([point.x, point.y]))
            )
        return boundaries


class _OffsetCalculator(ABC):
    """_OffsetCalculator is a base class that calculates the offset for
    junction type of roads

    Parameters
    ----------
    main_road : Road
        the main road
    neighbor_road : Road
        the neighboring road
    negative_offset_lanes:str
        what lanes should be used for a negative offset ("leftlanes" or
        "rightlanes")
    possitive_offset_lanes:str
        what lanes should be used for a positive offset ("leftlanes" or
        "rightlanes")
    lanesection:int
        what lanesection to look at (0 or -1)
    offset_key:str
        where to find the offsets ("succ_direct_junction",
        "pred_direct_junction","lane_offset_suc", or "lane_offset_pred")
    """

    def __init__(
        self,
        main_road: Road,
        neighbor_road: Road,
        negative_offset_lanes: str,
        possitive_offset_lanes: str,
        lanesection: int,
        offset_key: str,
    ):
        self.main_road = main_road
        self.neighbor_road = neighbor_road
        if negative_offset_lanes not in ("leftlanes", "rightlanes"):
            raise ValueError(
                "negative_offset_lanes must be 'leftlanes', 'rightlanes' not "
                f"{negative_offset_lanes}."
            )
        self.negative_offset_lanes = negative_offset_lanes

        if possitive_offset_lanes not in ("leftlanes", "rightlanes"):
            raise ValueError(
                "possitive_offset_lanes must be 'leftlanes', 'rightlanes' "
                f"not {possitive_offset_lanes}."
            )
        self.possitive_offset_lanes = possitive_offset_lanes
        self._lanesection = lanesection
        if offset_key not in (
            "succ_direct_junction",
            "pred_direct_junction",
            "lane_offset_suc",
            "lane_offset_pred",
        ):
            raise ValueError(
                "offset_key must be 'succ_direct_junction', "
                "'pred_direct_junction', 'lane_offset_suc','lane_offset_suc' "
                f"not {offset_key}."
            )
        self.offset_key = offset_key

    def _calc_offset_width(
        self, lanes: list[Lane], s: float, negative_offset: bool
    ):
        """Helper method that calculates the correct lane width

        Parameters
        ----------
        lanes : list[Lane]
            the lanes used to calculate the width
        s : float
            the s value, relative to the start of the lane section, to use
            for the width calculation
        negative_offset : bool
            if the output should be negative

        Return
        ------
        float
            the width of the lanes at s
        """
        offset_sign = 1
        if negative_offset:
            offset_sign = -1
        offset_width = sum(lane.get_width(s) for lane in lanes)
        return abs(offset_width) * offset_sign

    def _get_offset(self, offset_dict: dict, id: str | int) -> int:
        """helper, returns the value of the dict independen if id is string or
        int

        Parameters
        ----------
        offset_dict: dict[int|str:float]
            a dictionary with offsets
        id : str | id
            the id wanted
        """
        if int(id) in offset_dict:
            return offset_dict[int(id)]
        if str(id) in offset_dict:
            return offset_dict[str(id)]
        raise KeyError("Cannot find offset")

    @abstractmethod
    def calc_lane_offset_for_neighbor(self):
        """Calculates the offset to the neighbor road

        Returns
        -------
        float
        """
        ...

    @staticmethod
    def _lanesection_local_s(road: Road, lanesection: int) -> float:
        """The s-value, relative to the start of the lane section, at the end of
        the
        road the lane section belongs to.

        Parameters
        ----------
        road : Road
            the road
        lanesection : int
            0 (start of the road) or -1 (end of the road)

        Returns
        -------
        float
            0 at the start of the road, otherwise the distance from the start of
            the last lane section to the end of the road. For a road with an
            AdjustablePlanview that is not created yet, the length of its
            placeholder lanes is used.
        """
        if lanesection == 0:
            return 0.0
        if isinstance(road.planview, AdjustablePlanview):
            # not created yet: use the placeholder lanes and the length they were
            # built with (the widths at the end of the road are the same once the
            # road is created). Unknown length: use the start of the lane section.
            length = road.planview._lanes_length
            if length is None:
                return 0.0
        else:
            length = road.planview.get_total_length()
        return length - road.lanes.lanesections[lanesection].s


class _OffsetCalculatorCommonJunciton(_OffsetCalculator):
    """Calculates offsets for a common junction

    The side of the offset is decided by the connecting road's lanes: if it has
    right lanes, the right lanes are aligned with the linked lanes of the
    incoming road. This places every connecting road with lanes on one side
    so that all its lanes meet the lanes they are linked to. A connecting road
    with lanes on both sides and a non-zero offset cannot have all its lanes
    meet (create_lane_links shifts the lane ids outwards on both sides), its
    right lanes are aligned.
    """

    def calc_lane_offset_for_neighbor(self):
        sgn = False
        offset = self._get_offset(
            getattr(self.main_road, self.offset_key), self.neighbor_road.id
        )
        if (
            len(
                self.main_road.lanes.lanesections[self._lanesection].rightlanes
            )
            > 0
        ):
            sgn = True
        if offset < 0:
            lanes = getattr(
                self.neighbor_road.lanes.lanesections[self._lanesection],
                self.negative_offset_lanes,
            )
        else:
            lanes = getattr(
                self.neighbor_road.lanes.lanesections[self._lanesection],
                self.possitive_offset_lanes,
            )
        s = self._lanesection_local_s(self.neighbor_road, self._lanesection)
        return self._calc_offset_width(lanes[0 : abs(offset)], s, sgn)


class _OffsetCalculatorDirectJunciton(_OffsetCalculator):
    """Calculates offsets for roads in a direct junction

    In a direct junction one road is "wide" and one "narrow": the narrow
    road's lanes are linked to lanes further out on the wide road, k=|offset|
    lanes of the wide road lie between the two reference lines.
    DirectJunctionCreator stores the offset in both roads:

    - narrow road: sign(offset) is the side (own frame) of its linked lanes
    - wide road: -sign(offset) is the side (own frame) of the k skipped lanes

    For roads driving in the same direction (end to start) the two offsets
    have opposite signs, for roads meeting head on (start-start, end-end)
    they have the same sign.

    The wide road is the one with more lanes on that side, so the k skipped
    lanes are summed on the wide road, at its contact point.

    Parameters
    ----------
    main_road : Road
        the road this calculator belongs to
    neighbor_road : Road
        the road it connects to in the direct junction
    lanesection : int
        the main road's lane section at the contact point (0 or -1)
    neighbor_lanesection : int
        the neighbor's lane section at the contact point (0 or -1)
    offset_key : str
        "pred_direct_junction" or "succ_direct_junction" of the main road
    same_direction : bool
        True if the roads connect end to start
    """

    def __init__(
        self,
        main_road: Road,
        neighbor_road: Road,
        lanesection: int,
        neighbor_lanesection: int,
        offset_key: str,
        same_direction: bool,
    ):
        super().__init__(
            main_road,
            neighbor_road,
            "leftlanes",
            "rightlanes",
            lanesection,
            offset_key,
        )
        self._neighbor_lanesection = neighbor_lanesection
        self._same_direction = same_direction

    @staticmethod
    def _lanes_on_side(road: Road, lanesection: int, side: int) -> list:
        lanes = road.lanes.lanesections[lanesection]
        return lanes.leftlanes if side > 0 else lanes.rightlanes

    def calc_lane_offset_for_neighbor(self):
        """Returns the width of the skipped lanes of the wide road, with the
        sign
        the _ConnectionAdjuster expects.

        The neighbor's reference line lies at d = -sign(offset) * width to the
        left of the main road's reference line (main road's frame). The
        adjusters expect d when the main road connects with its start and -d
        when it connects with its end.
        """
        offset = self._get_offset(
            getattr(self.main_road, self.offset_key), self.neighbor_road.id
        )
        if offset == 0:
            return 0.0
        sign = int(np.sign(offset))
        neighbor_sign = -sign if self._same_direction else sign
        main_skipped = self._lanes_on_side(
            self.main_road, self._lanesection, -sign
        )
        neighbor_skipped = self._lanes_on_side(
            self.neighbor_road, self._neighbor_lanesection, -neighbor_sign
        )
        if len(main_skipped) > len(
            self._lanes_on_side(
                self.neighbor_road, self._neighbor_lanesection, neighbor_sign
            )
        ):
            # main road is the wide road
            lanes, road, lanesection = (
                main_skipped,
                self.main_road,
                self._lanesection,
            )
        else:
            lanes, road, lanesection = (
                neighbor_skipped,
                self.neighbor_road,
                self._neighbor_lanesection,
            )
        s = self._lanesection_local_s(road, lanesection)
        negative = sign > 0 if self._lanesection == 0 else sign < 0
        return self._calc_offset_width(lanes[0 : abs(offset)], s, negative)


class _OffsetCalculatorNormalRoads(_OffsetCalculator):
    """offsets for normal roads (always 0)"""

    def calc_lane_offset_for_neighbor(self):
        """normal road connections can never have an offset"""
        return 0.0


class _ConnectionAdjuster:
    """Class to adjust different types of roads"""

    def __init__(self, main_road: Road, neighbor: Road):
        self.main_road = main_road
        self.neighbor = neighbor
        self.main_from_end = None
        self.neighbor_from_end = None
        self.main_dir_change = None
        self.neighbor_dir_change = None
        self._offset_calc = None
        self._offset_def_sign = 1

    def _contact(self, of_main: bool) -> Contact:
        """Where the main road (or the neighbor) touches the joint"""
        if of_main:
            return Contact(self.main_road, self.main_from_end)
        return Contact(self.neighbor, self.neighbor_from_end)

    def _pose_from(self, target_is_main: bool) -> Pose:
        """The pose the target road gets from the other road, as passed to
        PlanView.set_start_point: when the target touches the joint with its
        end, the point is its end point and the heading points back along
        the road."""
        source = self._contact(not target_is_main)
        dir_change = (
            self.main_dir_change
            if target_is_main
            else self.neighbor_dir_change
        )
        return (
            source.pose()
            .turned(-dir_change)
            .shifted(
                self._offset_def_sign
                * self._offset_calc.calc_lane_offset_for_neighbor()
            )
        )

    def main_pose_from_neighbor(self) -> Pose:
        """The pose the main road gets from its neighbor (see _pose_from)"""
        return self._pose_from(True)

    def neighbor_pose_from_main(self) -> Pose:
        """The pose the neighbor gets from the main road (see _pose_from)"""
        return self._pose_from(False)

    def adjust_main_from_neighbor(self):
        """Adjust the main road based on it's neighbor"""
        pose = self.main_pose_from_neighbor()
        self.main_road.planview.set_start_point(pose.x, pose.y, pose.h)
        self.main_road.planview.adjust_geometries(self.main_from_end)

    def adjust_neighbor(self):
        """Adjust the neighbor road based on the main road"""
        pose = self.neighbor_pose_from_main()
        self.neighbor.planview.set_start_point(pose.x, pose.y, pose.h)
        self.neighbor.planview.adjust_geometries(self.neighbor_from_end)

    # ---- profiles (superelevation and elevation)
    # The roads are placed already, so the lateral offset between them is
    # taken from the geometry instead of from the lane offsets.

    def lateral_offset(self, target_is_main: bool) -> float:
        """The lateral position (t) of the target road's contact point in the
        other road's frame at its contact point.

        Parameters
        ----------
        target_is_main : bool
            True for the main road's contact point seen from the neighbor,
            False for the neighbor's seen from the main road

        Returns
        -------
        float
            t, positive to the left of the other road's reference line
        """
        target = self._contact(target_is_main)
        source = self._contact(not target_is_main)
        source_pose = source.pose()
        target_pose = target.pose()
        along = source_pose.along(target_pose)
        if abs(along) > 1e-3:
            warn(
                f"Road {target.road.id} and road {source.road.id} do not "
                f"touch (the contact points are {along:.3f} m apart along "
                "the road), the profiles may not match."
            )
        return source_pose.lateral(target_pose)

    def _profile_from(self, target_is_main: bool, domain: str) -> Profile:
        source = self._contact(not target_is_main)
        s = source.s
        # +1 when driving on from one road continues along the other's s
        sigma = 1 if self.main_from_end != self.neighbor_from_end else -1
        lateral = source.road.lateralprofile
        if lateral.superelevations:
            sup = lateral.eval_superelevation_at_s(s)
            dsup = lateral.eval_superelevation_derivative_at_s(s)
        else:
            sup = dsup = 0.0
        if domain == "superelevation":
            # the roll angle changes sign with the driving direction, its
            # rate of change along the road does not
            return Profile(sigma * sup, dsup)
        if domain == "elevation":
            # the lanes keep their widths in the plane and the tilted
            # surface is projected along z (as esmini does), so a point t
            # from the reference line is t*tan(superelevation) higher
            t = self.lateral_offset(target_is_main)
            elevation = source.road.elevationprofile
            return Profile(
                elevation.eval_at_s(s) + t * np.tan(sup),
                sigma
                * (
                    elevation.eval_derivative_at_s(s)
                    + t * dsup / np.cos(sup) ** 2
                ),
            )
        raise ValueError(f"No profile for domain {domain}.")

    def main_profile_from_neighbor(self, domain: str) -> Profile:
        """The main road's profile at its contact point, from the neighbor.

        Parameters
        ----------
        domain : str
            "superelevation" or "elevation"

        Returns
        -------
        Profile
            the value and the slope along the main road's s
        """
        return self._profile_from(True, domain)

    def neighbor_profile_from_main(self, domain: str) -> Profile:
        """The neighbor's profile at its contact point, from the main road
        (see main_profile_from_neighbor)"""
        return self._profile_from(False, domain)

    # ---- roadmarks

    def main_roadmarks_from_neighbor(self) -> list[ContinuedLine]:
        """The broken lines of the main road that continue a broken line of
        the neighbor at the joint"""
        return _RoadmarkJoint.between_roads(
            self._contact(True), self._contact(False)
        ).continued_lines()

    def neighbor_roadmarks_from_main(self) -> list[ContinuedLine]:
        """The same as main_roadmarks_from_neighbor, for the neighbor"""
        return _RoadmarkJoint.between_roads(
            self._contact(False), self._contact(True)
        ).continued_lines()


class _AdjustableData:
    """Base class to keep data for an AdjustablePlanview to be able to create
    them,
    Only handles one connection

    Parameters
    ----------
    main_road:Road
        the AdjustablePlanview
    neighbor_road:Road
        another road connected to it
    """

    def __init__(self, main_road: Road, neighbor_road: Road):
        self.main_road = main_road
        self.neighbor_road = neighbor_road
        self._pose = None
        self._left_lanes = None
        self._right_lanes = None
        self._center_roadmark = None

    def _setup(self): ...
    @property
    def pose(self) -> Pose:
        """Where the AdjustablePlanview starts (or ends) at this connection,
        as passed to PlanView.set_start_point"""
        if self._pose is None:
            self._setup()
        return self._pose

    @property
    def left_lanes(self) -> list[float]:
        if self._left_lanes is None:
            self._setup()
        return self._left_lanes

    @property
    def right_lanes(self) -> list[float]:
        if self._right_lanes is None:
            self._setup()
        return self._right_lanes

    @property
    def center_roadmark(self):
        if self._center_roadmark is None:
            self._setup()
        return self._center_roadmark

    def _get_s(self, lane_section) -> float:
        """s-value, relative to the lane section, where the neighbor joins"""
        return _OffsetCalculator._lanesection_local_s(
            self.neighbor_road, lane_section
        )

    def _set_center_roadmark(self, lane_section):
        self._center_roadmark = self.neighbor_road.lanes.lanesections[
            lane_section
        ].centerlane.roadmark[0]


class _SideConnection:
    """One neighbor at one end of a road, as seen from that road.

    The connection itself is a _ConnectionAdjuster. Depending on how it was
    created the road is either its main road or its neighbor (a common
    junction connection is created with the connecting road as main road), so
    road_is_main says which methods give the road's values.

    Parameters
    ----------
    road : Road
        the road the connection is seen from
    neighbor : Road
        the road on the other side of the connection
    adjuster : _ConnectionAdjuster
        the connection between road and neighbor
    road_is_main : bool
        True if road is the main road of adjuster
    """

    def __init__(
        self,
        road: Road,
        neighbor: Road,
        adjuster: _ConnectionAdjuster,
        road_is_main: bool,
    ):
        self.road = road
        self.neighbor = neighbor
        self.adjuster = adjuster
        self.road_is_main = road_is_main

    @property
    def road_from_end(self) -> bool:
        """True if the road touches the connection with its end"""
        if self.road_is_main:
            return self.adjuster.main_from_end
        return self.adjuster.neighbor_from_end

    def neighbor_adjusted(self, domain: str) -> bool:
        return self.neighbor.is_adjusted(domain)

    def pose_for_road(self) -> Pose:
        """The pose of the road at the connection, from the neighbor (see
        _ConnectionAdjuster.main_pose_from_neighbor)"""
        if self.road_is_main:
            return self.adjuster.main_pose_from_neighbor()
        return self.adjuster.neighbor_pose_from_main()

    def profile_for_road(self, domain: str) -> Profile:
        """The road's profile at the connection, from the neighbor (see
        _ConnectionAdjuster.main_profile_from_neighbor)"""
        if self.road_is_main:
            return self.adjuster.main_profile_from_neighbor(domain)
        return self.adjuster.neighbor_profile_from_main(domain)

    def lateral_offset(self) -> float:
        """Lateral position of the road's contact point, in the neighbor's
        frame"""
        return self.adjuster.lateral_offset(target_is_main=self.road_is_main)

    def roadmarks_for_road(self) -> list[ContinuedLine]:
        """The road's broken lines that continue a line of the neighbor"""
        if self.road_is_main:
            return self.adjuster.main_roadmarks_from_neighbor()
        return self.adjuster.neighbor_roadmarks_from_main()


class RoadAdjuster:
    """Base class for adjusting a road and its neighbors

    Parameters
    ----------
    main_road: Road
        the main road to be adjusted
    predecessor: Optional[Road] = None
        the predecessor to the main_road
    successor: Optional[Road] = None
        the successor to the main_road
    """

    def __init__(
        self,
        main_road: Road,
        predecessor: Optional[Road] = None,
        successor: Optional[Road] = None,
    ):
        self.main_road = main_road
        self.predecessor = predecessor
        self.successor = successor

    def adjust_roads(self) -> int:
        """Adjusts the main, predecessor and successor if able

        Returns
        -------
        int
            the number of roads adjusted
        """
        ...

    @staticmethod
    def _first_placed(candidates: list, domain: str = "planview"):
        """The first candidate whose neighbor is adjusted in domain, None if
        there is none. A candidate has a neighbor_road or neighbor attribute.
        """
        for candidate in candidates:
            neighbor = getattr(candidate, "neighbor_road", None) or getattr(
                candidate, "neighbor"
            )
            if neighbor.is_adjusted(domain):
                return candidate
        return None


class AdjustableRoadAdjuster(RoadAdjuster):
    """Can adjust a road with an Adjustable Planview

    Each side has one or more candidates. A road link gives one candidate; a
    junction gives one per road reached through it (the roads of a direct
    junction, the connecting roads of a common junction). The road is created
    from the first placed candidate on each side, so the choice is made when
    the adjuster runs.

    Parameters
    ----------
    main_road: Road
        the road with the AdjustablePlanview
    predecessor_candidates : list[_AdjustableData]
        where the start of the road can come from
    successor_candidates : list[_AdjustableData]
        where the end of the road can come from

    Attributes
    ----------
    predecessor_data, successor_data : _AdjustableData
        the candidate used (the first one until the road is created)
    """

    def __init__(
        self,
        main_road: Road,
        predecessor_candidates: list[_AdjustableData],
        successor_candidates: list[_AdjustableData],
    ):
        super().__init__(
            main_road,
            predecessor_candidates[0].neighbor_road,
            successor_candidates[0].neighbor_road,
        )
        self.predecessor_candidates = predecessor_candidates
        self.successor_candidates = successor_candidates
        self.predecessor_data = predecessor_candidates[0]
        self.successor_data = successor_candidates[0]

    def adjust_roads(self) -> int:
        if self.main_road.is_adjusted("planview"):
            return 0
        predecessor_data = self._first_placed(self.predecessor_candidates)
        successor_data = self._first_placed(self.successor_candidates)
        if predecessor_data is None or successor_data is None:
            return 0
        self.predecessor_data = predecessor_data
        self.successor_data = successor_data
        self.predecessor = predecessor_data.neighbor_road
        self.successor = successor_data.neighbor_road
        start = self.predecessor_data.pose
        end = self.successor_data.pose
        clothoids = pcloth.SolveG2(
            start.x,
            start.y,
            start.h,
            1 / 1000000000,
            end.x,
            end.y,
            end.h,
            1 / 1000000000,
        )
        pv = PlanView(start.x, start.y, start.h)

        [
            pv.add_geometry(Spiral(x.KappaStart, x.KappaEnd, length=x.length))
            for x in clothoids
        ]
        pv.adjust_geometries()

        if (
            self.main_road.planview.right_lane_defs is None
            and self.main_road.planview.left_lane_defs is None
        ):
            if self.main_road.planview.center_road_mark is None:
                center_road_mark = self.predecessor_data.center_roadmark
            else:
                center_road_mark = self.main_road.planview.center_road_mark
            lanes = create_lanes_merge_split(
                [
                    LaneDef(
                        0,
                        pv.get_total_length(),
                        len(self.predecessor_data.right_lanes),
                        len(self.successor_data.right_lanes),
                        None,
                        self.predecessor_data.right_lanes,
                        self.successor_data.right_lanes,
                    )
                ],
                [
                    LaneDef(
                        0,
                        pv.get_total_length(),
                        len(self.predecessor_data.left_lanes),
                        len(self.successor_data.left_lanes),
                        None,
                        self.predecessor_data.left_lanes,
                        self.successor_data.left_lanes,
                    )
                ],
                pv.get_total_length(),
                center_road_mark,
                None,
                lane_width_end=None,
            )
        else:
            lanes = create_lanes_merge_split(
                self.main_road.planview.right_lane_defs,
                self.main_road.planview.left_lane_defs,
                pv.get_total_length(),
                self.main_road.planview.center_road_mark,
                self.main_road.planview.lane_width,
                lane_width_end=self.main_road.planview.lane_width_end,
            )
        self.main_road.planview = pv
        self.main_road.lanes = lanes
        return 1


class SimpleRoadAdjuster(RoadAdjuster):
    """class for different classes that can adjust an attribute based on its
    neighbors
    Can adjust roads and connecting roads based on _ConnectionAdjusters

    Parameters
    ----------
    domain:str
        what domain to adjust (planview, elevation and so on)
    main_road:Road
        the main road for this adjuster
    predecessor:Optional[Road]
        the predecessor road
    successor:Optional[Road]
        the successor road
    predecessor_adjuster : Optional[_ConnectionAdjuster]
        the adjuster for the predecessor/main connection
    successor_adjuster : Optional[_ConnectionAdjuster]
        the adjuster for the successor/main connection
    """

    def __init__(
        self,
        domain: str,
        main_road: Road,
        predecessor: Optional[Road] = None,
        successor: Optional[Road] = None,
        predecessor_adjuster: Optional[_ConnectionAdjuster] = None,
        successor_adjuster: Optional[_ConnectionAdjuster] = None,
    ):
        super().__init__(main_road, predecessor, successor)
        self.domain = domain
        self.successor_adjuster = None
        self.predecessor_adjuster = None
        if predecessor_adjuster:
            self.predecessor_adjuster = predecessor_adjuster(
                self.main_road, self.predecessor
            )
        if successor_adjuster:
            self.successor_adjuster = successor_adjuster(
                self.main_road, self.successor
            )

    def adjust_roads(self) -> int:
        """adjust a road and it's neighbors if possible

        Returns
        -------
        int
            the number of roads that were adjusted
        """
        ret_num = 0
        ret_num += self._adjust_with_predecessor()
        ret_num += self._adjust_with_successor()
        return ret_num

    @staticmethod
    def _usable(
        neighbor: Optional[Road], adjuster: Optional[_ConnectionAdjuster]
    ) -> bool:
        """A connection can be used if there is a neighbor and an adjuster for
        it.
        AdjustablePlanview neighbors are skipped, they are created by their own
        AdjustableRoadAdjuster once both their neighbors are adjusted."""
        return (
            neighbor is not None
            and adjuster is not None
            and not isinstance(neighbor.planview, AdjustablePlanview)
        )

    def _adjust_with_predecessor(self):
        """Adjust the main road from the first adjusted neighbor (predecessor
        first)
        """
        if self.main_road.is_adjusted(self.domain):
            return 0
        for neighbor, adjuster in (
            (self.predecessor, self.predecessor_adjuster),
            (self.successor, self.successor_adjuster),
        ):
            if self._usable(neighbor, adjuster) and neighbor.is_adjusted(
                self.domain
            ):
                adjuster.adjust_main_from_neighbor()
                return 1
        return 0

    def _adjust_with_successor(self):
        """Adjust the neighbors that are not adjusted yet from the main road"""
        ret_num = 0
        if not self.main_road.is_adjusted(self.domain):
            return ret_num
        for neighbor, adjuster in (
            (self.predecessor, self.predecessor_adjuster),
            (self.successor, self.successor_adjuster),
        ):
            if self._usable(neighbor, adjuster) and not neighbor.is_adjusted(
                self.domain
            ):
                adjuster.adjust_neighbor()
                ret_num += 1
        return ret_num


class ElevationRoadAdjuster(RoadAdjuster):
    """Creates the superelevation or elevation profile of a road from its
    adjusted neighbors.

    Unlike SimpleRoadAdjuster it only adjusts its own road (it pulls), and it
    uses every neighbor of the road: a road link, the roads of a direct
    junction and the connecting roads of a common junction. With an adjusted
    neighbor on both sides the profile is a cubic matching value and slope at
    both ends; with one side it continues that side (a line for elevation, a
    constant for superelevation).

    Which road to adjust next matters (the network can have loops), so the
    driver asks priority() and adjusts the best road first, see
    adjust_by_priority.

    Parameters
    ----------
    domain : str
        "superelevation" or "elevation"
    main_road : Road
        the road to create the profile for
    predecessor_connections : list[_SideConnection]
        the neighbors at the start of main_road
    successor_connections : list[_SideConnection]
        the neighbors at the end of main_road
    """

    def __init__(
        self,
        domain: str,
        main_road: Road,
        predecessor_connections: list[_SideConnection],
        successor_connections: list[_SideConnection],
    ):
        super().__init__(
            main_road,
            (
                predecessor_connections[0].neighbor
                if predecessor_connections
                else None
            ),
            (
                successor_connections[0].neighbor
                if successor_connections
                else None
            ),
        )
        if domain not in PROFILE_DOMAINS:
            raise ValueError(
                f"domain must be one of {PROFILE_DOMAINS}, not {domain}."
            )
        self.domain = domain
        self.predecessor_connections = predecessor_connections
        self.successor_connections = successor_connections

    def _placed_neighbor(self, at_end: bool) -> Optional[_SideConnection]:
        """The first adjusted neighbor at one end, None if there is none"""
        return self._first_placed(
            (
                self.successor_connections
                if at_end
                else self.predecessor_connections
            ),
            self.domain,
        )

    def priority(self) -> Optional[int]:
        """How urgent adjusting this road is, lower first; None if it is
        adjusted already or has no adjusted neighbor.

        1. normal road, adjusted neighbors on both sides (closes a loop)
        2. normal road, one side
        3. connecting road, both sides (fitted between its incoming roads)
        4. connecting road, one side (only to cross a junction)

        A road made from one side never has an adjusted neighbor on its other
        side (it would have been 1 or 3), so profiles only fail to match where
        one side has several adjusted neighbors.
        """
        if self.main_road.is_adjusted(self.domain):
            return None
        pre = self._placed_neighbor(at_end=False)
        suc = self._placed_neighbor(at_end=True)
        if pre is None and suc is None:
            return None
        both = pre is not None and suc is not None
        if self.main_road.road_type == -1:
            return 1 if both else 2
        return 3 if both else 4

    def adjust_roads(self) -> int:
        """Create the profile of the main road if possible

        Returns
        -------
        int
            1 if the main road was adjusted, else 0
        """
        if self.priority() is None:
            return 0
        pre = self._placed_neighbor(at_end=False)
        suc = self._placed_neighbor(at_end=True)
        length = self.main_road.planview.get_total_length()
        if pre is not None and suc is not None:
            start = pre.profile_for_road(self.domain)
            end = suc.profile_for_road(self.domain)
            a, b, c, d = np.linalg.solve(
                np.array(
                    [
                        [1, 0, 0, 0],
                        [0, 1, 0, 0],
                        [1, length, length**2, length**3],
                        [0, 1, 2 * length, 3 * length**2],
                    ]
                ),
                np.array([start.value, start.slope, end.value, end.slope]),
            )
        else:
            if self.main_road.road_type != -1:
                warn(
                    f"The {self.domain} of connecting road "
                    f"{self.main_road.id} is only based on one of its "
                    "neighbors; consider setting the elevation of the "
                    "junction roads."
                )
            at_end = suc is not None
            profile = (suc or pre).profile_for_road(self.domain)
            c = d = 0.0
            if self.domain == "superelevation":
                a, b = profile.value, 0.0
            else:
                b = profile.slope
                a = profile.value - b * length if at_end else profile.value
        if self.domain == "superelevation":
            self.main_road.add_superelevation(0, a, b, c, d)
        else:
            self.main_road.add_elevation(0, a, b, c, d)
        return 1

    def _own_profile(self, at_end: bool) -> Profile:
        s = Contact(self.main_road, at_end).s
        if self.domain == "superelevation":
            lateral = self.main_road.lateralprofile
            return Profile(
                lateral.eval_superelevation_at_s(s),
                lateral.eval_superelevation_derivative_at_s(s),
            )
        elevation = self.main_road.elevationprofile
        return Profile(
            elevation.eval_at_s(s), elevation.eval_derivative_at_s(s)
        )

    def check(self, tolerance: float = 1e-6) -> list[str]:
        """Where the profile of the main road does not match an adjusted
        neighbor (the value, and for elevation also the slope)

        Returns
        -------
        list[str]
            one message per mismatch, empty if everything matches
        """
        if not self.main_road.is_adjusted(self.domain):
            return []
        problems = []
        for at_end, connections in (
            (False, self.predecessor_connections),
            (True, self.successor_connections),
        ):
            own = self._own_profile(at_end)
            for connection in connections:
                if not connection.neighbor_adjusted(self.domain):
                    continue
                other = connection.profile_for_road(self.domain)
                differences = {"value": own.value - other.value}
                if self.domain == "elevation":
                    differences["slope"] = own.slope - other.slope
                for name, difference in differences.items():
                    if abs(difference) > tolerance:
                        problems.append(
                            f"The {self.domain} of road {self.main_road.id} "
                            f"does not match road {connection.neighbor.id} "
                            f"at its {'end' if at_end else 'start'} "
                            f"({name} differs by {difference:.4g})."
                        )
        return problems


class RoadmarkRoadAdjuster(RoadAdjuster):
    """Adjusts the broken roadmarks of one road from its adjusted neighbors.

    A broken line has one free parameter, where its pattern starts, so a road
    can only continue its neighbors at one end. It continues the side with
    an adjusted normal road if there is one (the predecessor side first);
    the lines at the other end only match if the lengths happen to fit. A
    road network without loops is adjusted from one side everywhere; in a
    loop the last road closes it, and check() reports where it does not
    match.

    Parameters
    ----------
    main_road : Road
        the road to adjust
    predecessor_connections : list[_SideConnection]
        every neighbor at the start of main_road
    successor_connections : list[_SideConnection]
        every neighbor at the end of main_road
    """

    domain = "roadmarks"

    def __init__(
        self,
        main_road: Road,
        predecessor_connections: list[_SideConnection],
        successor_connections: list[_SideConnection],
    ):
        super().__init__(
            main_road,
            (
                predecessor_connections[0].neighbor
                if predecessor_connections
                else None
            ),
            (
                successor_connections[0].neighbor
                if successor_connections
                else None
            ),
        )
        self.predecessor_connections = predecessor_connections
        self.successor_connections = successor_connections

    def _adjusted_connections(self) -> list[_SideConnection]:
        """Every neighbor (at either end) whose roadmarks are adjusted"""
        return [
            connection
            for connection in (
                self.predecessor_connections + self.successor_connections
            )
            if connection.neighbor_adjusted(self.domain)
        ]

    def priority(self) -> Optional[int]:
        """How urgent adjusting this road is, lower first; None if it is
        adjusted already or has no adjusted neighbor.

        1. normal road next to an adjusted normal road
        2. connecting road (common junction)
        3. normal road only next to adjusted connecting roads (to cross a
           junction)

        So patterns break inside junctions rather than along roads.
        """
        if self.main_road.is_adjusted(self.domain):
            return None
        adjusted = self._adjusted_connections()
        if not adjusted:
            return None
        if self.main_road.road_type != -1:
            return 2
        if any(c.neighbor.road_type == -1 for c in adjusted):
            return 1
        return 3

    def adjust_roads(self) -> int:
        """Continue the roadmarks from one end of the main road

        Returns
        -------
        int
            the number of roads that were adjusted
        """
        if self.main_road.is_adjusted(self.domain):
            return 0
        adjusted = self._adjusted_connections()
        if not adjusted:
            return 0
        # continue from the side of an adjusted normal road if there is one
        normal = [c for c in adjusted if c.neighbor.road_type == -1]
        at_end = (normal or adjusted)[0].road_from_end
        # every adjusted neighbor at that end can give lines, normal roads
        # first (the first one wins for each line)
        at_that_end = [c for c in adjusted if c.road_from_end == at_end]
        at_that_end.sort(key=lambda c: c.neighbor.road_type != -1)
        continued = [
            line
            for connection in at_that_end
            for line in connection.roadmarks_for_road()
        ]
        self.adjust_lanes(
            self.main_road.lanes,
            self.main_road.planview.get_total_length(),
            at_end,
            continued,
        )
        return 1

    def seed(self) -> int:
        """Start the roadmarks of the main road without a neighbor: every
        broken line starts with a line at the start of the road

        Returns
        -------
        int
            the number of roads that were adjusted
        """
        if self.main_road.is_adjusted(self.domain):
            return 0
        self.adjust_lanes(
            self.main_road.lanes, self.main_road.planview.get_total_length()
        )
        return 1

    def check(self, tolerance: float = 1e-6) -> list[str]:
        """Where a broken line of the main road does not continue a line of
        an adjusted neighbor with the same pattern

        Returns
        -------
        list[str]
            one message per neighbor, empty if everything matches
        """
        if not self.main_road.is_adjusted(self.domain):
            return []
        problems = []
        for connection in self._adjusted_connections():
            at_end = connection.road_from_end
            worst = 0.0
            for continued in connection.roadmarks_for_road():
                line = continued.line
                own_value = line._remainder if at_end else line.soffset
                worst = max(
                    worst,
                    _RoadmarkJoint.pattern_shift(
                        line, own_value, continued.value
                    ),
                )
            if worst > tolerance:
                problems.append(
                    f"The broken roadmarks of road {self.main_road.id} do "
                    f"not continue those of road {connection.neighbor.id} "
                    f"at its {'end' if at_end else 'start'} (shifted up to "
                    f"{worst:.3g} m): the roads form a loop, and roadmarks "
                    "can only be continued from one end of a road."
                )
        return problems

    @staticmethod
    def _add_partial_marks(roadmark: RoadMark) -> None:
        """Where a line starts or ends inside a mark, the part of the mark
        that the repeated pattern does not draw is added as an
        ExplicitRoadLine, and a negative soffset is moved one period
        forward."""
        for line in roadmark._line:
            if line.soffset < 0:
                roadmark.add_explicit_road_line(
                    ExplicitRoadLine(
                        line.width,
                        line.length + line.soffset,
                        line.toffset,
                        0,
                        line.rule,
                    )
                )
                line.shift_soffset()
            elif line.soffset > line.space:
                roadmark.add_explicit_road_line(
                    ExplicitRoadLine(
                        line.width,
                        line.soffset - line.space,
                        line.toffset,
                        0,
                        line.rule,
                    )
                )

    @staticmethod
    def _lanesection_length(
        lanes: Lanes, index: int, road_length: float
    ) -> float:
        """The length of a lane section"""
        end = (
            lanes.lanesections[index + 1].s
            if index + 1 < len(lanes.lanesections)
            else road_length
        )
        return end - lanes.lanesections[index].s

    @staticmethod
    def adjust_lanes(
        lanes: Lanes,
        road_length: float,
        from_end: bool = False,
        continued: Optional[list[ContinuedLine]] = None,
    ) -> None:
        """Adjust the broken roadmarks of all lane sections of a road,
        starting at one end.

        The lines of the first lane section continue the lines given in
        continued; in the next lane sections a line continues the line of the
        lane section before it on the same boundary (see _RoadmarkJoint).
        Other lines start with a mark at the end they are adjusted from.

        Parameters
        ----------
        lanes : Lanes
            the lanes of the road
        road_length : float
            the length of the road
        from_end : bool
            adjust from the end of the road instead of from the start.
            Default is False.
        continued : list[ContinuedLine], optional
            lines of the lane section at that end that continue a line of a
            neighbor; if a line is given more than once, the first one is
            used. Default is None (no neighbor).
        """
        lanes.roadmarks_adjusted = True
        indices = list(range(len(lanes.lanesections)))
        if from_end:
            indices.reverse()
        previous = None
        for index in indices:
            length = RoadmarkRoadAdjuster._lanesection_length(
                lanes, index, road_length
            )
            if previous is not None:
                s = lanes.lanesections[index].s + (length if from_end else 0)
                continued = _RoadmarkJoint.between_lanesections(
                    lanes, index, previous, s
                ).continued_lines()
            # the value each line continues, by line (RoadLine compares by
            # value, so the dict is keyed by identity)
            values = {}
            for line in reversed(continued or []):
                values[id(line.line)] = line.value
            lanesection = lanes.lanesections[index]
            for lane in (
                [lanesection.centerlane]
                + lanesection.leftlanes
                + lanesection.rightlanes
            ):
                lines = _RoadmarkJoint.broken_lines(lane)
                for line in lines:
                    value = values.get(id(line))
                    offset = (
                        0
                        if value is None
                        else _RoadmarkJoint.continued_offset(line, value)
                    )
                    if from_end:
                        line.adjust_soffset(length, remainder=offset)
                    else:
                        line.adjust_remainder(length, soffset=offset)
                if lines:
                    RoadmarkRoadAdjuster._add_partial_marks(lane.roadmark[0])
            previous = index


def adjust_by_priority(adjusters: list[RoadAdjuster]) -> int:
    """Adjust one road at a time, the one with the best (lowest) priority
    first, ties in list order. Warns about what does not match a neighbor
    (check()).

    Parameters
    ----------
    adjusters : list[RoadAdjuster]
        one adjuster per road, with priority(), adjust_roads() and check()
        (ElevationRoadAdjuster, RoadmarkRoadAdjuster)

    Returns
    -------
    int
        the number of roads adjusted
    """
    adjusted = 0
    while True:
        best = None
        best_priority = None
        for adjuster in adjusters:
            priority = adjuster.priority()
            if priority is not None and (
                best_priority is None or priority < best_priority
            ):
                best, best_priority = adjuster, priority
                if priority == 1:
                    break
        if best is None:
            return adjusted
        adjusted += best.adjust_roads()
        for problem in best.check():
            warn(problem)


class PrePreDirectAdjuster(_ConnectionAdjuster):
    def __init__(self, main_road: Road, neighbor: Road):
        super().__init__(main_road, neighbor)
        self.main_from_end = False
        self.neighbor_from_end = False
        self.main_dir_change = np.pi
        self.neighbor_dir_change = np.pi
        self._offset_calc = _OffsetCalculatorDirectJunciton(
            main_road,
            neighbor,
            0,
            0,
            "pred_direct_junction",
            same_direction=False,
        )
        self._offset_def_sign = -1


class SucPreDirectAdjuster(_ConnectionAdjuster):
    def __init__(self, main_road: Road, neighbor: Road):
        super().__init__(main_road, neighbor)
        self.main_from_end = False
        self.neighbor_from_end = True
        self.main_dir_change = 0
        self.neighbor_dir_change = np.pi
        self._offset_calc = _OffsetCalculatorDirectJunciton(
            main_road,
            neighbor,
            0,
            -1,
            "pred_direct_junction",
            same_direction=True,
        )
        self._offset_def_sign = -1


class SucSucDirectAdjuster(_ConnectionAdjuster):
    def __init__(self, main_road: Road, neighbor: Road):
        super().__init__(main_road, neighbor)
        self.main_from_end = True
        self.neighbor_from_end = True
        self.main_dir_change = 0
        self.neighbor_dir_change = 0
        self._offset_calc = _OffsetCalculatorDirectJunciton(
            main_road,
            neighbor,
            -1,
            -1,
            "succ_direct_junction",
            same_direction=False,
        )
        self._offset_def_sign = -1


class PreSucDirectAdjuster(_ConnectionAdjuster):
    def __init__(self, main_road: Road, neighbor: Road):
        super().__init__(main_road, neighbor)
        self.main_from_end = True
        self.neighbor_from_end = False
        self.main_dir_change = np.pi
        self.neighbor_dir_change = 0
        self._offset_calc = _OffsetCalculatorDirectJunciton(
            main_road,
            neighbor,
            -1,
            0,
            "succ_direct_junction",
            same_direction=True,
        )
        self._offset_def_sign = -1


class RoadSucAsSucAdjuster(_ConnectionAdjuster):
    def __init__(self, main_road: Road, neighbor: Road):
        super().__init__(main_road, neighbor)
        self.main_from_end = True
        self.neighbor_from_end = True
        self.main_dir_change = 0
        self.neighbor_dir_change = 0
        if self.main_road.road_type != -1:
            self._offset_calc = _OffsetCalculatorCommonJunciton(
                main_road,
                neighbor,
                "leftlanes",
                "rightlanes",
                -1,
                "lane_offset_suc",
            )
        else:
            self._offset_calc = _OffsetCalculatorNormalRoads(
                main_road,
                neighbor,
                "leftlanes",
                "rightlanes",
                -1,
                "lane_offset_suc",
            )
        self._offset_def_sign = -1


class RoadSucAsPreAdjuster(_ConnectionAdjuster):
    def __init__(self, main_road: Road, neighbor: Road):
        super().__init__(main_road, neighbor)
        self.main_from_end = True
        self.neighbor_from_end = False
        self.main_dir_change = np.pi
        self.neighbor_dir_change = 0
        if main_road.road_type == -1:
            self._offset_calc = _OffsetCalculatorNormalRoads(
                main_road,
                neighbor,
                "rightlanes",
                "leftlanes",
                -1,
                "lane_offset_pred",
            )
        else:
            self._offset_calc = _OffsetCalculatorCommonJunciton(
                main_road,
                neighbor,
                "rightlanes",
                "leftlanes",
                0,
                "lane_offset_suc",
            )
        self._offset_def_sign = -1


class RoadPreAsPreAdjuster(_ConnectionAdjuster):
    def __init__(self, main_road: Road, neighbor: Road):
        super().__init__(main_road, neighbor)
        self.main_from_end = False
        self.neighbor_from_end = False
        self.main_dir_change = np.pi
        self.neighbor_dir_change = np.pi
        if self.main_road.road_type != -1:
            self._offset_calc = _OffsetCalculatorCommonJunciton(
                main_road,
                neighbor,
                "leftlanes",
                "rightlanes",
                0,
                "lane_offset_pred",
            )
        else:
            self._offset_calc = _OffsetCalculatorNormalRoads(
                main_road,
                neighbor,
                "leftlanes",
                "rightlanes",
                0,
                "lane_offset_pred",
            )
        self._offset_def_sign = 1


class RoadPreAsSucAdjuster(_ConnectionAdjuster):
    def __init__(self, main_road: Road, neighbor: Road):
        super().__init__(main_road, neighbor)
        self.main_from_end = False
        self.neighbor_from_end = True
        self.main_dir_change = 0
        self.neighbor_dir_change = np.pi
        if main_road.road_type == -1:
            self._offset_calc = _OffsetCalculatorNormalRoads(
                main_road,
                neighbor,
                "rightlanes",
                "leftlanes",
                0,
                "lane_offset_suc",
            )
        else:
            self._offset_calc = _OffsetCalculatorCommonJunciton(
                main_road,
                neighbor,
                "rightlanes",
                "leftlanes",
                -1,
                "lane_offset_pred",
            )
        self._offset_def_sign = 1


class AdjustablePreAsSucData(_AdjustableData):
    def _setup(self):
        self._pose = Pose.of(self.neighbor_road, at_end=True)
        start_lane_section = -1
        self._left_lanes = [
            ll.get_width(self._get_s(start_lane_section))
            for ll in self.neighbor_road.lanes.lanesections[
                start_lane_section
            ].leftlanes
        ]
        self._right_lanes = [
            rl.get_width(self._get_s(start_lane_section))
            for rl in self.neighbor_road.lanes.lanesections[
                start_lane_section
            ].rightlanes
        ]
        self._set_center_roadmark(start_lane_section)


class AdjustablePreAsPreData(_AdjustableData):
    def _setup(self):
        pose = Pose.of(self.neighbor_road, at_end=False)
        self._pose = Pose(pose.x, pose.y, pose.h - np.pi)
        start_lane_section = 0

        self._right_lanes = [
            ll.get_width(self._get_s(start_lane_section))
            for ll in self.neighbor_road.lanes.lanesections[
                start_lane_section
            ].leftlanes
        ]
        self._left_lanes = [
            rl.get_width(self._get_s(start_lane_section))
            for rl in self.neighbor_road.lanes.lanesections[
                start_lane_section
            ].rightlanes
        ]
        self._set_center_roadmark(start_lane_section)


class AdjustableSucAsSucData(_AdjustableData):
    def _setup(self):
        pose = Pose.of(self.neighbor_road, at_end=True)
        self._pose = Pose(pose.x, pose.y, pose.h - np.pi)
        end_lane_section = -1

        self._right_lanes = [
            ll.get_width(self._get_s(end_lane_section))
            for ll in self.neighbor_road.lanes.lanesections[
                end_lane_section
            ].leftlanes
        ]
        self._left_lanes = [
            rl.get_width(self._get_s(end_lane_section))
            for rl in self.neighbor_road.lanes.lanesections[
                end_lane_section
            ].rightlanes
        ]
        self._set_center_roadmark(end_lane_section)


class AdjustableSucAsPreData(_AdjustableData):
    def _setup(self):
        self._pose = Pose.of(self.neighbor_road, at_end=False)
        end_lane_section = 0

        self._left_lanes = [
            ll.get_width(self._get_s(end_lane_section))
            for ll in self.neighbor_road.lanes.lanesections[
                end_lane_section
            ].leftlanes
        ]
        self._right_lanes = [
            rl.get_width(self._get_s(end_lane_section))
            for rl in self.neighbor_road.lanes.lanesections[
                end_lane_section
            ].rightlanes
        ]
        self._set_center_roadmark(end_lane_section)


class AdjustableJunctionData(_AdjustableData):
    """Where an AdjustablePlanview starts or ends when it is reached through a
    junction.

    The pose comes from the _ConnectionAdjuster that would place a normal
    road there, so junction lane offsets are handled exactly as for normal
    roads:

    - direct junction: the AdjustablePlanview is the main road of a direct
      adjuster (e.g. PreSucDirectAdjuster), the pose is
      main_pose_from_neighbor;
    - common junction: the connecting road is the main road of a road adjuster
      (e.g. RoadPreAsPreAdjuster), the pose is neighbor_pose_from_main.

    Lanes can not be taken from a neighbor through a junction, so this class
    has no lane widths; the factory requires lane definitions on the road.

    Parameters
    ----------
    connection : _SideConnection
        the connection between the AdjustablePlanview road and the road
        reached through the junction
    at_end : bool
        True if the AdjustablePlanview connects with its end
    """

    def __init__(self, connection: _SideConnection, at_end: bool):
        super().__init__(connection.road, connection.neighbor)
        self._connection = connection
        self._at_end = at_end

    def _setup(self):
        pose = self._connection.pose_for_road()
        from_end = self._connection.road_from_end
        if from_end != self._at_end:
            raise UndefinedRoadNetwork(
                f"Road {self.main_road.id} (AdjustablePlanview) and road "
                f"{self.neighbor_road.id} are not linked consistently through "
                "their junction."
            )
        if from_end:
            # set_start_point convention: the heading points back along the
            # road
            pose = pose.turned(np.pi)
        self._pose = pose
        self._left_lanes = []
        self._right_lanes = []


class BaseAdjusterFactory:
    """Knows how one road is connected to its neighbors, and creates the
    adjusters for that road: one method per thing to adjust.

    - create_road_adjusters: place the road (its geometry)
    - create_superelevation_adjusters: its superelevation profile
    - create_elevation_adjusters: its elevation profile
    - create_roadmark_adjusters: its broken roadmarks

    Parameters
    ----------
    main : Road
        the road the adjusters are created for
    pre : Optional[Road]
        the predecessor, if it is linked with ElementType.road (or, when
        the factory is created by hand, a road of a direct junction)
    suc : Optional[Road]
        the successor, the same way as pre
    pre_junction_neighbors : Optional[list[Road]]
        the roads reached through the junction at the start of main: the
        roads of a direct junction and the connecting roads of a common
        junction
    suc_junction_neighbors : Optional[list[Road]]
        the same for the junction at the end of main
    """

    def __init__(
        self,
        main: Road,
        pre: Optional[Road] = None,
        suc: Optional[Road] = None,
        pre_junction_neighbors: Optional[list[Road]] = None,
        suc_junction_neighbors: Optional[list[Road]] = None,
    ):
        self.main = main
        self.pre = pre
        self.suc = suc
        self.pre_junction_neighbors = pre_junction_neighbors or []
        self.suc_junction_neighbors = suc_junction_neighbors or []

    def create_road_adjusters(self) -> list[RoadAdjuster]:
        """The adjusters that place main (planview).

        An AdjustablePlanview gets one adjuster that creates it from its
        neighbors. Other roads get one adjuster for their road links (or,
        for a connecting road, its incoming roads) and one per road of a
        direct junction, since an adjuster has at most one neighbor on each
        side.
        """
        if isinstance(self.main.planview, AdjustablePlanview):
            return [self._create_for_adjustable_planview()]
        adjusters = []
        if self.pre or self.suc:
            if self.main.road_type != -1:
                adjusters.append(self._create_for_connecting_road())
            else:
                adjusters.append(
                    SimpleRoadAdjuster(
                        "planview",
                        self.main,
                        self.pre,
                        self.suc,
                        self._pre_adjuster_class(self.pre),
                        self._suc_adjuster_class(self.suc),
                    )
                )
        for neighbor in self._direct_junction_neighbors(at_end=False):
            adjusters.append(
                SimpleRoadAdjuster(
                    "planview",
                    self.main,
                    predecessor=neighbor,
                    predecessor_adjuster=self._pre_adjuster_class(neighbor),
                )
            )
        for neighbor in self._direct_junction_neighbors(at_end=True):
            adjusters.append(
                SimpleRoadAdjuster(
                    "planview",
                    self.main,
                    successor=neighbor,
                    successor_adjuster=self._suc_adjuster_class(neighbor),
                )
            )
        return adjusters

    def create_superelevation_adjusters(self) -> list[RoadAdjuster]:
        """The adjuster for the superelevation of main"""
        return [self._create_profile_adjuster("superelevation")]

    def create_elevation_adjusters(self) -> list[RoadAdjuster]:
        """The adjuster for the elevation of main"""
        return [self._create_profile_adjuster("elevation")]

    def create_roadmark_adjusters(self) -> list[RoadAdjuster]:
        """The adjuster for the broken roadmarks of main, with every
        neighbor (like the profiles)"""
        return [
            RoadmarkRoadAdjuster(
                self.main,
                self._side_connections(at_end=False),
                self._side_connections(at_end=True),
            )
        ]

    def _create_profile_adjuster(self, domain: str) -> ElevationRoadAdjuster:
        """A profile needs every neighbor of the road: road links, direct
        junction roads and common junction connecting roads."""
        return ElevationRoadAdjuster(
            domain,
            self.main,
            self._side_connections(at_end=False),
            self._side_connections(at_end=True),
        )

    def _direct_junction_neighbors(self, at_end: bool) -> list[Road]:
        """The junction neighbors at one end of main that are in a direct
        junction with it (pre/suc is left out, it has its own adjuster)"""
        direct = (
            self.main.succ_direct_junction
            if at_end
            else self.main.pred_direct_junction
        )
        linked = self.suc if at_end else self.pre
        neighbors = (
            self.suc_junction_neighbors
            if at_end
            else self.pre_junction_neighbors
        )
        return [
            neighbor
            for neighbor in neighbors
            if neighbor is not linked and self._has_road(direct, neighbor.id)
        ]

    def _create_for_adjustable_planview(self) -> RoadAdjuster:
        pre_candidates = self._adjustable_candidates(at_end=False)
        suc_candidates = self._adjustable_candidates(at_end=True)
        junction_links = [
            link
            for link in (self.main.predecessor, self.main.successor)
            if link.element_type == ElementType.junction
        ]
        if (
            junction_links
            and self.main.planview.left_lane_defs is None
            and self.main.planview.right_lane_defs is None
        ):
            raise UndefinedRoadNetwork(
                f"Road {self.main.id} (AdjustablePlanview) connects to a "
                "junction, so its lanes can not be taken from its neighbors; "
                "define its lanes."
            )
        return AdjustableRoadAdjuster(
            self.main, pre_candidates, suc_candidates
        )

    def _adjustable_candidates(self, at_end: bool) -> list[_AdjustableData]:
        """The candidates for one end of an AdjustablePlanview road"""
        side = "successor" if at_end else "predecessor"
        link = getattr(self.main, side)
        if link is None:
            raise UndefinedRoadNetwork(
                "An AdjustablePlanview needs both a predecessor and a "
                f"successor (road {self.main.id})."
            )
        if link.element_type == ElementType.junction:
            candidates = [
                AdjustableJunctionData(connection, at_end)
                for connection in self._side_connections(at_end)
            ]
            if not candidates:
                raise UndefinedRoadNetwork(
                    f"Road {self.main.id} (AdjustablePlanview) has no road "
                    f"connected to it through junction {link.element_id}."
                )
            return candidates

        neighbor = self.suc if at_end else self.pre
        if neighbor is None:
            raise UndefinedRoadNetwork(
                "An AdjustablePlanview needs both a predecessor and a "
                f"successor road (road {self.main.id})."
            )
        if self._check_road_link(neighbor, at_end):
            data = AdjustableSucAsSucData if at_end else AdjustablePreAsSucData
        else:
            data = AdjustableSucAsPreData if at_end else AdjustablePreAsPreData
        return [data(self.main, neighbor)]

    def _side_connections(self, at_end: bool) -> list[_SideConnection]:
        """All neighbors at one end of main, as _SideConnections: the road
        of a road link, or every road reached through a junction (the roads
        of a direct junction, the connecting roads of a common junction).

        A missing link, or a link to a road outside the network, gives no
        connection.
        """
        link = self.main.successor if at_end else self.main.predecessor
        if link is None:
            return []
        if link.element_type == ElementType.junction:
            neighbors = (
                self.suc_junction_neighbors
                if at_end
                else self.pre_junction_neighbors
            )
            return [
                self._junction_connection(neighbor, at_end, link.element_id)
                for neighbor in neighbors
            ]
        neighbor = self.suc if at_end else self.pre
        if neighbor is None:
            return []
        if at_end:
            cls = (
                RoadSucAsSucAdjuster
                if self._check_road_link(neighbor, at_end)
                else RoadSucAsPreAdjuster
            )
        else:
            cls = (
                RoadPreAsSucAdjuster
                if self._check_road_link(neighbor, at_end)
                else RoadPreAsPreAdjuster
            )
        return [
            _SideConnection(
                self.main, neighbor, cls(self.main, neighbor), True
            )
        ]

    def _junction_connection(
        self, neighbor: Road, at_end: bool, junction_id
    ) -> _SideConnection:
        """Connection to a road reached through a direct or common junction"""
        direct = (
            self.main.succ_direct_junction
            if at_end
            else self.main.pred_direct_junction
        )
        if self._has_road(direct, neighbor.id):
            if at_end:
                cls = (
                    SucSucDirectAdjuster
                    if self._neighbor_uses_end(neighbor, junction_id)
                    else PreSucDirectAdjuster
                )
            else:
                cls = (
                    SucPreDirectAdjuster
                    if self._neighbor_uses_end(neighbor, junction_id)
                    else PrePreDirectAdjuster
                )
            return _SideConnection(
                self.main, neighbor, cls(self.main, neighbor), True
            )

        if str(neighbor.road_type) == str(junction_id):
            # common junction: neighbor is a connecting road, main is its pre
            # or suc
            main_starts = not at_end
            if neighbor.predecessor and str(
                neighbor.predecessor.element_id
            ) == str(self.main.id):
                cls = (
                    RoadPreAsPreAdjuster
                    if main_starts
                    else RoadPreAsSucAdjuster
                )
            elif neighbor.successor and str(
                neighbor.successor.element_id
            ) == str(self.main.id):
                cls = (
                    RoadSucAsPreAdjuster
                    if main_starts
                    else RoadSucAsSucAdjuster
                )
            else:
                raise UndefinedRoadNetwork(
                    f"Connecting road {neighbor.id} is not linked to road "
                    f"{self.main.id}."
                )
            return _SideConnection(
                self.main, neighbor, cls(neighbor, self.main), False
            )

        raise UndefinedRoadNetwork(
            f"Road {neighbor.id} is neither in a direct junction with road "
            f"{self.main.id} nor a connecting road of junction {junction_id}."
        )

    def _create_for_connecting_road(self) -> RoadAdjuster:
        if self.pre is None or self.suc is None:
            raise UndefinedRoadNetwork(
                "Cannot determine both predecessor and successor for "
                f"connecting road {self.main.id}"
            )
        pre_adjuster = (
            RoadPreAsSucAdjuster
            if self._check_road_link(self.pre, at_end=False)
            else RoadPreAsPreAdjuster
        )
        suc_adjuster = (
            RoadSucAsSucAdjuster
            if self._check_road_link(self.suc, at_end=True)
            else RoadSucAsPreAdjuster
        )
        return SimpleRoadAdjuster(
            "planview",
            self.main,
            self.pre,
            self.suc,
            pre_adjuster,
            suc_adjuster,
        )

    @staticmethod
    def _links_to(link, neighbor: Road) -> bool:
        """True if link is a road link to neighbor"""
        return (
            link is not None
            and link.element_type == ElementType.road
            and str(link.element_id) == str(neighbor.id)
        )

    def _check_road_link(self, neighbor: Road, at_end: bool) -> bool:
        """Check that the road link between main and neighbor is consistent,
        and return which end of the neighbor main connects to.

        main links to neighbor as predecessor (at_end False) or successor
        (at_end True); the contact point of that link says which end of the
        neighbor it touches. The neighbor must link back at that end:

        - normal road: to main, with the contact point of main's end;
        - connecting road (main.road_type != -1): to main's junction.

        Parameters
        ----------
        neighbor : Road
            the neighbor main links to
        at_end : bool
            True if the link is main's successor

        Returns
        -------
        bool
            True if main connects to the end of the neighbor

        Raises
        ------
        UndefinedRoadNetwork
            if main does not link to neighbor with a road link, or the
            neighbor does not link back at all
        MixingDrivingDirection
            if the neighbor links back at the wrong end or with the wrong
            contact point
        """
        side = "successor" if at_end else "predecessor"
        link = getattr(self.main, side)
        if not self._links_to(link, neighbor):
            raise UndefinedRoadNetwork(
                f"Road {self.main.id} has no road link to road {neighbor.id} "
                f"as {side}."
            )
        if link.contact_point == ContactPoint.start:
            back = neighbor.predecessor
        elif link.contact_point == ContactPoint.end:
            back = neighbor.successor
        else:
            back = None
        if self.main.road_type == -1:
            main_end = ContactPoint.end if at_end else ContactPoint.start
            back_type, back_id = ElementType.road, self.main.id
        else:
            back_type, back_id = ElementType.junction, self.main.road_type

        def links_back(other_link):
            return (
                other_link is not None
                and other_link.element_type == back_type
                and str(other_link.element_id) == str(back_id)
            )

        if not (
            links_back(neighbor.predecessor) or links_back(neighbor.successor)
        ):
            raise UndefinedRoadNetwork(
                f"Road {neighbor.id} does not link back to road {self.main.id}"
                + (
                    "."
                    if self.main.road_type == -1
                    else f" (junction {self.main.road_type})."
                )
            )
        consistent = links_back(back) and (
            self.main.road_type != -1 or back.contact_point == main_end
        )
        if not consistent:
            raise MixingDrivingDirection(
                f"road {self.main.id} and road {neighbor.id} have a mismatch "
                "in connections, please check predecessors/successors and "
                "contact points."
            )
        return link.contact_point == ContactPoint.end

    @staticmethod
    def _has_road(direct_junction: dict, road_id) -> bool:
        """direct junction dicts may use int or str keys"""
        return (
            int(road_id) in direct_junction or str(road_id) in direct_junction
        )

    @staticmethod
    def _junction_id(link):
        """id of the junction a road link points to, None if the link is
        missing
        """
        return link.element_id if link is not None else None

    def _neighbor_uses_end(self, neighbor: Road, junction_id) -> bool:
        """Check if the neighbor connects to the direct junction with its end
        (True) or its start (False)."""
        if self._has_road(neighbor.succ_direct_junction, self.main.id):
            return True
        if self._has_road(neighbor.pred_direct_junction, self.main.id):
            return False
        return bool(
            neighbor.successor
            and neighbor.successor.element_type == ElementType.junction
            and str(neighbor.successor.element_id) == str(junction_id)
        )

    def _pre_adjuster_class(self, neighbor: Optional[Road]):
        """The _ConnectionAdjuster class for neighbor at the start of main,
        None if there is no such connection"""
        if not neighbor:
            return None
        if self._has_road(self.main.pred_direct_junction, neighbor.id):
            if self._neighbor_uses_end(
                neighbor, self._junction_id(self.main.predecessor)
            ):
                return SucPreDirectAdjuster
            return PrePreDirectAdjuster

        if not self._links_to(self.main.predecessor, neighbor):
            return None
        if self._check_road_link(neighbor, at_end=False):
            return RoadPreAsSucAdjuster
        return RoadPreAsPreAdjuster

    def _suc_adjuster_class(self, neighbor: Optional[Road]):
        """The _ConnectionAdjuster class for neighbor at the end of main,
        None if there is no such connection"""
        if not neighbor:
            return None
        if self._has_road(self.main.succ_direct_junction, neighbor.id):
            if self._neighbor_uses_end(
                neighbor, self._junction_id(self.main.successor)
            ):
                return SucSucDirectAdjuster
            return PreSucDirectAdjuster
        if not self._links_to(self.main.successor, neighbor):
            return None
        if self._check_road_link(neighbor, at_end=True):
            return RoadSucAsSucAdjuster
        return RoadSucAsPreAdjuster


class RoadBuilder:
    """Creates one BaseAdjusterFactory per road of a road network.

    Each factory gets the road's predecessor and successor (when linked with
    ElementType.road) and the roads reached through the junctions at its
    ends: the roads of a direct junction and the connecting roads of a
    common junction. The factories are independent of what is adjusted, so
    they can be created once and used for the planview and the profiles.

    Links to roads that are not in roads are ignored.

    Parameters
    ----------
    roads: dict[str, Road]
        all roads of the network, keyed by str(road id)
    """

    def __init__(self, roads: dict[str, Road]):
        self.roads = roads

    def create_factories(self) -> list[BaseAdjusterFactory]:
        """One factory per road, in the order of roads"""
        connecting_roads = {}
        for road in self.roads.values():
            if road.road_type != -1:
                connecting_roads.setdefault(str(road.road_type), []).append(
                    road
                )
        factories = []
        for road in self.roads.values():
            factories.append(
                BaseAdjusterFactory(
                    road,
                    self._linked_road(road.predecessor),
                    self._linked_road(road.successor),
                    pre_junction_neighbors=self._junction_neighbors(
                        road,
                        road.predecessor,
                        road.pred_direct_junction,
                        connecting_roads,
                    ),
                    suc_junction_neighbors=self._junction_neighbors(
                        road,
                        road.successor,
                        road.succ_direct_junction,
                        connecting_roads,
                    ),
                )
            )
        return factories

    def _linked_road(self, link) -> Optional[Road]:
        """The road of a road link, None for no link or a junction"""
        if link and link.element_type == ElementType.road:
            return self._road(link.element_id)
        return None

    def _junction_neighbors(
        self,
        road: Road,
        link,
        direct_junction: dict,
        connecting_roads: dict[str, list[Road]],
    ) -> list[Road]:
        """The roads reached through the junction at one end of road: the
        roads of a direct junction and the connecting roads of a common
        junction that link to road."""
        if link is None or link.element_type != ElementType.junction:
            return []
        neighbors = [
            self._road(neighbor_id)
            for neighbor_id in direct_junction
            if self._road(neighbor_id) is not None
        ]
        for other in connecting_roads.get(str(link.element_id), []):
            if any(
                end is not None
                and end.element_type == ElementType.road
                and str(end.element_id) == str(road.id)
                for end in (other.predecessor, other.successor)
            ):
                neighbors.append(other)
        return neighbors

    def _road(self, road_id) -> Optional[Road]:
        """The road with road_id, None if it is not part of the network
        (a link to a road outside the network is ignored, as before)"""
        return self.roads.get(str(road_id))
