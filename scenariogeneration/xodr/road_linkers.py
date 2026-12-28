"""Connects the roads of an OpenDRIVE road network.

OpenDrive.adjust_startpoints, adjust_elevations and adjust_roadmarks use
the classes in this module; they are not part of the public API.

Structure
---------
- RoadBuilder creates one BaseAdjusterFactory per road, with its road links
  and the roads reached through its junctions (the roads of a direct
  junction, the connecting roads of a common junction).
- BaseAdjusterFactory creates the adjusters of its road, one method per
  thing to adjust: the planview (create_road_adjusters), the
  superelevation, the elevation and the broken roadmarks.
- A _Connection holds one joint between two roads, described by a
  ConnectionLayout (which ends meet, and whether it is a direct junction).
  It gives the pose, the profile and the roadmarks one road continues from
  the other; the lateral shift between the roads comes from an
  _OffsetCalculator (normal roads, common junction or direct junction).
  _SideConnection is a _Connection seen from one road.

Adjusters
---------
- planview: SimpleRoadAdjuster places a road from a placed neighbor and
  its neighbors from it; AdjustableRoadAdjuster creates an
  AdjustablePlanview road once a neighbor on each side is placed (from
  _AdjustableData). OpenDrive.adjust_startpoints runs all of them until
  every road is placed, and then warns about linked roads that do not meet
  (check()).
- profiles and roadmarks: ElevationRoadAdjuster and RoadmarkRoadAdjuster
  only adjust their own road, from its adjusted neighbors. In a network
  with loops the order matters, so adjust_by_priority adjusts one road at a
  time, the one with the best priority() first (normal roads before
  connecting roads), and warns about what does not match (check()).

Value types (Pose, Contact, Profile, LaneBoundary, ContinuedLine) are
passed between the classes instead of tuples.
"""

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


def wrap_2pi(angle: float) -> float:
    """Wrap an angle into [0, 2π).

    Parameters
    ----------
    angle : float
        the angle (rad)

    Returns
    -------
    float
        the same direction, in [0, 2π)
    """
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
        """The start or end point of a placed road.

        Parameters
        ----------
        road : Road
            the road, which must be placed
        at_end : bool
            True for the end point, False for the start point

        Returns
        -------
        Pose
            the point and the road's heading there
        """
        planview = road.planview
        point = (
            planview.get_end_point() if at_end else planview.get_start_point()
        )
        return cls(*point)

    def turned(self, angle: float) -> Pose:
        """The same position with the heading turned.

        Parameters
        ----------
        angle : float
            the angle to turn by (rad, counterclockwise)

        Returns
        -------
        Pose
            the turned pose, with the heading in [0, 2π)
        """
        return Pose(self.x, self.y, wrap_2pi(self.h + angle))

    def shifted(self, t: float) -> Pose:
        """The pose moved sideways, perpendicular to the heading.

        Parameters
        ----------
        t : float
            the distance to move, positive to the left of the heading

        Returns
        -------
        Pose
            the moved pose, with the same heading
        """
        return Pose(
            self.x - t * np.sin(self.h), self.y + t * np.cos(self.h), self.h
        )

    def along(self, other: Pose) -> float:
        """How far another pose is ahead of this one, along its heading.

        Parameters
        ----------
        other : Pose
            the other pose

        Returns
        -------
        float
            the distance, negative if other is behind
        """
        return (other.x - self.x) * np.cos(self.h) + (
            other.y - self.y
        ) * np.sin(self.h)

    def lateral(self, other: Pose) -> float:
        """How far another pose is to the left of this one (its t).

        Parameters
        ----------
        other : Pose
            the other pose

        Returns
        -------
        float
            the distance, negative if other is to the right
        """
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
        """float: The s of the contact point along the road."""
        return self.road.planview.get_total_length() if self.at_end else 0.0

    @property
    def lanesection_index(self) -> int:
        """int: The index of the lane section at this end."""
        return len(self.road.lanes.lanesections) - 1 if self.at_end else 0

    def pose(self) -> Pose:
        """The pose of the contact point.

        Returns
        -------
        Pose
            the end (or start) point of the road, which must be placed
        """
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
    """The boundary a lane's roadmark is on.

    That is the reference line (plus the lane offset) for the center lane,
    and the outer edge for the others.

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
        """Check whether two boundaries are at the same place.

        Parameters
        ----------
        other : LaneBoundary
            the other boundary, with the same kind of position

        Returns
        -------
        bool
            True if they are closer than _RoadmarkJoint.TOLERANCE
        """
        return (
            np.linalg.norm(np.subtract(self.position, other.position))
            < _RoadmarkJoint.TOLERANCE
        )


@dataclass(frozen=True)
class ContinuedLine:
    """A broken line that continues a line on the other side of a joint.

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


@dataclass(frozen=True)
class ConnectionLayout:
    """How two roads meet, seen from one of them (the main road).

    Everything a _Connection needs follows from these three facts
    (see its properties).

    Attributes
    ----------
    main_from_end : bool
        True if the main road touches the joint with its end, False with its
        start
    neighbor_from_end : bool
        True if the neighbor touches the joint with its end
    direct_junction : bool
        True for two roads in a direct junction, False for a road link (two
        normal roads, or a connecting road and an incoming road of a common
        junction). Default is False.
    """

    main_from_end: bool
    neighbor_from_end: bool
    direct_junction: bool = False

    @property
    def head_on(self) -> bool:
        """bool: True if the roads meet start to start or end to end.

        Their driving directions are then opposite.
        """
        return self.main_from_end == self.neighbor_from_end


# ----------------------------------------------------------------- roadmarks
# A broken line has one free parameter: where its pattern starts (soffset at
# the start of its lane section, _remainder at the end). Two broken lines
# continue each other at a joint if they lie on lane boundaries at the same
# place, at the same toffset, have the same length and space, and their gaps
# add up to one space there. Lane data only stores the lines; everything
# that decides what continues what lives here.


class _RoadmarkJoint:
    """Pairs the broken lines on the two sides of a joint.

    A joint is between two lane sections of a road, or between two roads.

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
        """Create the joint between two lane sections of a road.

        Parameters
        ----------
        lanes : Lanes
            the lanes of the road
        index : int
            the lane section being adjusted (the target)
        previous : int
            the lane section it continues: the one before it, or the one
            after it when adjusting from the end
        s : float
            the s of the joint along the road

        Returns
        -------
        _RoadmarkJoint
            the joint, preferring the lanes the lane links point to
        """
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
        """Create the joint where an end of one road meets an end of another.

        Parameters
        ----------
        target : Contact
            the end of the road being adjusted
        source : Contact
            the end of the road it continues

        Returns
        -------
        _RoadmarkJoint
            the joint
        """
        return cls(
            cls.road_end_boundaries(target),
            target.at_end,
            cls.road_end_boundaries(source),
            source.at_end,
        )

    def continued_lines(self) -> list[ContinuedLine]:
        """Find the broken lines of the target side that continue a line.

        A target line continues a source line if their lane boundaries meet,
        they have the same toffset and the same pattern.

        Returns
        -------
        list[ContinuedLine]
            every continued target line, with the source line's value at the
            joint
        """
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

        Parameters
        ----------
        lane : Lane
            the lane

        Returns
        -------
        list[RoadLine]
            the broken lines, empty if the lane does not qualify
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
        """Check whether two broken lines have the same length and space.

        Parameters
        ----------
        line, other : RoadLine
            the two lines

        Returns
        -------
        bool
            True if both length and space are equal
        """
        return (
            abs(line.length - other.length) < 1e-9
            and abs(line.space - other.space) < 1e-9
        )

    @staticmethod
    def continued_offset(line: RoadLine, value: float) -> float:
        """The value a line gets to continue another line at a joint.

        The value is the soffset where the line touches the joint with its
        start, and the remainder where it touches it with its end. The two
        values add up to one space.

        Parameters
        ----------
        line : RoadLine
            the line to continue the other one, with the same pattern
        value : float
            the other line's value at the joint

        Returns
        -------
        float
            the value, in (-length, space]: a negative value means the line
            starts with the end of a mark (see
            RoadmarkRoadAdjuster._add_partial_marks)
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
        """How far two lines are from continuing each other at a joint.

        Parameters
        ----------
        line : RoadLine
            one of the lines; both have the same pattern
        value : float
            its value at the joint
        other_value : float
            the other line's value at the joint

        Returns
        -------
        float
            the shift, between 0 (they continue each other) and half a period
        """
        period = line.space + line.length
        difference = (value + other_value - line.space) % period
        return min(difference, period - difference)

    @staticmethod
    def lane_boundaries(
        lanes: Lanes, index: int, s: float
    ) -> list[LaneBoundary]:
        """The boundary of every lane of a lane section, as lateral positions.

        Parameters
        ----------
        lanes : Lanes
            the lanes of the road
        index : int
            the index of the lane section
        s : float
            the s along the road

        Returns
        -------
        list[LaneBoundary]
            the center lane first, then the left and the right lanes from the
            inside out, each with its boundary's t
        """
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
        """The boundaries of the lanes at one end of a road, in the world.

        Parameters
        ----------
        contact : Contact
            the end of the road, which must be placed

        Returns
        -------
        list[LaneBoundary]
            the boundaries, each with its world position (x, y)
        """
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
    """Base class for the lateral offset between two connected roads.

    Parameters
    ----------
    main_road : Road
        the main road
    neighbor_road : Road
        the neighboring road
    negative_offset_lanes : str
        the lanes used for a negative offset ("leftlanes" or "rightlanes")
    positive_offset_lanes : str
        the lanes used for a positive offset ("leftlanes" or "rightlanes")
    lanesection : int
        the lane section to look at (0 or -1)
    offset_key : str
        the main road's attribute holding the offsets
        ("succ_direct_junction", "pred_direct_junction", "lane_offset_suc"
        or "lane_offset_pred")

    Raises
    ------
    ValueError
        if one of the lanes or the offset_key is not one of the values above
    """

    def __init__(
        self,
        main_road: Road,
        neighbor_road: Road,
        negative_offset_lanes: str,
        positive_offset_lanes: str,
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

        if positive_offset_lanes not in ("leftlanes", "rightlanes"):
            raise ValueError(
                "positive_offset_lanes must be 'leftlanes', 'rightlanes' "
                f"not {positive_offset_lanes}."
            )
        self.positive_offset_lanes = positive_offset_lanes
        self._lanesection = lanesection
        if offset_key not in (
            "succ_direct_junction",
            "pred_direct_junction",
            "lane_offset_suc",
            "lane_offset_pred",
        ):
            raise ValueError(
                "offset_key must be 'succ_direct_junction', "
                "'pred_direct_junction', 'lane_offset_suc' or "
                f"'lane_offset_pred', not {offset_key}."
            )
        self.offset_key = offset_key

    def _calc_offset_width(
        self, lanes: list[Lane], s: float, negative_offset: bool
    ) -> float:
        """Sum the widths of lanes, with a sign.

        Parameters
        ----------
        lanes : list[Lane]
            the lanes used to calculate the width
        s : float
            the s value, relative to the start of the lane section, to use
            for the width calculation
        negative_offset : bool
            True if the result should be negative

        Returns
        -------
        float
            the total width of the lanes at s, with the sign
        """
        offset_sign = 1
        if negative_offset:
            offset_sign = -1
        offset_width = sum(lane.get_width(s) for lane in lanes)
        return abs(offset_width) * offset_sign

    def _get_offset(self, offset_dict: dict, id: str | int) -> int:
        """Look up the offset for a road id, stored as int or as str.

        Parameters
        ----------
        offset_dict : dict[int | str, int]
            the offsets, by road id
        id : str or int
            the road id

        Returns
        -------
        int
            the offset (in lanes)

        Raises
        ------
        KeyError
            if the id is not in the dict
        """
        if int(id) in offset_dict:
            return offset_dict[int(id)]
        if str(id) in offset_dict:
            return offset_dict[str(id)]
        raise KeyError("Cannot find offset")

    @abstractmethod
    def calc_lane_offset_for_neighbor(self) -> float:
        """Calculate the lateral offset to the neighbor road.

        Returns
        -------
        float
            the offset (m), with the sign _Connection expects
        """
        ...

    @staticmethod
    def _lanesection_local_s(road: Road, lanesection: int) -> float:
        """The s, relative to the start of a lane section, at a road's end.

        Parameters
        ----------
        road : Road
            the road
        lanesection : int
            0 (start of the road) or -1 (end of the road)

        Returns
        -------
        float
            0 at the start of the road, otherwise the distance from the
            start of the last lane section to the end of the road. For a road
            with an AdjustablePlanview that is not created yet, the length of
            its placeholder lanes is used.
        """
        if lanesection == 0:
            return 0.0
        if isinstance(road.planview, AdjustablePlanview):
            # not created yet: use the placeholder lanes and the length they
            # were built with (the widths at the end of the road are the same
            # once the road is created). Unknown length: use the start of the
            # lane section.
            length = road.planview._lanes_length
            if length is None:
                return 0.0
        else:
            length = road.planview.get_total_length()
        return length - road.lanes.lanesections[lanesection].s


class _OffsetCalculatorCommonJunction(_OffsetCalculator):
    """The offset between a connecting road and an incoming road.

    The side of the offset is decided by the connecting road's lanes: if it has
    right lanes, the right lanes are aligned with the linked lanes of the
    incoming road. This places every connecting road with lanes on one side
    so that all its lanes meet the lanes they are linked to. A connecting road
    with lanes on both sides and a non-zero offset cannot have all its lanes
    meet (create_lane_links shifts the lane ids outwards on both sides), its
    right lanes are aligned.
    """

    def calc_lane_offset_for_neighbor(self) -> float:
        """Calculate the offset from the connecting road's lane offset.

        Returns
        -------
        float
            the width of the incoming road's lanes between the two reference
            lines, negative when the connecting road has right lanes
        """
        sgn = False
        offset = self._get_offset(
            getattr(self.main_road, self.offset_key), self.neighbor_road.id
        )
        main_lanesection = -1 if self.offset_key == "lane_offset_suc" else 0
        if self.main_road.lanes.lanesections[main_lanesection].rightlanes:
            sgn = True
        if offset < 0:
            lanes = getattr(
                self.neighbor_road.lanes.lanesections[self._lanesection],
                self.negative_offset_lanes,
            )
        else:
            lanes = getattr(
                self.neighbor_road.lanes.lanesections[self._lanesection],
                self.positive_offset_lanes,
            )
        s = self._lanesection_local_s(self.neighbor_road, self._lanesection)
        return self._calc_offset_width(lanes[0 : abs(offset)], s, sgn)


class _OffsetCalculatorDirectJunction(_OffsetCalculator):
    """The offset between two roads in a direct junction.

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
        """The lanes on one side of a lane section.

        Parameters
        ----------
        road : Road
            the road
        lanesection : int
            the index of the lane section
        side : int
            positive for the left lanes, otherwise the right lanes

        Returns
        -------
        list[Lane]
            the lanes
        """
        lanes = road.lanes.lanesections[lanesection]
        return lanes.leftlanes if side > 0 else lanes.rightlanes

    def calc_lane_offset_for_neighbor(self) -> float:
        """Calculate the width of the wide road's skipped lanes.

        The neighbor's reference line lies at d = -sign(offset) * width to the
        left of the main road's reference line (main road's frame). The
        adjusters expect d when the main road connects with its start and -d
        when it connects with its end.

        Returns
        -------
        float
            the width, with the sign _Connection expects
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
    """The offset between two normal roads, which is always 0."""

    def calc_lane_offset_for_neighbor(self) -> float:
        """Normal road connections never have an offset.

        Returns
        -------
        float
            0.0
        """
        return 0.0


class _Connection:
    """The connection between two roads.

    It places one road from the other, and gives the profile and the
    roadmarks one road continues from the other.

    Parameters
    ----------
    main_road : Road
        the main road (for a common junction: the connecting road)
    neighbor : Road
        the road on the other side of the joint
    layout : ConnectionLayout
        how the two roads meet
    """

    def __init__(
        self, main_road: Road, neighbor: Road, layout: ConnectionLayout
    ):
        self.main_road = main_road
        self.neighbor = neighbor
        self.layout = layout
        self._offset_calc = self._create_offset_calculator()

    @property
    def main_from_end(self) -> bool:
        """bool: True if the main road touches the joint with its end."""
        return self.layout.main_from_end

    @property
    def neighbor_from_end(self) -> bool:
        """bool: True if the neighbor touches the joint with its end."""
        return self.layout.neighbor_from_end

    def _create_offset_calculator(self) -> _OffsetCalculator:
        """Create the calculator for the lateral offset between the roads.

        - direct junction: the lanes the wide road has more of, at the
          lane sections that touch, from the main road's
          pred/succ_direct_junction;
        - connecting road (main) and incoming road of a common junction: the
          incoming road's lanes at the lane section that touches, from the
          connecting road's lane_offset_pred/suc; which side holds the lanes
          for a positive offset flips when the roads meet head on;
        - two normal roads: never an offset.

        Returns
        -------
        _OffsetCalculator
            the calculator
        """
        layout = self.layout
        main_lanesection = -1 if layout.main_from_end else 0
        neighbor_lanesection = -1 if layout.neighbor_from_end else 0
        if layout.direct_junction:
            return _OffsetCalculatorDirectJunction(
                self.main_road,
                self.neighbor,
                main_lanesection,
                neighbor_lanesection,
                (
                    "succ_direct_junction"
                    if layout.main_from_end
                    else "pred_direct_junction"
                ),
                same_direction=not layout.head_on,
            )
        # a negative lane offset is on the right of the connecting road, at
        # both of its ends; the incoming road's right lanes lie there unless
        # the two roads meet head on
        lanes = (
            ("leftlanes", "rightlanes")
            if layout.head_on
            else ("rightlanes", "leftlanes")
        )
        calculator = (
            _OffsetCalculatorNormalRoads
            if self.main_road.road_type == -1
            else _OffsetCalculatorCommonJunction
        )
        return calculator(
            self.main_road,
            self.neighbor,
            *lanes,
            neighbor_lanesection,
            "lane_offset_suc" if layout.main_from_end else "lane_offset_pred",
        )

    @property
    def _offset_sign(self) -> int:
        """int: The side the offset is applied to.

        +1 is left and -1 right of the placed road's heading. It is always
        -1 for a direct junction, and for a road link -1 when the main road
        touches with its end.
        """
        if self.layout.direct_junction or self.layout.main_from_end:
            return -1
        return 1

    def _contact(self, of_main: bool) -> Contact:
        """Where one of the roads touches the joint.

        Parameters
        ----------
        of_main : bool
            True for the main road, False for the neighbor

        Returns
        -------
        Contact
            the road's end at the joint
        """
        if of_main:
            return Contact(self.main_road, self.main_from_end)
        return Contact(self.neighbor, self.neighbor_from_end)

    def _pose_from(self, target_is_main: bool) -> Pose:
        """The pose one road gets from the other.

        The pose is the one passed to PlanView.set_start_point: when the
        target touches the joint with its end, the point is its end point and
        the heading points back along the road.

        Parameters
        ----------
        target_is_main : bool
            True to place the main road from the neighbor, False to place the
            neighbor from the main road

        Returns
        -------
        Pose
            the target's pose, including the lateral offset
        """
        source = self._contact(not target_is_main)
        # the source's heading points into the source road at its start, so
        # it is turned around to point away from it
        dir_change = 0 if source.at_end else np.pi
        return (
            source.pose()
            .turned(-dir_change)
            .shifted(
                self._offset_sign
                * self._offset_calc.calc_lane_offset_for_neighbor()
            )
        )

    def main_pose_from_neighbor(self) -> Pose:
        """The pose the main road gets from its neighbor.

        Returns
        -------
        Pose
            the pose, as passed to PlanView.set_start_point (see _pose_from)
        """
        return self._pose_from(True)

    def neighbor_pose_from_main(self) -> Pose:
        """The pose the neighbor gets from the main road.

        Returns
        -------
        Pose
            the pose, as passed to PlanView.set_start_point (see _pose_from)
        """
        return self._pose_from(False)

    def pose_mismatch(self) -> tuple[float, float]:
        """How far the two placed roads are from meeting.

        Each road is compared with the pose the other road gives it, and the
        larger difference is returned, so the result is the same whichever
        road is the main road.

        Returns
        -------
        tuple[float, float]
            the distance (m) and the heading difference (rad, in [0, π])
        """
        distance = 0.0
        heading = 0.0
        for target_is_main in (True, False):
            expected = self._pose_from(target_is_main)
            target = self._contact(target_is_main)
            # a pose from _pose_from points back along the road when the
            # road touches the joint with its end
            actual = target.pose().turned(np.pi if target.at_end else 0.0)
            distance = max(
                distance,
                np.hypot(expected.x - actual.x, expected.y - actual.y),
            )
            difference = wrap_2pi(expected.h - actual.h)
            heading = max(heading, min(difference, 2 * np.pi - difference))
        return float(distance), float(heading)

    def adjust_main_from_neighbor(self):
        """Place the main road from its neighbor."""
        pose = self.main_pose_from_neighbor()
        self.main_road.planview.set_start_point(pose.x, pose.y, pose.h)
        self.main_road.planview.adjust_geometries(self.main_from_end)

    def adjust_neighbor(self):
        """Place the neighbor from the main road."""
        pose = self.neighbor_pose_from_main()
        self.neighbor.planview.set_start_point(pose.x, pose.y, pose.h)
        self.neighbor.planview.adjust_geometries(self.neighbor_from_end)

    # ---- profiles (superelevation and elevation)
    # The roads are placed already, so the lateral offset between them is
    # taken from the geometry instead of from the lane offsets.

    def lateral_offset(self, target_is_main: bool) -> float:
        """The lateral position of one road's contact point.

        It is seen from the other road's contact point, in that road's frame.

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
        """The profile one road continues from the other at the joint.

        Parameters
        ----------
        target_is_main : bool
            True for the main road's profile from the neighbor, False for the
            neighbor's from the main road
        domain : str
            "superelevation" or "elevation"

        Returns
        -------
        Profile
            the value and the slope along the target's s

        Raises
        ------
        ValueError
            for any other domain
        """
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
        """The neighbor's profile at its contact point, from the main road.

        Parameters
        ----------
        domain : str
            "superelevation" or "elevation"

        Returns
        -------
        Profile
            the value and the slope along the neighbor's s
        """
        return self._profile_from(False, domain)

    # ---- roadmarks

    def main_roadmarks_from_neighbor(self) -> list[ContinuedLine]:
        """The main road's broken lines that continue a line of the neighbor.

        Returns
        -------
        list[ContinuedLine]
            the lines, with the neighbor line's value at the joint
        """
        return _RoadmarkJoint.between_roads(
            self._contact(True), self._contact(False)
        ).continued_lines()

    def neighbor_roadmarks_from_main(self) -> list[ContinuedLine]:
        """The neighbor's broken lines that continue a line of the main road.

        Returns
        -------
        list[ContinuedLine]
            the lines, with the main road line's value at the joint
        """
        return _RoadmarkJoint.between_roads(
            self._contact(False), self._contact(True)
        ).continued_lines()


class _AdjustableData:
    """Base class for what an AdjustablePlanview needs from one neighbor.

    The values are computed by _setup the first time one of them is read,
    once the neighbor is placed.

    Parameters
    ----------
    main_road : Road
        the road with the AdjustablePlanview
    neighbor_road : Road
        a road connected to it
    """

    def __init__(self, main_road: Road, neighbor_road: Road):
        self.main_road = main_road
        self.neighbor_road = neighbor_road
        self._pose = None
        self._left_lanes = None
        self._right_lanes = None
        self._center_roadmark = None

    def _setup(self):
        """Compute pose, lanes and center roadmark (done by the subclasses)."""

    @property
    def pose(self) -> Pose:
        """Pose: Where the AdjustablePlanview starts (or ends) here.

        The pose is the one passed to PlanView.set_start_point.
        """
        if self._pose is None:
            self._setup()
        return self._pose

    @property
    def left_lanes(self) -> list[float]:
        """list[float]: The widths of the left lanes at this connection."""
        if self._left_lanes is None:
            self._setup()
        return self._left_lanes

    @property
    def right_lanes(self) -> list[float]:
        """list[float]: The widths of the right lanes at this connection."""
        if self._right_lanes is None:
            self._setup()
        return self._right_lanes

    @property
    def center_roadmark(self) -> Optional[RoadMark]:
        """RoadMark: The center lane's roadmark at this connection."""
        if self._center_roadmark is None:
            self._setup()
        return self._center_roadmark

    def _get_s(self, lane_section: int) -> float:
        """The s, relative to the lane section, where the neighbor joins.

        Parameters
        ----------
        lane_section : int
            the neighbor's lane section at the joint (0 or -1)

        Returns
        -------
        float
            the s (see _OffsetCalculator._lanesection_local_s)
        """
        return _OffsetCalculator._lanesection_local_s(
            self.neighbor_road, lane_section
        )

    def _set_center_roadmark(self, lane_section: int):
        """Take the center roadmark from the neighbor.

        Parameters
        ----------
        lane_section : int
            the neighbor's lane section at the joint (0 or -1)
        """
        self._center_roadmark = self.neighbor_road.lanes.lanesections[
            lane_section
        ].centerlane.roadmark[0]


class _SideConnection:
    """One neighbor at one end of a road, seen from that road.

    The connection itself is a _Connection. Depending on how it was
    created the road is either its main road or its neighbor (a common
    junction connection is created with the connecting road as main road), so
    road_is_main says which methods give the road's values.

    Parameters
    ----------
    road : Road
        the road the connection is seen from
    neighbor : Road
        the road on the other side of the connection
    connection : _Connection
        the connection between road and neighbor
    road_is_main : bool
        True if road is the main road of connection
    """

    def __init__(
        self,
        road: Road,
        neighbor: Road,
        connection: _Connection,
        road_is_main: bool,
    ):
        self.road = road
        self.neighbor = neighbor
        self.connection = connection
        self.road_is_main = road_is_main

    @property
    def road_from_end(self) -> bool:
        """bool: True if the road touches the connection with its end."""
        if self.road_is_main:
            return self.connection.main_from_end
        return self.connection.neighbor_from_end

    def neighbor_adjusted(self, domain: str) -> bool:
        """Check whether the neighbor is adjusted.

        Parameters
        ----------
        domain : str
            "planview", "superelevation", "elevation" or "roadmarks"

        Returns
        -------
        bool
            True if the neighbor is adjusted in domain
        """
        return self.neighbor.is_adjusted(domain)

    def pose_for_road(self) -> Pose:
        """The pose of the road at the connection, from the neighbor.

        Returns
        -------
        Pose
            the pose, as passed to PlanView.set_start_point (see
            _Connection._pose_from)
        """
        if self.road_is_main:
            return self.connection.main_pose_from_neighbor()
        return self.connection.neighbor_pose_from_main()

    def profile_for_road(self, domain: str) -> Profile:
        """The road's profile at the connection, from the neighbor.

        Parameters
        ----------
        domain : str
            "superelevation" or "elevation"

        Returns
        -------
        Profile
            the value and the slope along the road's s
        """
        if self.road_is_main:
            return self.connection.main_profile_from_neighbor(domain)
        return self.connection.neighbor_profile_from_main(domain)

    def lateral_offset(self) -> float:
        """The lateral position of the road's contact point.

        Returns
        -------
        float
            t in the neighbor's frame at its contact point, positive to the
            left
        """
        return self.connection.lateral_offset(target_is_main=self.road_is_main)

    def roadmarks_for_road(self) -> list[ContinuedLine]:
        """The road's broken lines that continue a line of the neighbor.

        Returns
        -------
        list[ContinuedLine]
            the lines, with the neighbor line's value at the joint
        """
        if self.road_is_main:
            return self.connection.main_roadmarks_from_neighbor()
        return self.connection.neighbor_roadmarks_from_main()


class RoadAdjuster:
    """Base class for adjusting a road and its neighbors.

    Parameters
    ----------
    main_road : Road
        the main road to be adjusted
    predecessor : Road, optional
        the predecessor of the main road. Default is None.
    successor : Road, optional
        the successor of the main road. Default is None.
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
        """Adjust the main road and its neighbors, where possible.

        Returns
        -------
        int
            the number of roads adjusted
        """
        ...

    def check(self, tolerance: float = 1e-6) -> list[str]:
        """Find where the main road does not match a neighbor.

        The base class finds nothing; subclasses compare what they adjust.

        Parameters
        ----------
        tolerance : float, optional
            the largest difference that counts as a match. Default is 1e-6.

        Returns
        -------
        list[str]
            one message per mismatch, empty if everything matches
        """
        return []

    @staticmethod
    def _first_placed(candidates: list, domain: str = "planview"):
        """The first candidate whose neighbor is adjusted.

        Parameters
        ----------
        candidates : list
            objects with a neighbor_road or a neighbor attribute
            (_AdjustableData or _SideConnection)
        domain : str, optional
            the domain the neighbor must be adjusted in. Default is
            "planview".

        Returns
        -------
        object or None
            the first such candidate, None if there is none
        """
        for candidate in candidates:
            neighbor = getattr(candidate, "neighbor_road", None) or getattr(
                candidate, "neighbor"
            )
            if neighbor.is_adjusted(domain):
                return candidate
        return None


class AdjustableRoadAdjuster(RoadAdjuster):
    """Creates the geometry and lanes of a road with an AdjustablePlanview.

    Each side has one or more candidates. A road link gives one candidate; a
    junction gives one per road reached through it (the roads of a direct
    junction, the connecting roads of a common junction). The road is created
    from the first placed candidate on each side, so the choice is made when
    the adjuster runs.

    Parameters
    ----------
    main_road : Road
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
        """Create the road once a neighbor on each side is placed.

        The geometry is a G2 clothoid fit between the two poses. The lanes
        come from the road's own lane definitions, or else from the two
        neighbors.

        Returns
        -------
        int
            1 if the road was created, otherwise 0
        """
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
    """Places a road and its neighbors from each other.

    Used for the planview of normal and connecting roads, one
    _Connection per neighbor.

    Parameters
    ----------
    domain : str
        the domain to adjust ("planview")
    main_road : Road
        the main road
    predecessor : Road, optional
        the predecessor. Default is None.
    successor : Road, optional
        the successor. Default is None.
    predecessor_layout : ConnectionLayout, optional
        how the predecessor and the main road meet, None for no connection.
        Default is None.
    successor_layout : ConnectionLayout, optional
        how the successor and the main road meet, None for no connection.
        Default is None.
    """

    def __init__(
        self,
        domain: str,
        main_road: Road,
        predecessor: Optional[Road] = None,
        successor: Optional[Road] = None,
        predecessor_layout: Optional[ConnectionLayout] = None,
        successor_layout: Optional[ConnectionLayout] = None,
    ):
        super().__init__(main_road, predecessor, successor)
        self.domain = domain
        self.predecessor_connection = (
            _Connection(main_road, predecessor, predecessor_layout)
            if predecessor_layout
            else None
        )
        self.successor_connection = (
            _Connection(main_road, successor, successor_layout)
            if successor_layout
            else None
        )

    def adjust_roads(self) -> int:
        """Place the main road from a neighbor, then the neighbors from it.

        Returns
        -------
        int
            the number of roads that were adjusted
        """
        ret_num = 0
        ret_num += self._adjust_main()
        ret_num += self._adjust_neighbors()
        return ret_num

    @staticmethod
    def _usable(
        neighbor: Optional[Road], connection: Optional[_Connection]
    ) -> bool:
        """Check whether a connection can be used.

        AdjustablePlanview neighbors are skipped: they are created by their
        own AdjustableRoadAdjuster once both their neighbors are placed.

        Parameters
        ----------
        neighbor : Road or None
            the neighbor
        connection : _Connection or None
            the connection to it

        Returns
        -------
        bool
            True if there is a neighbor, a connection, and the neighbor is not
            an AdjustablePlanview
        """
        return (
            neighbor is not None
            and connection is not None
            and not isinstance(neighbor.planview, AdjustablePlanview)
        )

    def _adjust_main(self) -> int:
        """Place the main road from its first placed neighbor.

        The predecessor is tried first.

        Returns
        -------
        int
            1 if the main road was placed, otherwise 0
        """
        if self.main_road.is_adjusted(self.domain):
            return 0
        for neighbor, connection in (
            (self.predecessor, self.predecessor_connection),
            (self.successor, self.successor_connection),
        ):
            if self._usable(neighbor, connection) and neighbor.is_adjusted(
                self.domain
            ):
                connection.adjust_main_from_neighbor()
                return 1
        return 0

    def _adjust_neighbors(self) -> int:
        """Place the neighbors that are not placed yet from the main road.

        Returns
        -------
        int
            the number of neighbors placed
        """
        ret_num = 0
        if not self.main_road.is_adjusted(self.domain):
            return ret_num
        for neighbor, connection in (
            (self.predecessor, self.predecessor_connection),
            (self.successor, self.successor_connection),
        ):
            if self._usable(neighbor, connection) and not neighbor.is_adjusted(
                self.domain
            ):
                connection.adjust_neighbor()
                ret_num += 1
        return ret_num

    def check(self, tolerance: float = 1e-6) -> list[str]:
        """Find where the main road and a placed neighbor do not meet.

        Only placed roads are compared. The message names the two roads in
        the order of their ids, so the adjuster of either road gives the same
        message for the same pair.

        Parameters
        ----------
        tolerance : float, optional
            the largest distance (m) and heading difference (rad) that count
            as a match. Default is 1e-6.

        Returns
        -------
        list[str]
            one message per mismatch, empty if everything matches
        """
        problems = []
        for connection in (
            self.predecessor_connection,
            self.successor_connection,
        ):
            if (
                connection is None
                or not self.main_road.is_adjusted(self.domain)
                or not connection.neighbor.is_adjusted(self.domain)
            ):
                continue
            distance, heading = connection.pose_mismatch()
            if distance <= tolerance and heading <= tolerance:
                continue
            ends = sorted(
                (
                    (str(road.id), "end" if at_end else "start")
                    for road, at_end in (
                        (connection.main_road, connection.main_from_end),
                        (connection.neighbor, connection.neighbor_from_end),
                    )
                ),
            )
            (first, first_end), (second, second_end) = ends
            problems.append(
                f"Road {first} ({first_end}) and road {second} "
                f"({second_end}) are linked but do not meet: {distance:.4g} m "
                f"apart, headings differ by {heading:.4g} rad."
            )
        return problems


class ElevationRoadAdjuster(RoadAdjuster):
    """Creates a road's superelevation or elevation from its neighbors.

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

    Raises
    ------
    ValueError
        if domain is not "superelevation" or "elevation"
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
        """The first adjusted neighbor at one end of the main road.

        Parameters
        ----------
        at_end : bool
            True for the end of the main road, False for its start

        Returns
        -------
        _SideConnection or None
            the connection to the neighbor, None if there is none
        """
        return self._first_placed(
            (
                self.successor_connections
                if at_end
                else self.predecessor_connections
            ),
            self.domain,
        )

    def priority(self) -> Optional[int]:
        """How urgent adjusting this road is, lower first.

        1. normal road, adjusted neighbors on both sides (closes a loop)
        2. normal road, one side
        3. connecting road, both sides (fitted between its incoming roads)
        4. connecting road, one side (only to cross a junction)

        A road made from one side never has an adjusted neighbor on its other
        side (it would have been 1 or 3), so profiles only fail to match where
        one side has several adjusted neighbors.

        Returns
        -------
        int or None
            the priority, None if the road is adjusted already or has no
            adjusted neighbor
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
        """Create the profile of the main road, if possible.

        With an adjusted neighbor on both sides the profile is a cubic that
        matches value and slope at both ends, otherwise it continues the one
        side.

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
        """The main road's own profile at one of its ends.

        Parameters
        ----------
        at_end : bool
            True for the end of the road, False for its start

        Returns
        -------
        Profile
            the value and the slope along the road's s
        """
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
        """Find where the main road's profile does not match a neighbor.

        The value is compared, and for elevation also the slope, with every
        adjusted neighbor.

        Parameters
        ----------
        tolerance : float, optional
            the largest difference that counts as a match. Default is 1e-6.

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
        """The neighbors, at either end, whose roadmarks are adjusted.

        Returns
        -------
        list[_SideConnection]
            the connections to them, predecessors first
        """
        return [
            connection
            for connection in (
                self.predecessor_connections + self.successor_connections
            )
            if connection.neighbor_adjusted(self.domain)
        ]

    def priority(self) -> Optional[int]:
        """How urgent adjusting this road is, lower first.

        1. normal road next to an adjusted normal road
        2. connecting road (common junction)
        3. normal road only next to adjusted connecting roads (to cross a
           junction)

        So patterns break inside junctions rather than along roads.

        Returns
        -------
        int or None
            the priority, None if the road is adjusted already or has no
            adjusted neighbor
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
        """Continue the roadmarks from one end of the main road.

        The end with an adjusted normal road is used if there is one.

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
        """Start the roadmarks of the main road without a neighbor.

        Every broken line starts with a mark at the start of the road.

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
        """Find where the main road's broken lines do not continue a neighbor.

        Parameters
        ----------
        tolerance : float, optional
            the largest shift (m) that counts as a match. Default is 1e-6.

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
        """Draw the parts of marks the repeated pattern leaves out.

        Where a line starts or ends inside a mark, that part of the mark is
        added as an ExplicitRoadLine, and a negative soffset is moved one
        period forward.

        Parameters
        ----------
        roadmark : RoadMark
            the roadmark, changed in place
        """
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
        """The length of a lane section.

        Parameters
        ----------
        lanes : Lanes
            the lanes of the road
        index : int
            the index of the lane section
        road_length : float
            the length of the road, where the last lane section ends

        Returns
        -------
        float
            the length
        """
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
        """Adjust the broken roadmarks of every lane section of a road.

        The lane sections are adjusted one after the other, from one end.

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
    """Adjust one road at a time, the one with the best priority first.

    The lowest priority is best, and ties go in list order. After each road,
    what does not match a neighbor (check()) is warned about.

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


class AdjustableLinkData(_AdjustableData):
    """Where an AdjustablePlanview starts or ends at a road link.

    The lanes and the center roadmark are taken from the linked road.

    Everything follows from the layout: the neighbor's end that touches gives
    the pose and the lane section, and when the roads meet head on (start to
    start or end to end) the heading is turned around and the neighbor's left
    lanes become the AdjustablePlanview's right lanes (and vice versa).

    Parameters
    ----------
    main_road : Road
        the AdjustablePlanview
    neighbor_road : Road
        the road linked to it
    layout : ConnectionLayout
        how the two roads meet (main_from_end: the AdjustablePlanview's end
        is linked)
    """

    def __init__(
        self, main_road: Road, neighbor_road: Road, layout: ConnectionLayout
    ):
        super().__init__(main_road, neighbor_road)
        self.layout = layout

    def _setup(self):
        """Take pose, lanes and center roadmark from the linked road."""
        from_end = self.layout.neighbor_from_end
        pose = Pose.of(self.neighbor_road, at_end=from_end)
        lane_section = -1 if from_end else 0
        lanes = self.neighbor_road.lanes.lanesections[lane_section]
        s = self._get_s(lane_section)
        left = [lane.get_width(s) for lane in lanes.leftlanes]
        right = [lane.get_width(s) for lane in lanes.rightlanes]
        if self.layout.head_on:
            # opposite driving directions: point the other way, and the
            # neighbor's left side is the AdjustablePlanview's right side
            pose = Pose(pose.x, pose.y, pose.h - np.pi)
            left, right = right, left
        self._pose = pose
        self._left_lanes = left
        self._right_lanes = right
        self._set_center_roadmark(lane_section)


class AdjustableJunctionData(_AdjustableData):
    """Where an AdjustablePlanview starts or ends at a junction.

    The pose comes from the _Connection that would place a normal
    road there, so junction lane offsets are handled exactly as for normal
    roads:

    - direct junction: the AdjustablePlanview is the main road of a
      direct-junction connection, the pose is main_pose_from_neighbor;
    - common junction: the connecting road is the main road of the
      connection, the pose is neighbor_pose_from_main.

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
        """Take the pose from the connection; there are no lanes.

        Raises
        ------
        UndefinedRoadNetwork
            if the connection touches the other end of the road than at_end
        """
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
    """Creates the adjusters for one road, from how it is connected.

    There is one method per thing to adjust:

    - create_road_adjusters: place the road (its geometry)
    - create_superelevation_adjusters: its superelevation profile
    - create_elevation_adjusters: its elevation profile
    - create_roadmark_adjusters: its broken roadmarks

    Parameters
    ----------
    main : Road
        the road the adjusters are created for
    pre : Road, optional
        the predecessor, if it is linked with ElementType.road (or, when
        the factory is created by hand, a road of a direct junction).
        Default is None.
    suc : Road, optional
        the successor, the same way as pre. Default is None.
    pre_junction_neighbors : list[Road], optional
        the roads reached through the junction at the start of main: the
        roads of a direct junction and the connecting roads of a common
        junction. Default is None (no junction).
    suc_junction_neighbors : list[Road], optional
        the same for the junction at the end of main. Default is None.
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
        """Create the adjusters that place main (its planview).

        An AdjustablePlanview gets one adjuster that creates it from its
        neighbors. Other roads get one adjuster for their road links (or,
        for a connecting road, its incoming roads) and one per road of a
        direct junction, since an adjuster has at most one neighbor on each
        side.

        Returns
        -------
        list[RoadAdjuster]
            the adjusters, empty for a road without neighbors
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
                        self._layout(self.pre, at_end=False),
                        self._layout(self.suc, at_end=True),
                    )
                )
        for neighbor in self._direct_junction_neighbors(at_end=False):
            adjusters.append(
                SimpleRoadAdjuster(
                    "planview",
                    self.main,
                    predecessor=neighbor,
                    predecessor_layout=self._layout(neighbor, at_end=False),
                )
            )
        for neighbor in self._direct_junction_neighbors(at_end=True):
            adjusters.append(
                SimpleRoadAdjuster(
                    "planview",
                    self.main,
                    successor=neighbor,
                    successor_layout=self._layout(neighbor, at_end=True),
                )
            )
        return adjusters

    def create_superelevation_adjusters(self) -> list[RoadAdjuster]:
        """Create the adjuster for the superelevation of main.

        Returns
        -------
        list[RoadAdjuster]
            one ElevationRoadAdjuster
        """
        return [self._create_profile_adjuster("superelevation")]

    def create_elevation_adjusters(self) -> list[RoadAdjuster]:
        """Create the adjuster for the elevation of main.

        Returns
        -------
        list[RoadAdjuster]
            one ElevationRoadAdjuster
        """
        return [self._create_profile_adjuster("elevation")]

    def create_roadmark_adjusters(self) -> list[RoadAdjuster]:
        """Create the adjuster for the broken roadmarks of main.

        Like the profiles, it uses every neighbor of the road.

        Returns
        -------
        list[RoadAdjuster]
            one RoadmarkRoadAdjuster
        """
        return [
            RoadmarkRoadAdjuster(
                self.main,
                self._side_connections(at_end=False),
                self._side_connections(at_end=True),
            )
        ]

    def _create_profile_adjuster(self, domain: str) -> ElevationRoadAdjuster:
        """Create the adjuster for a profile of main.

        A profile needs every neighbor of the road: road links, direct
        junction roads and common junction connecting roads.

        Parameters
        ----------
        domain : str
            "superelevation" or "elevation"

        Returns
        -------
        ElevationRoadAdjuster
            the adjuster
        """
        return ElevationRoadAdjuster(
            domain,
            self.main,
            self._side_connections(at_end=False),
            self._side_connections(at_end=True),
        )

    def _direct_junction_neighbors(self, at_end: bool) -> list[Road]:
        """The roads in a direct junction with one end of main.

        pre (or suc) is left out, since it has its own adjuster.

        Parameters
        ----------
        at_end : bool
            True for the end of main, False for its start

        Returns
        -------
        list[Road]
            the roads
        """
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
        """Create the adjuster that creates main's AdjustablePlanview.

        Returns
        -------
        RoadAdjuster
            an AdjustableRoadAdjuster

        Raises
        ------
        UndefinedRoadNetwork
            if main connects to a junction and has no lane definitions
        """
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
        """The candidates for one end of an AdjustablePlanview road.

        Parameters
        ----------
        at_end : bool
            True for the end of main, False for its start

        Returns
        -------
        list[_AdjustableData]
            one AdjustableLinkData for a road link, one
            AdjustableJunctionData per road reached through a junction

        Raises
        ------
        UndefinedRoadNetwork
            if there is no link at that end, or no road behind it
        """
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
        layout = ConnectionLayout(
            at_end, self._check_road_link(neighbor, at_end)
        )
        return [AdjustableLinkData(self.main, neighbor, layout)]

    def _side_connections(self, at_end: bool) -> list[_SideConnection]:
        """Every neighbor at one end of main, as connections.

        The neighbors are the road of a road link, or every road reached
        through a junction (the roads of a direct junction, the connecting
        roads of a common junction). A missing link, or a link to a road
        outside the network, gives no connection.

        Parameters
        ----------
        at_end : bool
            True for the end of main, False for its start

        Returns
        -------
        list[_SideConnection]
            the connections, seen from main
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
        layout = ConnectionLayout(
            at_end, self._check_road_link(neighbor, at_end)
        )
        return [
            _SideConnection(
                self.main,
                neighbor,
                _Connection(self.main, neighbor, layout),
                True,
            )
        ]

    def _junction_connection(
        self, neighbor: Road, at_end: bool, junction_id
    ) -> _SideConnection:
        """The connection to a road reached through a junction.

        Parameters
        ----------
        neighbor : Road
            the road of a direct junction, or a connecting road of a common
            junction
        at_end : bool
            True if the junction is at the end of main
        junction_id : int or str
            the id of the junction

        Returns
        -------
        _SideConnection
            the connection seen from main

        Raises
        ------
        UndefinedRoadNetwork
            if neighbor is neither in main's direct junction dict nor a
            connecting road of the junction, or a connecting road does not
            link to main
        """
        direct = (
            self.main.succ_direct_junction
            if at_end
            else self.main.pred_direct_junction
        )
        if self._has_road(direct, neighbor.id):
            layout = ConnectionLayout(
                at_end,
                self._neighbor_uses_end(neighbor, junction_id),
                direct_junction=True,
            )
            return _SideConnection(
                self.main,
                neighbor,
                _Connection(self.main, neighbor, layout),
                True,
            )

        if str(neighbor.road_type) == str(junction_id):
            # common junction: neighbor is a connecting road, main is its pre
            # or suc; the connection is created with the connecting road as
            # main road (as the connecting road's own factory does)
            if neighbor.predecessor and str(
                neighbor.predecessor.element_id
            ) == str(self.main.id):
                connecting_from_end = False
            elif neighbor.successor and str(
                neighbor.successor.element_id
            ) == str(self.main.id):
                connecting_from_end = True
            else:
                raise UndefinedRoadNetwork(
                    f"Connecting road {neighbor.id} is not linked to road "
                    f"{self.main.id}."
                )
            layout = ConnectionLayout(connecting_from_end, at_end)
            return _SideConnection(
                self.main,
                neighbor,
                _Connection(neighbor, self.main, layout),
                False,
            )

        raise UndefinedRoadNetwork(
            f"Road {neighbor.id} is neither in a direct junction with road "
            f"{self.main.id} nor a connecting road of junction {junction_id}."
        )

    def _create_for_connecting_road(self) -> RoadAdjuster:
        """Create the adjuster that places a connecting road.

        Returns
        -------
        RoadAdjuster
            a SimpleRoadAdjuster with both incoming roads

        Raises
        ------
        UndefinedRoadNetwork
            if the predecessor or the successor is missing
        """
        if self.pre is None or self.suc is None:
            raise UndefinedRoadNetwork(
                "Cannot determine both predecessor and successor for "
                f"connecting road {self.main.id}"
            )
        return SimpleRoadAdjuster(
            "planview",
            self.main,
            self.pre,
            self.suc,
            ConnectionLayout(False, self._check_road_link(self.pre, False)),
            ConnectionLayout(True, self._check_road_link(self.suc, True)),
        )

    @staticmethod
    def _links_to(link, neighbor: Road) -> bool:
        """Check whether a link is a road link to a road.

        Parameters
        ----------
        link : _Link or None
            the link
        neighbor : Road
            the road

        Returns
        -------
        bool
            True if link is a road link to neighbor
        """
        return (
            link is not None
            and link.element_type == ElementType.road
            and str(link.element_id) == str(neighbor.id)
        )

    def _check_road_link(self, neighbor: Road, at_end: bool) -> bool:
        """Check a road link between main and neighbor.

        Also find which end of the neighbor main connects to.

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
        """Check whether a direct junction dict lists a road.

        The dicts may use int or str keys.

        Parameters
        ----------
        direct_junction : dict
            pred_direct_junction or succ_direct_junction of a road
        road_id : int or str
            the road id

        Returns
        -------
        bool
            True if the road is listed
        """
        return (
            int(road_id) in direct_junction or str(road_id) in direct_junction
        )

    @staticmethod
    def _junction_id(link):
        """The id of the junction a link points to.

        Parameters
        ----------
        link : _Link or None
            the link

        Returns
        -------
        int or str or None
            the element id of the link, None if there is no link
        """
        return link.element_id if link is not None else None

    def _neighbor_uses_end(self, neighbor: Road, junction_id) -> bool:
        """Check which end of a neighbor connects to a direct junction.

        The neighbor's own direct junction dicts are used, with its successor
        link as fallback.

        Parameters
        ----------
        neighbor : Road
            the road in the direct junction with main
        junction_id : int or str or None
            the id of the junction

        Returns
        -------
        bool
            True if the neighbor connects with its end, False with its start
        """
        if self._has_road(neighbor.succ_direct_junction, self.main.id):
            return True
        if self._has_road(neighbor.pred_direct_junction, self.main.id):
            return False
        return bool(
            neighbor.successor
            and neighbor.successor.element_type == ElementType.junction
            and str(neighbor.successor.element_id) == str(junction_id)
        )

    def _layout(
        self, neighbor: Optional[Road], at_end: bool
    ) -> Optional[ConnectionLayout]:
        """How a neighbor meets one end of main.

        Parameters
        ----------
        neighbor : Road or None
            the neighbor
        at_end : bool
            True for the end of main, False for its start

        Returns
        -------
        ConnectionLayout or None
            the layout, None if there is no such connection
        """
        if not neighbor:
            return None
        direct = (
            self.main.succ_direct_junction
            if at_end
            else self.main.pred_direct_junction
        )
        if self._has_road(direct, neighbor.id):
            link = self.main.successor if at_end else self.main.predecessor
            return ConnectionLayout(
                at_end,
                self._neighbor_uses_end(neighbor, self._junction_id(link)),
                direct_junction=True,
            )
        link = self.main.successor if at_end else self.main.predecessor
        if not self._links_to(link, neighbor):
            return None
        return ConnectionLayout(
            at_end, self._check_road_link(neighbor, at_end)
        )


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
    roads : dict[str, Road]
        all roads of the network, keyed by str(road id)
    """

    def __init__(self, roads: dict[str, Road]):
        self.roads = roads

    def create_factories(self) -> list[BaseAdjusterFactory]:
        """Create one factory per road.

        Returns
        -------
        list[BaseAdjusterFactory]
            the factories, in the order of roads
        """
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
        """The road a link points to.

        Parameters
        ----------
        link : _Link or None
            the link

        Returns
        -------
        Road or None
            the road, None for no link, a junction link or a road outside
            the network
        """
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
        """The roads reached through the junction at one end of a road.

        Parameters
        ----------
        road : Road
            the road
        link : _Link or None
            its predecessor or successor link
        direct_junction : dict
            its pred_direct_junction or succ_direct_junction
        connecting_roads : dict[str, list[Road]]
            the connecting roads, by str(junction id)

        Returns
        -------
        list[Road]
            the roads of a direct junction and the connecting roads of a
            common junction that link to road; empty if link is not a
            junction link
        """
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
        """The road with an id.

        A link to a road outside the network is ignored.

        Parameters
        ----------
        road_id : int or str
            the id

        Returns
        -------
        Road or None
            the road, None if it is not part of the network
        """
        return self.roads.get(str(road_id))
