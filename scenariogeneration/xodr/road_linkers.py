from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Optional

import numpy as np
import pyclothoids as pcloth

from scenariogeneration.xodr.enumerations import ContactPoint, ElementType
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
from scenariogeneration.xodr.lane import Lane

if TYPE_CHECKING:
    # only for type hints: opendrive imports this module
    from scenariogeneration.xodr.opendrive import Road


def wrap_pi(angle):
    return angle % (2 * np.pi)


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
        s = _lanesection_local_s(self.neighbor_road, self._lanesection)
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
        s = _lanesection_local_s(road, lanesection)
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
        self.neighbor_point = None
        self.main_point = None
        self.main_from_end = None
        self.neighbor_from_end = None
        self.main_dir_change = None
        self.neighbor_dir_change = None
        self._offset_calc = None
        self._offset_def_sign = 1

    def main_pose_from_neighbor(self) -> tuple[float, float, float]:
        """The pose the main road gets from its neighbor, as passed to
        PlanView.set_start_point: with main_from_end the point is the main
        road's end point and the heading points back along the road."""
        x, y, h = getattr(self.neighbor.planview, self.neighbor_point)()
        offset_width = self._offset_calc.calc_lane_offset_for_neighbor()
        h = wrap_pi(h - self.main_dir_change)
        # offset perpendicular to the heading: sign*(-sin(h), cos(h))
        x = -self._offset_def_sign * offset_width * np.sin(h) + x
        y = self._offset_def_sign * offset_width * np.cos(h) + y
        return x, y, h

    def neighbor_pose_from_main(self) -> tuple[float, float, float]:
        """The pose the neighbor gets from the main road, as passed to
        PlanView.set_start_point: with neighbor_from_end the point is the
        neighbor's end point and the heading points back along the road."""
        x, y, h = getattr(self.main_road.planview, self.main_point)()
        offset_width = self._offset_calc.calc_lane_offset_for_neighbor()
        h = wrap_pi(h - self.neighbor_dir_change)
        # offset perpendicular to the heading: sign*(-sin(h), cos(h))
        x = -self._offset_def_sign * offset_width * np.sin(h) + x
        y = self._offset_def_sign * offset_width * np.cos(h) + y
        return x, y, h

    def adjust_main_from_neighbor(self):
        """Adjust the main road based on it's neighbor"""
        self.main_road.planview.set_start_point(
            *self.main_pose_from_neighbor()
        )
        self.main_road.planview.adjust_geometries(self.main_from_end)

    def adjust_neighbor(self):
        """Adjust the neighbor road based on the main road"""
        self.neighbor.planview.set_start_point(*self.neighbor_pose_from_main())
        self.neighbor.planview.adjust_geometries(self.neighbor_from_end)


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
        self._x = None
        self._y = None
        self._h = None
        self._left_lanes = None
        self._right_lanes = None
        self._center_roadmark = None

    def _setup(self): ...
    @property
    def x(self) -> float:

        if self._x is None:
            self._setup()
        return self._x

    @property
    def y(self) -> float:
        if self._y is None:
            self._setup()
        return self._y

    @property
    def h(self) -> float:
        if self._h is None:
            self._setup()
        return self._h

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
        return _lanesection_local_s(self.neighbor_road, lane_section)

    def _set_center_roadmark(self, lane_section):
        self._center_roadmark = self.neighbor_road.lanes.lanesections[
            lane_section
        ].centerlane.roadmark[0]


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

    @staticmethod
    def _first_placed(
        candidates: list[_AdjustableData],
    ) -> Optional[_AdjustableData]:
        for candidate in candidates:
            if candidate.neighbor_road.is_adjusted("planview"):
                return candidate
        return None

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
        clothoids = pcloth.SolveG2(
            self.predecessor_data.x,
            self.predecessor_data.y,
            self.predecessor_data.h,
            1 / 1000000000,
            self.successor_data.x,
            self.successor_data.y,
            self.successor_data.h,
            1 / 1000000000,
        )
        pv = PlanView(
            self.predecessor_data.x,
            self.predecessor_data.y,
            self.predecessor_data.h,
        )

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


class PrePreDirectAdjuster(_ConnectionAdjuster):
    def __init__(self, main_road: Road, neighbor: Road):
        super().__init__(main_road, neighbor)
        self.neighbor_point = "get_start_point"
        self.main_point = "get_start_point"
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
        self.neighbor_point = "get_end_point"
        self.main_point = "get_start_point"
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
        self.neighbor_point = "get_end_point"
        self.main_point = "get_end_point"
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
        self.neighbor_point = "get_start_point"
        self.main_point = "get_end_point"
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
        self.neighbor_point = "get_end_point"
        self.main_point = "get_end_point"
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
        self.neighbor_point = "get_start_point"
        self.main_point = "get_end_point"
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
        self.neighbor_point = "get_start_point"
        self.main_point = "get_start_point"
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
        self.neighbor_point = "get_end_point"
        self.main_point = "get_start_point"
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
        self._x, self._y, self._h = self.neighbor_road.planview.get_end_point()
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
        self._x, self._y, self._h = (
            self.neighbor_road.planview.get_start_point()
        )
        start_lane_section = 0
        self._h = self._h - np.pi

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
        self._x, self._y, self._h = self.neighbor_road.planview.get_end_point()
        end_lane_section = -1
        self._h = self._h - np.pi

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
        self._x, self._y, self._h = (
            self.neighbor_road.planview.get_start_point()
        )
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
    main_road : Road
        the road with the AdjustablePlanview
    neighbor_road : Road
        the road reached through the junction
    adjuster : _ConnectionAdjuster
        the adjuster for the connection between the two roads
    adjustable_is_main : bool
        True if main_road is the adjuster's main road
    at_end : bool
        True if the AdjustablePlanview connects with its end
    """

    def __init__(
        self,
        main_road: Road,
        neighbor_road: Road,
        adjuster: _ConnectionAdjuster,
        adjustable_is_main: bool,
        at_end: bool,
    ):
        super().__init__(main_road, neighbor_road)
        self._adjuster = adjuster
        self._adjustable_is_main = adjustable_is_main
        self._at_end = at_end

    def _setup(self):
        if self._adjustable_is_main:
            x, y, h = self._adjuster.main_pose_from_neighbor()
            from_end = self._adjuster.main_from_end
        else:
            x, y, h = self._adjuster.neighbor_pose_from_main()
            from_end = self._adjuster.neighbor_from_end
        if from_end != self._at_end:
            raise UndefinedRoadNetwork(
                f"Road {self.main_road.id} (AdjustablePlanview) and road "
                f"{self.neighbor_road.id} are not linked consistently through "
                "their junction."
            )
        if from_end:
            # set_start_point convention: the heading points back along the
            # road
            h = wrap_pi(h + np.pi)
        self._x, self._y, self._h = x, y, h
        self._left_lanes = []
        self._right_lanes = []


class BaseAdjusterFactory:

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
        # only used for AdjustablePlanview roads: the roads reached through a
        # junction at the start/end of main (direct junction roads and common
        # junction connecting roads)
        self.pre_junction_neighbors = pre_junction_neighbors or []
        self.suc_junction_neighbors = suc_junction_neighbors or []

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
            neighbors = (
                self.suc_junction_neighbors
                if at_end
                else self.pre_junction_neighbors
            )
            candidates = [
                self._junction_data(neighbor, at_end, link.element_id)
                for neighbor in neighbors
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

    def _junction_data(
        self, neighbor: Road, at_end: bool, junction_id
    ) -> AdjustableJunctionData:
        """Candidate for a road reached through a direct or common junction"""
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
            return AdjustableJunctionData(
                self.main,
                neighbor,
                cls(self.main, neighbor),
                adjustable_is_main=True,
                at_end=at_end,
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
                    f"{self.main.id} (AdjustablePlanview)."
                )
            return AdjustableJunctionData(
                self.main,
                neighbor,
                cls(neighbor, self.main),
                adjustable_is_main=False,
                at_end=at_end,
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

    def _create_pre_adjuster(self):
        if not self.pre:
            return None
        if self._has_road(self.main.pred_direct_junction, self.pre.id):
            if self._neighbor_uses_end(
                self.pre, self._junction_id(self.main.predecessor)
            ):
                return SucPreDirectAdjuster
            return PrePreDirectAdjuster

        if not self._links_to(self.main.predecessor, self.pre):
            return None
        if self._check_road_link(self.pre, at_end=False):
            return RoadPreAsSucAdjuster
        return RoadPreAsPreAdjuster

    def _create_suc_adjuster(self):
        if not self.suc:
            return None
        if self._has_road(self.main.succ_direct_junction, self.suc.id):
            if self._neighbor_uses_end(
                self.suc, self._junction_id(self.main.successor)
            ):
                return SucSucDirectAdjuster
            return PreSucDirectAdjuster
        if not self._links_to(self.main.successor, self.suc):
            return None
        if self._check_road_link(self.suc, at_end=True):
            return RoadSucAsSucAdjuster
        return RoadSucAsPreAdjuster

    def create_road_adjuster(self) -> RoadAdjuster:

        if isinstance(self.main.planview, AdjustablePlanview):
            return self._create_for_adjustable_planview()
        if self.main.road_type != -1:
            return self._create_for_connecting_road()

        pre_adjuster = self._create_pre_adjuster()
        suc_adjuster = self._create_suc_adjuster()
        return SimpleRoadAdjuster(
            "planview",
            self.main,
            self.pre,
            self.suc,
            pre_adjuster,
            suc_adjuster,
        )


class RoadBuilder:
    """Creates a BaseAdjusterFactory for every connection in a road network.

    Roads linked with ElementType.road get one factory with their predecessor
    and successor. Roads connected through direct junctions can have several
    neighbours on the same side, so every entry in pred_direct_junction /
    succ_direct_junction gets a factory of its own (main road plus that one
    neighbour). A road with an AdjustablePlanview gets one factory with all
    roads it can be created from, including those reached through a junction.

    Links to roads that are not in roads are ignored.

    Parameters
    ----------
    roads: dict[str, Road]
        all roads of the network, keyed by str(road id)
    """

    def __init__(self, roads: dict[str, Road]):
        self.roads = roads

    def create_road_adjusters(self) -> list[BaseAdjusterFactory]:
        road_adjusters = []
        for r_id, road in self.roads.items():
            pre = None
            suc = None
            if (
                road.successor
                and road.successor.element_type == ElementType.road
            ):
                suc = self._road(road.successor.element_id)
            if (
                road.predecessor
                and road.predecessor.element_type == ElementType.road
            ):
                pre = self._road(road.predecessor.element_id)
            if isinstance(road.planview, AdjustablePlanview):
                # always a factory, so a badly linked road raises instead of
                # never being created
                road_adjusters.append(
                    BaseAdjusterFactory(
                        road,
                        pre,
                        suc,
                        pre_junction_neighbors=self._junction_neighbors(
                            road, road.predecessor, road.pred_direct_junction
                        ),
                        suc_junction_neighbors=self._junction_neighbors(
                            road, road.successor, road.succ_direct_junction
                        ),
                    )
                )
                continue
            if pre or suc:
                road_adjusters.append(BaseAdjusterFactory(road, pre, suc))
            road_adjusters.extend(self._direct_junction_factories(road))

        return road_adjusters

    def _junction_neighbors(
        self, road: Road, link, direct_junction: dict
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
        for other in self.roads.values():
            if str(other.road_type) != str(link.element_id):
                continue
            if any(
                end is not None
                and end.element_type == ElementType.road
                and str(end.element_id) == str(road.id)
                for end in (other.predecessor, other.successor)
            ):
                neighbors.append(other)
        return neighbors

    def _direct_junction_factories(
        self, road: Road
    ) -> list[BaseAdjusterFactory]:
        """One factory per direct-junction neighbour of road."""
        factories = []
        for neighbor_id in road.pred_direct_junction:
            neighbor = self._road(neighbor_id)
            if neighbor is not None:
                factories.append(BaseAdjusterFactory(road, pre=neighbor))
        for neighbor_id in road.succ_direct_junction:
            neighbor = self._road(neighbor_id)
            if neighbor is not None:
                factories.append(BaseAdjusterFactory(road, suc=neighbor))
        return factories

    def _road(self, road_id) -> Optional[Road]:
        """The road with road_id, None if it is not part of the network
        (a link to a road outside the network is ignored, as before)"""
        return self.roads.get(str(road_id))
