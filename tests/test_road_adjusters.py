import scenariogeneration.xodr as xodr

from scenariogeneration.xodr.road_linkers import (
    BaseAdjusterFactory,
    RoadBuilder,
    # CalcOffsetSucSuc,
    # CalcOffsetPrePre,
    # CalcOffsetSucPre,
    # CalcOffsetPreSuc,
    AdjustablePreAsPreData,
    AdjustableSucAsPreData,
    AdjustablePreAsSucData,
    AdjustableSucAsSucData,
    PreSucDirectAdjuster,
)
from scenariogeneration.xodr.links import create_lane_links
import itertools

import pytest
import numpy as np


class TestPrePre:
    """<-pre-|-main->|-suc->"""

    @pytest.fixture
    def roads(self):
        pre = xodr.create_road(xodr.Line(10), 0)
        main = xodr.create_road(xodr.Line(10), 1)
        suc = xodr.create_road(xodr.Line(10), 2)
        pre.add_predecessor(xodr.ElementType.road, 1, xodr.ContactPoint.start)
        main.add_predecessor(xodr.ElementType.road, 0, xodr.ContactPoint.start)
        main.add_successor(xodr.ElementType.road, 2, xodr.ContactPoint.start)
        suc.add_predecessor(xodr.ElementType.road, 1, xodr.ContactPoint.end)
        return pre, main, suc

    @pytest.fixture
    def junction_roads(self):
        pre = xodr.create_road(xodr.Line(10), 0, left_lanes=2, right_lanes=2)
        main = xodr.create_road(
            xodr.Line(10), 1, road_type=100, right_lanes=0, left_lanes=1
        )
        suc = xodr.create_road(xodr.Line(10), 2, left_lanes=2, right_lanes=2)
        pre.add_predecessor(xodr.ElementType.junction, 100)
        main.add_predecessor(
            xodr.ElementType.road, 0, xodr.ContactPoint.start, lane_offset=1
        )
        main.add_successor(
            xodr.ElementType.road, 2, xodr.ContactPoint.start, lane_offset=-1
        )
        suc.add_predecessor(xodr.ElementType.junction, 100)
        pre.lane_offset_pred["1"] = -1
        suc.lane_offset_pred["1"] = 1
        return pre, main, suc

    def test_no_set_geom(self, roads):
        pre, main, suc = roads
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 0
        assert not main.is_adjusted("planview")
        assert not pre.is_adjusted("planview")
        assert not suc.is_adjusted("planview")

    def test_pre_set(self, roads):
        pre, main, suc = roads
        pre.planview.set_start_point(0, 0, -np.pi)
        pre.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 2

        np.testing.assert_almost_equal(
            main.planview.get_end_point(), (10, 0, 0)
        )
        np.testing.assert_almost_equal(
            main.planview.get_start_point(), (0, 0, 0)
        )
        np.testing.assert_almost_equal(
            suc.planview.get_start_point(), (10, 0, 0)
        )
        np.testing.assert_almost_equal(
            suc.planview.get_end_point(), (20, 0, 0)
        )

    def test_suc_set(self, roads):
        pre, main, suc = roads
        suc.planview.set_start_point(20, 0, 0)
        suc.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 2
        np.testing.assert_almost_equal(
            main.planview.get_end_point(), (20, 0, 0)
        )
        np.testing.assert_almost_equal(
            main.planview.get_start_point(), (10, 0, 0)
        )
        np.testing.assert_almost_equal(
            pre.planview.get_start_point(), (10, 0, np.pi)
        )
        np.testing.assert_almost_equal(
            pre.planview.get_end_point(), (0, 0, np.pi)
        )

    def test_main_set(self, roads):
        pre, main, suc = roads
        main.planview.set_start_point(10, 0, 0)
        main.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 2
        np.testing.assert_almost_equal(
            suc.planview.get_end_point(), (30, 0, 0)
        )
        np.testing.assert_almost_equal(
            suc.planview.get_start_point(), (20, 0, 0)
        )
        np.testing.assert_almost_equal(
            pre.planview.get_start_point(), (10, 0, np.pi)
        )
        np.testing.assert_almost_equal(
            pre.planview.get_end_point(), (0, 0, np.pi)
        )

    def test_only_pre(self, roads):
        pre, main, _ = roads
        pre.planview.set_start_point(0, 0, -np.pi)
        pre.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 1

        np.testing.assert_almost_equal(
            main.planview.get_end_point(), (10, 0, 0)
        )
        np.testing.assert_almost_equal(
            main.planview.get_start_point(), (0, 0, 0)
        )

    def test_junction_offset_pre_set(self, junction_roads):
        pre, main, suc = junction_roads
        pre.planview.set_start_point(10, 0, np.pi)
        pre.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 2

        np.testing.assert_almost_equal(
            main.planview.get_end_point(), (20, 3, 0)
        )
        np.testing.assert_almost_equal(
            main.planview.get_start_point(), (10, 3, 0)
        )
        np.testing.assert_almost_equal(
            suc.planview.get_start_point(), (20, 0, 0)
        )
        np.testing.assert_almost_equal(
            suc.planview.get_end_point(), (30, 0, 0)
        )

    def test_junction_offset_suc_set(self, junction_roads):
        pre, main, suc = junction_roads
        suc.planview.set_start_point(20, 0, 0)
        suc.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 2

        np.testing.assert_almost_equal(
            main.planview.get_end_point(), (20, 3, 0)
        )
        np.testing.assert_almost_equal(
            main.planview.get_start_point(), (10, 3, 0)
        )
        np.testing.assert_almost_equal(
            pre.planview.get_start_point(), (10, 0, np.pi)
        )
        np.testing.assert_almost_equal(
            pre.planview.get_end_point(), (0, 0, np.pi)
        )


class TestPreSuc:
    """<-pre-|-main->|<-suc-"""

    @pytest.fixture
    def roads(self):
        pre = xodr.create_road(xodr.Line(10), 0)
        main = xodr.create_road(xodr.Line(10), 1)
        suc = xodr.create_road(xodr.Line(10), 2)
        pre.add_predecessor(xodr.ElementType.road, 1, xodr.ContactPoint.start)
        main.add_predecessor(xodr.ElementType.road, 0, xodr.ContactPoint.start)
        main.add_successor(xodr.ElementType.road, 2, xodr.ContactPoint.end)
        suc.add_successor(xodr.ElementType.road, 1, xodr.ContactPoint.end)
        return pre, main, suc
    @pytest.fixture
    def junction_roads(self):
        pre = xodr.create_road(xodr.Line(10), 0, left_lanes=2, right_lanes=2)
        main = xodr.create_road(
            xodr.Line(10), 1, road_type=100, right_lanes=0, left_lanes=1
        )
        suc = xodr.create_road(xodr.Line(10), 2, left_lanes=2, right_lanes=2)
        pre.add_predecessor(xodr.ElementType.junction, 100)
        main.add_predecessor(
            xodr.ElementType.road, 0, xodr.ContactPoint.start, lane_offset=-1
        )
        main.add_successor(
            xodr.ElementType.road, 2, xodr.ContactPoint.end, lane_offset=1
        )
        suc.add_successor(xodr.ElementType.junction, 100)
        pre.lane_offset_pred["1"] = 1
        suc.lane_offset_pred["1"] = -1
        return pre, main, suc

    def test_no_set_geom(self, roads):
        pre, main, suc = roads
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 0
        assert not main.is_adjusted("planview")
        assert not pre.is_adjusted("planview")
        assert not suc.is_adjusted("planview")

    def test_pre_set(self, roads):
        pre, main, suc = roads
        pre.planview.set_start_point(0, 0, -np.pi)
        pre.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 2

        np.testing.assert_almost_equal(
            main.planview.get_end_point(), (10, 0, 0)
        )
        np.testing.assert_almost_equal(
            main.planview.get_start_point(), (0, 0, 0)
        )
        np.testing.assert_almost_equal(
            suc.planview.get_start_point(), (20, 0, np.pi)
        )
        np.testing.assert_almost_equal(
            suc.planview.get_end_point(), (10, 0, np.pi)
        )

    def test_suc_set(self, roads):
        pre, main, suc = roads
        suc.planview.set_start_point(30, 0, -np.pi)
        suc.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 2
        np.testing.assert_almost_equal(
            main.planview.get_end_point(), (20, 0, 0)
        )
        np.testing.assert_almost_equal(
            main.planview.get_start_point(), (10, 0, 0)
        )
        np.testing.assert_almost_equal(
            pre.planview.get_start_point(), (10, 0, np.pi)
        )
        np.testing.assert_almost_equal(
            pre.planview.get_end_point(), (0, 0, np.pi)
        )

    def test_main_set(self, roads):
        pre, main, suc = roads
        main.planview.set_start_point(10, 0, 0)
        main.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 2
        np.testing.assert_almost_equal(
            suc.planview.get_end_point(), (20, 0, np.pi)
        )
        np.testing.assert_almost_equal(
            suc.planview.get_start_point(), (30, 0, np.pi)
        )
        np.testing.assert_almost_equal(
            pre.planview.get_start_point(), (10, 0, np.pi)
        )
        np.testing.assert_almost_equal(
            pre.planview.get_end_point(), (0, 0, np.pi)
        )

    def test_junction_offset_pre_set(self, junction_roads):
        pre, main, suc = junction_roads
        pre.planview.set_start_point(10, 0, np.pi)
        pre.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 2

        np.testing.assert_almost_equal(
            main.planview.get_end_point(), (20, 3, 0)
        )
        np.testing.assert_almost_equal(
            main.planview.get_start_point(), (10, 3, 0)
        )
        np.testing.assert_almost_equal(
            suc.planview.get_start_point(), (30, 0, np.pi)
        )
        np.testing.assert_almost_equal(
            suc.planview.get_end_point(), (20, 0, np.pi)
        )

    def test_junction_offset_suc_set(self, junction_roads):
        pre, main, suc = junction_roads
        suc.planview.set_start_point(30, 0, np.pi)
        suc.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 2

        np.testing.assert_almost_equal(
            main.planview.get_end_point(), (20, 3, 0)
        )
        np.testing.assert_almost_equal(
            main.planview.get_start_point(), (10, 3, 0)
        )
        np.testing.assert_almost_equal(
            pre.planview.get_start_point(), (10, 0, np.pi)
        )
        np.testing.assert_almost_equal(
            pre.planview.get_end_point(), (0, 0, np.pi)
        )


class TestSucPre:
    """-pre->|-main->|-suc->"""

    @pytest.fixture
    def roads(self):
        pre = xodr.create_road(xodr.Line(10), 0)
        main = xodr.create_road(xodr.Line(10), 1)
        suc = xodr.create_road(xodr.Line(10), 2)
        pre.add_successor(xodr.ElementType.road, 1, xodr.ContactPoint.start)
        main.add_predecessor(xodr.ElementType.road, 0, xodr.ContactPoint.end)
        main.add_successor(xodr.ElementType.road, 2, xodr.ContactPoint.start)
        suc.add_predecessor(xodr.ElementType.road, 1, xodr.ContactPoint.end)
        return pre, main, suc

    @pytest.fixture
    def junction_roads(self):
        pre = xodr.create_road(xodr.Line(10), 0, left_lanes=2, right_lanes=2)
        main = xodr.create_road(
            xodr.Line(10), 1, road_type=100, right_lanes=0, left_lanes=1
        )
        suc = xodr.create_road(xodr.Line(10), 2, left_lanes=2, right_lanes=2)
        pre.add_successor(xodr.ElementType.junction, 100)
        main.add_predecessor(
            xodr.ElementType.road, 0, xodr.ContactPoint.end, lane_offset=-1
        )
        main.add_successor(
            xodr.ElementType.road, 2, xodr.ContactPoint.start, lane_offset=1
        )
        suc.add_predecessor(xodr.ElementType.junction, 100)
        pre.lane_offset_pred["1"] = 1
        suc.lane_offset_pred["1"] = -1
        return pre, main, suc
    def test_no_set_geom(self, roads):
        pre, main, suc = roads
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 0
        assert not main.is_adjusted("planview")
        assert not pre.is_adjusted("planview")
        assert not suc.is_adjusted("planview")

    def test_pre_set(self, roads):
        pre, main, suc = roads
        pre.planview.set_start_point(0, 0, 0)
        pre.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 2

        np.testing.assert_almost_equal(
            main.planview.get_end_point(), (20, 0, 0)
        )
        np.testing.assert_almost_equal(
            main.planview.get_start_point(), (10, 0, 0)
        )
        np.testing.assert_almost_equal(
            suc.planview.get_start_point(), (20, 0, 0)
        )
        np.testing.assert_almost_equal(
            suc.planview.get_end_point(), (30, 0, 0)
        )

    def test_suc_set(self, roads):
        pre, main, suc = roads
        suc.planview.set_start_point(20, 0, 0)
        suc.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 2
        np.testing.assert_almost_equal(
            main.planview.get_end_point(), (20, 0, 0)
        )
        np.testing.assert_almost_equal(
            main.planview.get_start_point(), (10, 0, 0)
        )
        np.testing.assert_almost_equal(
            pre.planview.get_start_point(), (0, 0, 0)
        )
        np.testing.assert_almost_equal(
            pre.planview.get_end_point(), (10, 0, 0)
        )

    def test_main_set(self, roads):
        pre, main, suc = roads
        main.planview.set_start_point(10, 0, 0)
        main.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 2
        np.testing.assert_almost_equal(
            suc.planview.get_end_point(), (30, 0, 0)
        )
        np.testing.assert_almost_equal(
            suc.planview.get_start_point(), (20, 0, 0)
        )
        np.testing.assert_almost_equal(
            pre.planview.get_start_point(), (0, 0, 0)
        )
        np.testing.assert_almost_equal(
            pre.planview.get_end_point(), (10, 0, 0)
        )

    def test_junction_offset_pre_set(self, junction_roads):
        pre, main, suc = junction_roads
        pre.planview.set_start_point(0, 0, 0)
        pre.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 2

        np.testing.assert_almost_equal(
            main.planview.get_end_point(), (20, 3, 0)
        )
        np.testing.assert_almost_equal(
            main.planview.get_start_point(), (10, 3, 0)
        )
        np.testing.assert_almost_equal(
            suc.planview.get_start_point(), (20, 0, 0)
        )
        np.testing.assert_almost_equal(
            suc.planview.get_end_point(), (30, 0, 0)
        )

    def test_junction_offset_suc_set(self, junction_roads):
        pre, main, suc = junction_roads
        suc.planview.set_start_point(20, 0, 0)
        suc.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 2

        np.testing.assert_almost_equal(
            main.planview.get_end_point(), (20, 3, 0)
        )
        np.testing.assert_almost_equal(
            main.planview.get_start_point(), (10, 3, 0)
        )
        np.testing.assert_almost_equal(
            pre.planview.get_start_point(), (0, 0, 0)
        )
        np.testing.assert_almost_equal(
            pre.planview.get_end_point(), (10, 0, 0)
        )


class TestSucSuc:
    """-pre->|-main->|<-suc-"""

    @pytest.fixture
    def roads(self):
        pre = xodr.create_road(xodr.Line(10), 0)
        main = xodr.create_road(xodr.Line(10), 1)
        suc = xodr.create_road(xodr.Line(10), 2)
        pre.add_successor(xodr.ElementType.road, 1, xodr.ContactPoint.start)
        main.add_predecessor(xodr.ElementType.road, 0, xodr.ContactPoint.end)
        main.add_successor(xodr.ElementType.road, 2, xodr.ContactPoint.end)
        suc.add_successor(xodr.ElementType.road, 1, xodr.ContactPoint.end)
        return pre, main, suc

    @pytest.fixture
    def junction_roads(self):
        pre = xodr.create_road(xodr.Line(10), 0, left_lanes=2, right_lanes=2)
        main = xodr.create_road(
            xodr.Line(10), 1, road_type=100, right_lanes=0, left_lanes=1
        )
        suc = xodr.create_road(xodr.Line(10), 2, left_lanes=2, right_lanes=2)
        pre.add_successor(xodr.ElementType.junction, 100)
        main.add_predecessor(
            xodr.ElementType.road, 0, xodr.ContactPoint.end, lane_offset=1
        )
        main.add_successor(
            xodr.ElementType.road, 2, xodr.ContactPoint.end, lane_offset=-1
        )
        suc.add_successor(xodr.ElementType.junction, 100)
        pre.lane_offset_suc["1"] = -1
        suc.lane_offset_suc["1"] = 1
        return pre, main, suc

    def test_no_set_geom(self, roads):
        pre, main, suc = roads
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 0
        assert not main.is_adjusted("planview")
        assert not pre.is_adjusted("planview")
        assert not suc.is_adjusted("planview")

    def test_pre_set(self, roads):
        pre, main, suc = roads
        pre.planview.set_start_point(0, 0, 0)
        pre.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 2

        np.testing.assert_almost_equal(
            main.planview.get_end_point(), (20, 0, 0)
        )
        np.testing.assert_almost_equal(
            main.planview.get_start_point(), (10, 0, 0)
        )
        np.testing.assert_almost_equal(
            suc.planview.get_start_point(), (30, 0, np.pi)
        )
        np.testing.assert_almost_equal(
            suc.planview.get_end_point(), (20, 0, np.pi)
        )

    def test_suc_set(self, roads):
        pre, main, suc = roads
        suc.planview.set_start_point(20, 0, np.pi)
        suc.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 2
        np.testing.assert_almost_equal(
            main.planview.get_end_point(), (10, 0, 0)
        )
        np.testing.assert_almost_equal(
            main.planview.get_start_point(), (0, 0, 0)
        )
        np.testing.assert_almost_equal(
            pre.planview.get_start_point(), (-10, 0, 0)
        )
        np.testing.assert_almost_equal(pre.planview.get_end_point(), (0, 0, 0))

    def test_main_set(self, roads):
        pre, main, suc = roads
        main.planview.set_start_point(10, 0, 0)
        main.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 2
        np.testing.assert_almost_equal(
            suc.planview.get_end_point(), (20, 0, np.pi)
        )
        np.testing.assert_almost_equal(
            suc.planview.get_start_point(), (30, 0, np.pi)
        )
        np.testing.assert_almost_equal(
            pre.planview.get_start_point(), (0, 0, 0)
        )
        np.testing.assert_almost_equal(
            pre.planview.get_end_point(), (10, 0, 0)
        )

    def test_junction_offset_pre_set(self, junction_roads):
        pre, main, suc = junction_roads
        pre.planview.set_start_point(0, 0, 0)
        pre.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 2

        np.testing.assert_almost_equal(
            main.planview.get_end_point(), (20, 3, 0)
        )
        np.testing.assert_almost_equal(
            main.planview.get_start_point(), (10, 3, 0)
        )
        np.testing.assert_almost_equal(
            suc.planview.get_start_point(), (30, 0, np.pi)
        )
        np.testing.assert_almost_equal(
            suc.planview.get_end_point(), (20, 0, np.pi)
        )

    def test_junction_offset_suc_set(self, junction_roads):
        pre, main, suc = junction_roads
        suc.planview.set_start_point(30, 0, np.pi)
        suc.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 2

        np.testing.assert_almost_equal(
            main.planview.get_end_point(), (20, 3, 0)
        )
        np.testing.assert_almost_equal(
            main.planview.get_start_point(), (10, 3, 0)
        )
        np.testing.assert_almost_equal(
            pre.planview.get_start_point(), (0, 0, 0)
        )
        np.testing.assert_almost_equal(
            pre.planview.get_end_point(), (10, 0, 0)
        )


class TestAdjustablePlanView:


    @pytest.fixture
    def roads_suc_pre(self):
        """-pre->|-adjustable->|-suc->"""
        pre = xodr.create_road(xodr.Line(10), 0)
        main = xodr.create_road(xodr.AdjustablePlanview(), 1)
        suc = xodr.create_road(xodr.Line(10), 2)
        pre.add_successor(xodr.ElementType.road, 1, xodr.ContactPoint.start)
        main.add_predecessor(xodr.ElementType.road, 0, xodr.ContactPoint.end)
        main.add_successor(xodr.ElementType.road, 2, xodr.ContactPoint.start)
        suc.add_predecessor(xodr.ElementType.road, 1, xodr.ContactPoint.end)
        return pre, main, suc

    @pytest.fixture
    def roads_pre_pre(self):
        """<-pre-|-adjustable->|-suc->"""
        pre = xodr.create_road(xodr.Line(10), 0)
        main = xodr.create_road(xodr.AdjustablePlanview(), 1)
        suc = xodr.create_road(xodr.Line(10), 2)
        pre.add_predecessor(xodr.ElementType.road, 1, xodr.ContactPoint.start)
        main.add_predecessor(xodr.ElementType.road, 0, xodr.ContactPoint.start)
        main.add_successor(xodr.ElementType.road, 2, xodr.ContactPoint.start)
        suc.add_predecessor(xodr.ElementType.road, 1, xodr.ContactPoint.end)
        return pre, main, suc


    @pytest.fixture
    def roads_pre_suc(self):
        """<-pre-|-adjustable->|<-suc-"""
        pre = xodr.create_road(xodr.Line(10), 0)
        main = xodr.create_road(xodr.AdjustablePlanview(), 1)
        suc = xodr.create_road(xodr.Line(10), 2)
        pre.add_predecessor(xodr.ElementType.road, 1, xodr.ContactPoint.start)
        main.add_predecessor(xodr.ElementType.road, 0, xodr.ContactPoint.start)
        main.add_successor(xodr.ElementType.road, 2, xodr.ContactPoint.end)
        suc.add_successor(xodr.ElementType.road, 1, xodr.ContactPoint.end)
        return pre, main, suc

    @pytest.fixture
    def roads_suc_suc(self):
        """-pre->|-adjustable->|<-suc-"""
        pre = xodr.create_road(xodr.Line(10), 0)
        main = xodr.create_road(xodr.AdjustablePlanview(), 1)
        suc = xodr.create_road(xodr.Line(10), 2)
        pre.add_successor(xodr.ElementType.road, 1, xodr.ContactPoint.start)
        main.add_predecessor(xodr.ElementType.road, 0, xodr.ContactPoint.end)
        main.add_successor(xodr.ElementType.road, 2, xodr.ContactPoint.end)
        suc.add_successor(xodr.ElementType.road, 1, xodr.ContactPoint.end)
        return pre, main, suc



    @pytest.mark.parametrize("roads", [
        'roads_suc_suc',
        'roads_pre_suc',
        'roads_suc_pre',
        'roads_pre_pre',
    ])
    def test_adjustable_planview_not_both_set(self, request, roads):
        pre, main, suc = request.getfixturevalue(roads)
        suc.planview.set_start_point(10, 0, 0)
        suc.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 0

    @pytest.mark.parametrize("roads,expected_pre_type,expected_suc_type", [
        ('roads_suc_suc',AdjustablePreAsSucData,AdjustableSucAsSucData),
        ('roads_pre_suc',AdjustablePreAsPreData,AdjustableSucAsSucData),
        ('roads_suc_pre',AdjustablePreAsSucData,AdjustableSucAsPreData),
        ('roads_pre_pre',AdjustablePreAsPreData,AdjustableSucAsPreData),
    ])
    def test_adjustable_planview_both_set(self, request, roads,expected_pre_type,expected_suc_type):
        pre, main, suc = request.getfixturevalue(roads)
        pre.planview.set_start_point(0, 0, 0)
        pre.planview.adjust_geometries()
        suc.planview.set_start_point(40, 0, 0)
        suc.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 1
        assert not isinstance(main.planview, xodr.AdjustablePlanview)
        assert isinstance(adjuster.predecessor_data,expected_pre_type)
        assert isinstance(adjuster.successor_data,expected_suc_type)

    def test_adjustable_suc_suc(self, roads_suc_suc):
        pre, main, suc = roads_suc_suc
        pre.planview.set_start_point(0, 0, 0)
        pre.planview.adjust_geometries()
        suc.planview.set_start_point(40, 0, np.pi)
        suc.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 1
        np.testing.assert_almost_equal(
            main.planview.get_start_point(), (10, 0, 0)
        )
        np.testing.assert_almost_equal(
            main.planview.get_end_point(), (30, 0, 0)
        )

    def test_adjustable_suc_pre(self, roads_suc_pre):
        pre, main, suc = roads_suc_pre
        pre.planview.set_start_point(0, 0, 0)
        pre.planview.adjust_geometries()
        suc.planview.set_start_point(40, 0, 0)
        suc.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 1
        np.testing.assert_almost_equal(
            main.planview.get_start_point(), (10, 0, 0)
        )
        np.testing.assert_almost_equal(
            main.planview.get_end_point(), (40, 0, 0)
        )


    def test_adjustable_pre_suc(self, roads_pre_suc):
        pre, main, suc = roads_pre_suc
        pre.planview.set_start_point(10, 0, np.pi)
        pre.planview.adjust_geometries()
        suc.planview.set_start_point(40, 0, np.pi)
        suc.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 1
        np.testing.assert_almost_equal(
            main.planview.get_start_point(), (10, 0, 0)
        )
        np.testing.assert_almost_equal(
            main.planview.get_end_point(), (30, 0, 0)
        )


    def test_adjustable_pre_pre(self, roads_pre_pre):
        pre, main, suc = roads_pre_pre
        pre.planview.set_start_point(10, 0, np.pi)
        pre.planview.adjust_geometries()
        suc.planview.set_start_point(30, 0, 0)
        suc.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjuster()
        assert adjuster.adjust_roads() == 1
        np.testing.assert_almost_equal(
            main.planview.get_start_point(), (10, 0, 0)
        )
        np.testing.assert_almost_equal(
            main.planview.get_end_point(), (30, 0, 0)
        )

    def test_adjustable_already_adjusted(self, roads_suc_pre):
        pre, main, suc = roads_suc_pre
        pre.planview.set_start_point(0, 0, 0)
        pre.planview.adjust_geometries()
        suc.planview.set_start_point(40, 0, 0)
        suc.planview.adjust_geometries()
        adjuster = BaseAdjusterFactory(main, pre, suc).create_road_adjuster()
        assert adjuster.adjust_roads() == 1
        # second call must not rebuild the road or count it again
        assert adjuster.adjust_roads() == 0

    def test_adjustable_lanes_from_neighbors_without_center_roadmark(self):
        pre = xodr.create_road(xodr.Line(10), 0, left_lanes=2, right_lanes=1)
        main = xodr.create_road(
            xodr.AdjustablePlanview(),
            1,
            left_lanes=None,
            right_lanes=None,
            center_road_mark=None,
        )
        suc = xodr.create_road(xodr.Line(10), 2, left_lanes=2, right_lanes=1)
        pre.add_successor(xodr.ElementType.road, 1, xodr.ContactPoint.start)
        main.add_predecessor(xodr.ElementType.road, 0, xodr.ContactPoint.end)
        main.add_successor(xodr.ElementType.road, 2, xodr.ContactPoint.start)
        suc.add_predecessor(xodr.ElementType.road, 1, xodr.ContactPoint.end)
        pre.planview.set_start_point(0, 0, 0)
        pre.planview.adjust_geometries()
        suc.planview.set_start_point(40, 5, 0)
        suc.planview.adjust_geometries()
        adjuster = BaseAdjusterFactory(main, pre, suc).create_road_adjuster()
        assert adjuster.adjust_roads() == 1
        lanesection = main.lanes.lanesections[0]
        assert len(lanesection.leftlanes) == 2
        assert len(lanesection.rightlanes) == 1
        # center roadmark is taken from the predecessor
        assert (
            lanesection.centerlane.roadmark[0]
            == pre.lanes.lanesections[-1].centerlane.roadmark[0]
        )

    @pytest.mark.parametrize("missing", ["pre", "suc"])
    def test_adjustable_missing_neighbor(self, roads_suc_pre, missing):
        pre, main, suc = roads_suc_pre
        if missing == "pre":
            factory = BaseAdjusterFactory(main, None, suc)
        else:
            factory = BaseAdjusterFactory(main, pre, None)
        with pytest.raises(xodr.UndefinedRoadNetwork):
            factory.create_road_adjuster()

    def test_adjustable_neighbor_not_linked_back(self):
        pre = xodr.create_road(xodr.Line(10), 0)
        main = xodr.create_road(xodr.AdjustablePlanview(), 1)
        suc = xodr.create_road(xodr.Line(10), 2)
        main.add_predecessor(xodr.ElementType.road, 0, xodr.ContactPoint.end)
        main.add_successor(xodr.ElementType.road, 2, xodr.ContactPoint.start)
        suc.add_predecessor(xodr.ElementType.road, 1, xodr.ContactPoint.end)
        # pre has no link to main
        with pytest.raises(xodr.UndefinedRoadNetwork):
            BaseAdjusterFactory(main, pre, suc).create_road_adjuster()

    def test_full_network_with_adjustable(self, roads_suc_pre):
        """pre and suc are fixed, the normal roads must not try to move the
        AdjustablePlanview, and the adjustable road is created once."""
        pre, main, suc = roads_suc_pre
        pre.planview.set_start_point(0, 0, 0)
        pre.planview.adjust_geometries()
        suc.planview.set_start_point(40, 5, 0)
        suc.planview.adjust_geometries()
        roads = {"0": pre, "1": main, "2": suc}
        adjusters = [
            f.create_road_adjuster()
            for f in RoadBuilder(roads).create_road_adjusters()
        ]
        assert sum(a.adjust_roads() for a in adjusters) == 1
        assert sum(a.adjust_roads() for a in adjusters) == 0
        np.testing.assert_almost_equal(
            main.planview.get_start_point(), (10, 0, 0)
        )
        np.testing.assert_almost_equal(
            main.planview.get_end_point()[:2], (40, 5)
        )


class TestBuilder:
    def test_connecting_road_not_linked_back(self):
        pre = xodr.create_road(xodr.Line(10), 0)
        main = xodr.create_road(xodr.Line(10), 1, road_type=100)
        suc = xodr.create_road(xodr.Line(10), 2)
        pre.add_predecessor(xodr.ElementType.junction, 100)
        main.add_predecessor(xodr.ElementType.road, 0, xodr.ContactPoint.start)
        main.add_successor(xodr.ElementType.road, 2, xodr.ContactPoint.start)
        # suc is not linked to junction 100
        with pytest.raises(xodr.UndefinedRoadNetwork):
            BaseAdjusterFactory(main, pre, suc).create_road_adjuster()


    def test_create_road_adjuster_normal_roads(self):
        pre = xodr.create_road(xodr.Line(10), 0)
        main = xodr.create_road(xodr.Line(10), 1)
        suc = xodr.create_road(xodr.Line(10), 2)
        pre.add_predecessor(xodr.ElementType.road, 1, xodr.ContactPoint.start)
        main.add_predecessor(xodr.ElementType.road, 0, xodr.ContactPoint.start)
        main.add_successor(xodr.ElementType.road, 2, xodr.ContactPoint.start)
        suc.add_predecessor(xodr.ElementType.road, 1, xodr.ContactPoint.end)

        builder = RoadBuilder({"0": pre, "1": main, "2": suc})
        roadfactories = builder.create_road_adjusters()
        assert roadfactories[0].main.id == pre.id
        assert roadfactories[0].pre.id == main.id

        assert roadfactories[1].pre.id == pre.id
        assert roadfactories[1].main.id == main.id
        assert roadfactories[1].suc.id == suc.id

        assert roadfactories[2].main.id == suc.id
        assert roadfactories[2].pre.id == main.id

    def test_create_road_adjuster_junction(self):
        pre = xodr.create_road(xodr.Line(10), 0)
        main = xodr.create_road(xodr.Line(10), 1, road_type=100)
        suc = xodr.create_road(xodr.Line(10), 2)
        pre.add_predecessor(xodr.ElementType.junction, 100)
        main.add_predecessor(xodr.ElementType.road, 0, xodr.ContactPoint.start)
        main.add_successor(xodr.ElementType.road, 2, xodr.ContactPoint.start)
        suc.add_predecessor(xodr.ElementType.junction, 100)

        builder = RoadBuilder({"0": pre, "1": main, "2": suc})
        roadfactories = builder.create_road_adjusters()
        assert roadfactories[0].pre.id == pre.id
        assert roadfactories[0].main.id == main.id
        assert roadfactories[0].suc.id == suc.id

    def test_create_road_adjuster_adjustable_planview(self):
        pre = xodr.create_road(xodr.Line(10), 0)
        main = xodr.create_road(xodr.AdjustablePlanview(), 1)
        suc = xodr.create_road(xodr.Line(10), 2)
        pre.add_predecessor(xodr.ElementType.road, 1, xodr.ContactPoint.start)
        main.add_predecessor(xodr.ElementType.road, 0, xodr.ContactPoint.start)
        main.add_successor(xodr.ElementType.road, 2, xodr.ContactPoint.start)
        suc.add_predecessor(xodr.ElementType.road, 1, xodr.ContactPoint.end)

        builder = RoadBuilder({"0": pre, "1": main, "2": suc})
        roadfactories = builder.create_road_adjusters()
        assert roadfactories[0].main.id == pre.id
        assert roadfactories[0].pre.id == main.id

        assert roadfactories[1].pre.id == pre.id
        assert roadfactories[1].main.id == main.id
        assert roadfactories[1].suc.id == suc.id

        assert roadfactories[2].main.id == suc.id
        assert roadfactories[2].pre.id == main.id




class TestAdjustersWithOffsets():
    start_x = 0
    start_y = 0
    start_h = 0
    def create_odr(self,pre,suc,main):
        odr = xodr.OpenDrive("my road")
        odr.add_road(pre)
        odr.add_road(suc)
        odr.add_road(main)

        road_builder = RoadBuilder(odr.roads)
        roads_adjusted = 1
        factories = road_builder.create_road_adjusters()
        adjusters = [x.create_road_adjuster() for x in factories]
        while roads_adjusted < len(odr.roads):
            for r in adjusters:
                roads_adjusted += r.adjust_roads()
        return odr


    def get_roads_right_conn(self):
        pre = xodr.create_road(xodr.Line(10), 0, left_lanes=2, right_lanes=2)
        main = xodr.create_road(
            xodr.Line(10), 1, road_type=100, right_lanes=1, left_lanes=0
        )
        suc = xodr.create_road(xodr.Line(20), 2, left_lanes=2, right_lanes=2)
        return pre,main,suc

    def prepre_suc_set_right_conn(self):
        pre,main,suc = self.get_roads_right_conn()

        pre.add_predecessor(xodr.ElementType.junction, 100)
        main.add_predecessor(
            xodr.ElementType.road, 0, xodr.ContactPoint.start, lane_offset=1
        )
        main.add_successor(
            xodr.ElementType.road, 2, xodr.ContactPoint.start, lane_offset=-1
        )
        suc.add_predecessor(xodr.ElementType.junction, 100)
        pre.lane_offset_pred["1"] = -1
        suc.lane_offset_pred["1"] = 1
        suc.planview.set_start_point(self.start_x,self.start_y,self.start_h)
        suc.planview.adjust_geometries()
        return self.create_odr(pre,suc,main)

    def prepre_pre_set_right_conn(self):
        pre,main,suc = self.get_roads_right_conn()
        pre.add_predecessor(xodr.ElementType.junction, 100)
        main.add_predecessor(
            xodr.ElementType.road, 0, xodr.ContactPoint.start, lane_offset=1
        )
        main.add_successor(
            xodr.ElementType.road, 2, xodr.ContactPoint.start, lane_offset=-1
        )
        suc.add_predecessor(xodr.ElementType.junction, 100)
        pre.lane_offset_pred["1"] = -1
        suc.lane_offset_pred["1"] = 1

        pre.planview.set_start_point(self.start_x,self.start_y,self.start_h)
        pre.planview.adjust_geometries()
        return self.create_odr(pre,suc,main)

    def presuc_suc_set_right_conn(self):
        pre,main,suc = self.get_roads_right_conn()
        pre.add_predecessor(xodr.ElementType.junction, 100)
        main.add_predecessor(
            xodr.ElementType.road, 0, xodr.ContactPoint.start, lane_offset=-1
        )
        main.add_successor(
            xodr.ElementType.road, 2, xodr.ContactPoint.end, lane_offset=1
        )
        suc.add_successor(xodr.ElementType.junction, 100)
        pre.lane_offset_pred["1"] = 1
        suc.lane_offset_pred["1"] = -1
        suc.planview.set_start_point(self.start_x,self.start_y,self.start_h)
        suc.planview.adjust_geometries()
        return self.create_odr(pre,suc,main)


    def presuc_pre_set_right_conn(self):
        pre,main,suc = self.get_roads_right_conn()
        pre.add_predecessor(xodr.ElementType.junction, 100)
        main.add_predecessor(
            xodr.ElementType.road, 0, xodr.ContactPoint.start, lane_offset=-1
        )
        main.add_successor(
            xodr.ElementType.road, 2, xodr.ContactPoint.end, lane_offset=1
        )
        suc.add_successor(xodr.ElementType.junction, 100)
        pre.lane_offset_pred["1"] = 1
        suc.lane_offset_pred["1"] = -1
        pre.planview.set_start_point(self.start_x,self.start_y,self.start_h)
        pre.planview.adjust_geometries()
        return self.create_odr(pre,suc,main)

    def sucpre_suc_set_right_conn(self):
        pre,main,suc = self.get_roads_right_conn()
        pre.add_successor(xodr.ElementType.junction, 100)
        main.add_predecessor(
            xodr.ElementType.road, 0, xodr.ContactPoint.end, lane_offset=-1
        )
        main.add_successor(
            xodr.ElementType.road, 2, xodr.ContactPoint.start, lane_offset=1
        )
        suc.add_predecessor(xodr.ElementType.junction, 100)
        pre.lane_offset_pred["1"] = 1
        suc.lane_offset_pred["1"] = -1
        suc.planview.set_start_point(self.start_x,self.start_y,self.start_h)
        suc.planview.adjust_geometries()
        return self.create_odr(pre,suc,main)

    def sucpre_pre_set_right_conn(self):
        pre,main,suc = self.get_roads_right_conn()
        pre.add_successor(xodr.ElementType.junction, 100)
        main.add_predecessor(
            xodr.ElementType.road, 0, xodr.ContactPoint.end, lane_offset=-1
        )
        main.add_successor(
            xodr.ElementType.road, 2, xodr.ContactPoint.start, lane_offset=1
        )
        suc.add_predecessor(xodr.ElementType.junction, 100)
        pre.lane_offset_pred["1"] = 1
        suc.lane_offset_pred["1"] = -1
        pre.planview.set_start_point(self.start_x,self.start_y,self.start_h)
        pre.planview.adjust_geometries()
        return self.create_odr(pre,suc,main)

    def sucsuc_suc_set_right_conn(self):
        pre,main,suc = self.get_roads_right_conn()
        pre.add_successor(xodr.ElementType.junction, 100)
        main.add_predecessor(
            xodr.ElementType.road, 0, xodr.ContactPoint.end, lane_offset=1
        )
        main.add_successor(
            xodr.ElementType.road, 2, xodr.ContactPoint.end, lane_offset=-1
        )
        suc.add_successor(xodr.ElementType.junction, 100)
        pre.lane_offset_suc["1"] = -1
        suc.lane_offset_suc["1"] = 1
        suc.planview.set_start_point(self.start_x,self.start_y,self.start_h)
        suc.planview.adjust_geometries()
        return self.create_odr(pre,suc,main)

    def sucsuc_pre_set_right_conn(self):
        pre,main,suc = self.get_roads_right_conn()
        pre.add_successor(xodr.ElementType.junction, 100)
        main.add_predecessor(
            xodr.ElementType.road, 0, xodr.ContactPoint.end, lane_offset=1
        )
        main.add_successor(
            xodr.ElementType.road, 2, xodr.ContactPoint.end, lane_offset=-1
        )
        suc.add_successor(xodr.ElementType.junction, 100)
        pre.lane_offset_suc["1"] = -1
        suc.lane_offset_suc["1"] = 1
        pre.planview.set_start_point(self.start_x,self.start_y,self.start_h)
        pre.planview.adjust_geometries()
        return self.create_odr(pre,suc,main)




    def get_roads_left_conn(self):
        pre = xodr.create_road(xodr.Line(10), 0, left_lanes=2, right_lanes=2)
        main = xodr.create_road(
            xodr.Line(10), 1, road_type=100, right_lanes=0, left_lanes=1
        )
        suc = xodr.create_road(xodr.Line(20), 2, left_lanes=2, right_lanes=2)
        return pre,main,suc

    def prepre_suc_set_left_conn(self):
        pre,main,suc = self.get_roads_left_conn()

        pre.add_predecessor(xodr.ElementType.junction, 100)
        main.add_predecessor(
            xodr.ElementType.road, 0, xodr.ContactPoint.start, lane_offset=1
        )
        main.add_successor(
            xodr.ElementType.road, 2, xodr.ContactPoint.start, lane_offset=-1
        )
        suc.add_predecessor(xodr.ElementType.junction, 100)
        pre.lane_offset_pred["1"] = -1
        suc.lane_offset_pred["1"] = 1
        suc.planview.set_start_point(self.start_x,self.start_y,self.start_h)
        suc.planview.adjust_geometries()
        return self.create_odr(pre,suc,main)

    def prepre_pre_set_left_conn(self):
        pre,main,suc = self.get_roads_left_conn()
        pre.add_predecessor(xodr.ElementType.junction, 100)
        main.add_predecessor(
            xodr.ElementType.road, 0, xodr.ContactPoint.start, lane_offset=1
        )
        main.add_successor(
            xodr.ElementType.road, 2, xodr.ContactPoint.start, lane_offset=-1
        )
        suc.add_predecessor(xodr.ElementType.junction, 100)
        pre.lane_offset_pred["1"] = -1
        suc.lane_offset_pred["1"] = 1

        pre.planview.set_start_point(self.start_x,self.start_y,self.start_h)
        pre.planview.adjust_geometries()
        return self.create_odr(pre,suc,main)

    def presuc_suc_set_left_conn(self):
        pre,main,suc = self.get_roads_left_conn()
        pre.add_predecessor(xodr.ElementType.junction, 100)
        main.add_predecessor(
            xodr.ElementType.road, 0, xodr.ContactPoint.start, lane_offset=-1
        )
        main.add_successor(
            xodr.ElementType.road, 2, xodr.ContactPoint.end, lane_offset=1
        )
        suc.add_successor(xodr.ElementType.junction, 100)
        pre.lane_offset_pred["1"] = 1
        suc.lane_offset_pred["1"] = -1
        suc.planview.set_start_point(self.start_x,self.start_y,self.start_h)
        suc.planview.adjust_geometries()
        return self.create_odr(pre,suc,main)


    def presuc_pre_set_left_conn(self):
        pre,main,suc = self.get_roads_left_conn()
        pre.add_predecessor(xodr.ElementType.junction, 100)
        main.add_predecessor(
            xodr.ElementType.road, 0, xodr.ContactPoint.start, lane_offset=-1
        )
        main.add_successor(
            xodr.ElementType.road, 2, xodr.ContactPoint.end, lane_offset=1
        )
        suc.add_successor(xodr.ElementType.junction, 100)
        pre.lane_offset_pred["1"] = 1
        suc.lane_offset_pred["1"] = -1
        pre.planview.set_start_point(self.start_x,self.start_y,self.start_h)
        pre.planview.adjust_geometries()
        return self.create_odr(pre,suc,main)

    def sucpre_suc_set_left_conn(self):
        pre,main,suc = self.get_roads_left_conn()
        pre.add_successor(xodr.ElementType.junction, 100)
        main.add_predecessor(
            xodr.ElementType.road, 0, xodr.ContactPoint.end, lane_offset=-1
        )
        main.add_successor(
            xodr.ElementType.road, 2, xodr.ContactPoint.start, lane_offset=1
        )
        suc.add_predecessor(xodr.ElementType.junction, 100)
        pre.lane_offset_pred["1"] = 1
        suc.lane_offset_pred["1"] = -1
        suc.planview.set_start_point(self.start_x,self.start_y,self.start_h)
        suc.planview.adjust_geometries()
        return self.create_odr(pre,suc,main)

    def sucpre_pre_set_left_conn(self):
        pre,main,suc = self.get_roads_left_conn()
        pre.add_successor(xodr.ElementType.junction, 100)
        main.add_predecessor(
            xodr.ElementType.road, 0, xodr.ContactPoint.end, lane_offset=-1
        )
        main.add_successor(
            xodr.ElementType.road, 2, xodr.ContactPoint.start, lane_offset=1
        )
        suc.add_predecessor(xodr.ElementType.junction, 100)
        pre.lane_offset_pred["1"] = 1
        suc.lane_offset_pred["1"] = -1
        pre.planview.set_start_point(self.start_x,self.start_y,self.start_h)
        pre.planview.adjust_geometries()
        return self.create_odr(pre,suc,main)

    def sucsuc_suc_set_left_conn(self):
        pre,main,suc = self.get_roads_left_conn()
        pre.add_successor(xodr.ElementType.junction, 100)
        main.add_predecessor(
            xodr.ElementType.road, 0, xodr.ContactPoint.end, lane_offset=1
        )
        main.add_successor(
            xodr.ElementType.road, 2, xodr.ContactPoint.end, lane_offset=-1
        )
        suc.add_successor(xodr.ElementType.junction, 100)
        pre.lane_offset_suc["1"] = -1
        suc.lane_offset_suc["1"] = 1
        suc.planview.set_start_point(self.start_x,self.start_y,self.start_h)
        suc.planview.adjust_geometries()
        return self.create_odr(pre,suc,main)

    def sucsuc_pre_set_left_conn(self):
        pre,main,suc = self.get_roads_left_conn()
        pre.add_successor(xodr.ElementType.junction, 100)
        main.add_predecessor(
            xodr.ElementType.road, 0, xodr.ContactPoint.end, lane_offset=1
        )
        main.add_successor(
            xodr.ElementType.road, 2, xodr.ContactPoint.end, lane_offset=-1
        )
        suc.add_successor(xodr.ElementType.junction, 100)
        pre.lane_offset_suc["1"] = -1
        suc.lane_offset_suc["1"] = 1
        pre.planview.set_start_point(self.start_x,self.start_y,self.start_h)
        pre.planview.adjust_geometries()
        return self.create_odr(pre,suc,main)

    _junction_cases = [
        (prepre_pre_set_left_conn,[(0.0, 0.0, 0.0),(0.0, -3.0, 3.141592653589793),(-10.0, 0.00, 3.141592653589793)]),
        (sucpre_pre_set_left_conn,[(0.0,0.0,0.0),(10.0,3.0,0.0),(20.0,0.0,0.0)]),
        (presuc_pre_set_left_conn,[(0.0, 0.0, 0.0), (0.0, -3.0, 3.141592653589793), (-30.0, 0.0, 0.0)]),
        (sucsuc_pre_set_left_conn,[(0.0, 0.0, 0.0),(10.0, 3.0, 0.0),(40.0, 0.0, 3.141592653589793)]),
        (prepre_suc_set_left_conn,[(-10.0, 0.0, 3.141592653589793),(-10.0, 3.0, 0.0),(0.0, 0.0, 0.0)]),
        (sucpre_suc_set_left_conn,[(-20.0, 0.0, 0.0),(-10.0, 3, 0.0),(0.0, 0.0, 0.0)]),
        (presuc_suc_set_left_conn,[(30.0, 0.0, 0.0),(30.0, -3.0, 3.141592653589793),(0.0, 0.0, 0.0)]),
        (sucsuc_suc_set_left_conn,[(40.0, 0.0, 3.141592653589793),(30.0, -3.0, 3.141592653589793),(0.0, 0.0, 0.0)]),
        (prepre_pre_set_right_conn,[(0.0, 0.0, 0.0),(0.0, 3.0, 3.141592653589793),(-10.0, 0.00, 3.141592653589793)]),
        (sucpre_pre_set_right_conn,[(0.0,0.0,0.0),(10.0,-3.0,0.0),(20.0,0.0,0.0)]),
        (presuc_pre_set_right_conn,[(0.0, 0.0, 0.0), (0.0, 3.0, 3.141592653589793), (-30.0, 0.0, 0.0)]),
        (sucsuc_pre_set_right_conn,[(0.0, 0.0, 0.0),(10.0, -3.0, 0.0),(40.0, 0.0, 3.141592653589793)]),
        (prepre_suc_set_right_conn,[(-10.0, 0.0, 3.141592653589793),(-10.0, -3.0, 0.0),(0.0, 0.0, 0.0)]),
        (sucpre_suc_set_right_conn,[(-20.0, 0.0, 0.0),(-10.0, -3, 0.0),(0.0, 0.0, 0.0)]),
        (presuc_suc_set_right_conn,[(30.0, 0.0, 0.0),(30.0, 3.0, 3.141592653589793),(0.0, 0.0, 0.0)]),
        (sucsuc_suc_set_right_conn,[(40.0, 0.0, 3.141592653589793),(30.0, 3.0, 3.141592653589793),(0.0, 0.0, 0.0)])
    ]

    @pytest.mark.parametrize("network,expected", _junction_cases)
    def test_junction_connections(self, network, expected):
        odr = network(self)
        final_assert = True
        road_names = ["pre","main","suc"]
        for i in range(3):
            x,y,z = odr.roads[str(i)].planview.get_start_point()

            if not all(np.isclose((x,y,z),expected[i],atol=0.00001)):
                final_assert = False
                print(f"{road_names[i]} is wrong , {y}({expected[i][1]})")
        assert final_assert

    @pytest.mark.parametrize("theta", [np.pi / 4, 2 * np.pi / 3, -np.pi / 3])
    @pytest.mark.parametrize("network,expected", _junction_cases)
    def test_junction_connections_rotated(self, network, expected, theta):
        """Same networks, with the fixed road rotated by theta around the origin:
        every road must be rotated by theta as well."""
        self.start_h = theta
        odr = network(self)
        for i in range(3):
            x, y, h = odr.roads[str(i)].planview.get_start_point()
            ex, ey, eh = expected[i]
            np.testing.assert_allclose(
                (x, y),
                (ex * np.cos(theta) - ey * np.sin(theta), ex * np.sin(theta) + ey * np.cos(theta)),
                atol=1e-6,
            )
            assert np.isclose(np.cos(h - eh - theta), 1.0, atol=1e-9)


class TestDirectAdjusters():
    @pytest.fixture
    def setup_with_right_lane(self):
        pre = xodr.create_road(xodr.Line(10), 0, left_lanes=2, right_lanes=2)
        suc = xodr.create_road(xodr.Line(10), 2, left_lanes=0, right_lanes=1)
        return pre,suc

    @pytest.fixture
    def setup_with_left_lane(self):
        pre = xodr.create_road(xodr.Line(10), 0, left_lanes=2, right_lanes=2)
        suc = xodr.create_road(xodr.Line(10), 2, left_lanes=1, right_lanes=0)
        return pre,suc


    @pytest.fixture
    def setup_with_both_lane(self):
        pre = xodr.create_road(xodr.Line(10), 0, left_lanes=2, right_lanes=2)
        suc = xodr.create_road(xodr.Line(10), 2, left_lanes=1, right_lanes=1)
        return pre,suc




    @pytest.mark.parametrize("neighbor_id,expected", [(2, (10, -3.0, 0)), (3, (10, 3.0, 0))])
    def test_several_roads_in_direct_junction(self, setup_with_right_lane, neighbor_id, expected):
        """pre is connected to two roads in the direct junction, each neighbor
        must get its own adjuster and offset"""
        pre, suc = setup_with_right_lane
        suc2 = xodr.create_road(xodr.Line(10), 3, left_lanes=1, right_lanes=0)
        pre.add_successor(xodr.ElementType.junction, 200)
        suc.add_predecessor(xodr.ElementType.junction, 200)
        suc2.add_predecessor(xodr.ElementType.junction, 200)
        pre.succ_direct_junction[2] = 1
        pre.succ_direct_junction[3] = -1
        suc.pred_direct_junction[0] = -1
        suc2.pred_direct_junction[0] = 1
        pre.planview.adjust_geometries()
        neighbor = suc if neighbor_id == 2 else suc2
        adjuster = BaseAdjusterFactory(main=pre, suc=neighbor).create_road_adjuster()
        assert isinstance(adjuster.successor_adjuster, PreSucDirectAdjuster)
        assert adjuster.adjust_roads() == 1
        np.testing.assert_almost_equal(neighbor.planview.get_start_point(), expected)

    def test_no_adjuster(self, setup_with_right_lane):
        """a neighbor that is not part of the direct junction gets no adjuster,
        and the connection is skipped instead of crashing"""
        pre, suc = setup_with_right_lane
        other = xodr.create_road(xodr.Line(10), 3)
        pre.add_successor(xodr.ElementType.junction, 200)
        suc.add_predecessor(xodr.ElementType.junction, 200)
        pre.succ_direct_junction[2] = 1
        suc.pred_direct_junction[0] = -1
        pre.planview.adjust_geometries()
        adjuster = BaseAdjusterFactory(main=pre, suc=other).create_road_adjuster()
        assert adjuster.successor_adjuster is None
        assert adjuster.predecessor_adjuster is None
        assert adjuster.adjust_roads() == 0
        assert not other.is_adjusted("planview")

    # (suc lanes (left, right), case, fixed road, fixed start point, expected start and end of the other road)
    # case: <how pre connects>_<how suc connects> to the direct junction, e.g. "suc_pre": pre's successor and suc's predecessor.
    # The offsets come from DirectJunctionCreator, the expected values are the result of the old algorithm
    # (OpenDrive.adjust_startpoints) on the same network.
    @pytest.mark.parametrize("suc_lanes,case,fixed,fixed_start,expected_start,expected_end", [
        ((0, 1), "suc_pre", "suc", (10, 0, 0), (0.0, 3.0, 0.0), (10.0, 3.0, 0.0)),
        ((0, 1), "suc_pre", "pre", (0, 0, 0), (10.0, -3.0, 0.0), (20.0, -3.0, 0.0)),
        ((0, 1), "pre_suc", "suc", (20, 0, np.pi), (10.0, -3.0, np.pi), (0.0, -3.0, np.pi)),
        ((0, 1), "pre_suc", "pre", (0, 0, np.pi), (10.0, 3.0, np.pi), (0.0, 3.0, np.pi)),
        ((0, 1), "suc_suc", "suc", (20, 0, np.pi), (0.0, -3.0, 0.0), (10.0, -3.0, 0.0)),
        ((0, 1), "suc_suc", "pre", (0, 0, 0), (20.0, 3.0, np.pi), (10.0, 3.0, np.pi)),
        ((0, 1), "pre_pre", "suc", (10, 0, 0), (10.0, 3.0, np.pi), (0.0, 3.0, np.pi)),
        ((0, 1), "pre_pre", "pre", (10, 0, np.pi), (10.0, -3.0, 0.0), (20.0, -3.0, 0.0)),
        ((1, 0), "suc_pre", "suc", (10, 0, 0), (0.0, -3.0, 0.0), (10.0, -3.0, 0.0)),
        ((1, 0), "suc_pre", "pre", (0, 0, 0), (10.0, 3.0, 0.0), (20.0, 3.0, 0.0)),
        ((1, 0), "pre_suc", "suc", (20, 0, np.pi), (10.0, 3.0, np.pi), (0.0, 3.0, np.pi)),
        ((1, 0), "pre_suc", "pre", (0, 0, np.pi), (10.0, -3.0, np.pi), (0.0, -3.0, np.pi)),
        ((1, 0), "suc_suc", "suc", (20, 0, np.pi), (0.0, 3.0, 0.0), (10.0, 3.0, 0.0)),
        ((1, 0), "suc_suc", "pre", (0, 0, 0), (20.0, -3.0, np.pi), (10.0, -3.0, np.pi)),
        ((1, 0), "pre_pre", "suc", (10, 0, 0), (10.0, -3.0, np.pi), (0.0, -3.0, np.pi)),
        ((1, 0), "pre_pre", "pre", (10, 0, np.pi), (10.0, 3.0, 0.0), (20.0, 3.0, 0.0)),
        ((1, 1), "suc_pre", "suc", (10, 0, 0), (0.0, 0.0, 0.0), (10.0, 0.0, 0.0)),
        ((1, 1), "suc_pre", "pre", (0, 0, 0), (10.0, 0.0, 0.0), (20.0, 0.0, 0.0)),
        ((1, 1), "pre_suc", "suc", (20, 0, np.pi), (10.0, 0.0, np.pi), (0.0, 0.0, np.pi)),
        ((1, 1), "pre_suc", "pre", (0, 0, np.pi), (10.0, 0.0, np.pi), (0.0, 0.0, np.pi)),
        ((1, 1), "suc_suc", "suc", (20, 0, np.pi), (0.0, 0.0, 0.0), (10.0, 0.0, 0.0)),
        ((1, 1), "suc_suc", "pre", (0, 0, 0), (20.0, 0.0, np.pi), (10.0, 0.0, np.pi)),
        ((1, 1), "pre_pre", "suc", (10, 0, 0), (10.0, 0.0, np.pi), (0.0, 0.0, np.pi)),
        ((1, 1), "pre_pre", "pre", (10, 0, np.pi), (10.0, 0.0, 0.0), (20.0, 0.0, 0.0)),
    ])
    def test_direct_junction(self, suc_lanes, case, fixed, fixed_start, expected_start, expected_end):
        pre, suc = _direct_junction_pair(case, (2, 2), suc_lanes)
        fixed_road, free_road = (suc, pre) if fixed == "suc" else (pre, suc)
        fixed_road.planview.set_start_point(*fixed_start)
        fixed_road.planview.adjust_geometries()
        if case.endswith("suc"):
            factory = BaseAdjusterFactory(main=suc, suc=pre)
        else:
            factory = BaseAdjusterFactory(main=suc, pre=pre)
        assert factory.create_road_adjuster().adjust_roads() == 1
        np.testing.assert_almost_equal(free_road.planview.get_start_point(), expected_start)
        np.testing.assert_almost_equal(free_road.planview.get_end_point(), expected_end)


def _direct_junction_pair(case: str, pre_lanes: tuple, suc_lanes: tuple):
    """Two roads connected through direct junction 200 by DirectJunctionCreator.

    case: <how pre connects>_<how suc connects>, e.g. "suc_pre". A suc road with
    lanes on one side is connected to lane 2 of pre on the matching side, a suc
    road with lanes on both sides is connected to the common lanes (offset 0).
    """
    pre = xodr.create_road(xodr.Line(10), 0, left_lanes=pre_lanes[0], right_lanes=pre_lanes[1])
    suc = xodr.create_road(xodr.Line(10), 2, left_lanes=suc_lanes[0], right_lanes=suc_lanes[1])
    pre_end, suc_end = case.startswith("suc"), case.endswith("suc")
    (pre.add_successor if pre_end else pre.add_predecessor)(xodr.ElementType.junction, 200)
    (suc.add_successor if suc_end else suc.add_predecessor)(xodr.ElementType.junction, 200)
    creator = xodr.DirectJunctionCreator(200, "direct")
    if min(suc_lanes) > 0:
        creator.add_connection(pre, suc)
    else:
        suc_lane = -1 if suc_lanes[1] else 1
        # end to start keeps the driving direction (lane sign), head on flips it
        pre_lane = 2 * suc_lane if pre_end != suc_end else -2 * suc_lane
        creator.add_connection(pre, suc, pre_lane, suc_lane)
    return pre, suc


@pytest.mark.parametrize("theta", [np.pi / 4, 2 * np.pi / 3, -np.pi / 3])
@pytest.mark.parametrize("fixed", ["main", "neighbor"])
@pytest.mark.parametrize("lanes", [(0, 1), (1, 0), (1, 1)])
@pytest.mark.parametrize("case", ["suc_pre", "pre_suc", "suc_suc", "pre_pre"])
def test_direct_adjusters_rotated(case, lanes, fixed, theta):
    """Rotating the fixed road must rotate the adjusted road by the same angle."""

    def run(heading):
        pre, suc = _direct_junction_pair(case, (2, 2), lanes)
        fixed_road, free_road = (suc, pre) if fixed == "main" else (pre, suc)
        fixed_road.planview.set_start_point(0, 0, heading)
        fixed_road.planview.adjust_geometries()
        if case.endswith("pre"):
            factory = BaseAdjusterFactory(main=suc, pre=pre)
        else:
            factory = BaseAdjusterFactory(main=suc, suc=pre)
        assert factory.create_road_adjuster().adjust_roads() == 1
        return free_road.planview.get_start_point(), free_road.planview.get_end_point()

    reference = run(0)
    rotated = run(theta)
    for (rx, ry, rh), (x, y, h) in zip(reference, rotated):
        np.testing.assert_allclose(
            (x, y),
            (rx * np.cos(theta) - ry * np.sin(theta), rx * np.sin(theta) + ry * np.cos(theta)),
            atol=1e-6,
        )
        assert np.isclose(np.cos(h - rh - theta), 1.0, atol=1e-9)


# --- helpers for lane-width and lane-link checks ---------------------------


def _road_with_lane_sections(road_id, sections, length=10, road_type=-1):
    """Create a straight road with several lane sections.

    sections: list of (s, left_lanes, right_lanes), each lane is a list of
    width records (a, b, soffset), innermost lane first.
    """
    pv = xodr.PlanView()
    pv.add_geometry(xodr.Line(length))
    lanes = xodr.Lanes()
    for s_start, left, right in sections:
        lanesection = xodr.LaneSection(s_start, xodr.standard_lane(rm=xodr.std_roadmark_solid()))
        for records, add in ((left, lanesection.add_left_lane), (right, lanesection.add_right_lane)):
            for widths in records:
                a, b, soffset = widths[0]
                lane = xodr.Lane(a=a, b=b, soffset=soffset)
                for a, b, soffset in widths[1:]:
                    lane.add_lane_width(a=a, b=b, soffset=soffset)
                add(lane)
        lanes.add_lanesection(lanesection)
    return xodr.Road(road_id, pv, lanes, road_type=road_type)


# 2+2 lanes, the right lanes change width in the second lane section (s=4):
# lane -1 widens (3 + 0.1*ds), lane -2 has two width records (3, then 2.5 from ds=3).
# At the end of the road (ds=6) the widths are: lane -1: 3.6, lane -2: 2.5,
# lane 1: 3.6 (same as lane -1), lane 2: 3
_WIDENING = [
    (0, [[(3, 0, 0)], [(3, 0, 0)]], [[(3, 0, 0)], [(3, 0, 0)]]),
    (4, [[(3, 0.1, 0)], [(3, 0, 0)]], [[(3, 0.1, 0)], [(3, 0, 0), (2.5, 0, 3)]]),
]
# same widths at the end of the road, with one constant lane section
_CONSTANT_AT_END = [(0, [[(3.6, 0, 0)], [(3, 0, 0)]], [[(3.6, 0, 0)], [(2.5, 0, 0)]])]


def _road_pos(road):
    return np.concatenate([road.planview.get_start_point(), road.planview.get_end_point()])


@pytest.mark.parametrize("fixed", ["pre", "suc"])
@pytest.mark.parametrize("offset", [-2, -1, 1, 2])
def test_common_junction_offset_uses_lane_width_at_contact(fixed, offset):
    """the offset to a connecting road must use the lane widths of the incoming
    road at the contact point (multiple lane sections and width records)"""

    def run(pre_sections):
        pre = _road_with_lane_sections(0, pre_sections)
        lanes = (0, 1) if offset < 0 else (1, 0)
        main = xodr.create_road(xodr.Line(10), 1, road_type=100, left_lanes=lanes[0], right_lanes=lanes[1])
        suc = xodr.create_road(xodr.Line(10), 2, left_lanes=2, right_lanes=2)
        pre.add_successor(xodr.ElementType.junction, 100)
        suc.add_predecessor(xodr.ElementType.junction, 100)
        main.add_predecessor(xodr.ElementType.road, 0, xodr.ContactPoint.end, lane_offset=offset)
        main.add_successor(xodr.ElementType.road, 2, xodr.ContactPoint.start, lane_offset=offset)
        fixed_road = pre if fixed == "pre" else suc
        fixed_road.planview.set_start_point(1, 2, np.pi / 5)
        fixed_road.planview.adjust_geometries()
        roads = {"0": pre, "1": main, "2": suc}
        adjusters = [f.create_road_adjuster() for f in RoadBuilder(roads).create_road_adjusters()]
        while sum(a.adjust_roads() for a in adjusters):
            pass
        return [_road_pos(r) for r in (pre, main, suc)]

    for widening, constant in zip(run(_WIDENING), run(_CONSTANT_AT_END)):
        np.testing.assert_allclose(widening, constant, atol=1e-9)


@pytest.mark.parametrize("fixed", ["main", "neighbor"])
@pytest.mark.parametrize("neighbor_end", [True, False])
def test_direct_junction_offset_uses_lane_width_at_contact(fixed, neighbor_end):
    """direct junction offsets must use the lane widths of the main road at its end"""

    def run(main_sections):
        main = _road_with_lane_sections(2, main_sections)
        neighbor = xodr.create_road(xodr.Line(10), 0, left_lanes=1, right_lanes=1)
        main.add_successor(xodr.ElementType.junction, 200)
        main.succ_direct_junction[0] = 1
        if neighbor_end:
            neighbor.add_successor(xodr.ElementType.junction, 200)
            neighbor.succ_direct_junction[2] = -1
        else:
            neighbor.add_predecessor(xodr.ElementType.junction, 200)
            neighbor.pred_direct_junction[2] = -1
        fixed_road = main if fixed == "main" else neighbor
        fixed_road.planview.set_start_point(1, 2, np.pi / 5)
        fixed_road.planview.adjust_geometries()
        adjuster = BaseAdjusterFactory(main=main, suc=neighbor).create_road_adjuster()
        assert adjuster.adjust_roads() == 1
        return [_road_pos(r) for r in (main, neighbor)]

    for widening, constant in zip(run(_WIDENING), run(_CONSTANT_AT_END)):
        np.testing.assert_allclose(widening, constant, atol=1e-9)


def test_adjustable_planview_uses_lane_width_at_contact():
    pre = _road_with_lane_sections(0, _WIDENING)
    main = xodr.create_road(
        xodr.AdjustablePlanview(), 1, left_lanes=None, right_lanes=None, center_road_mark=None
    )
    suc = xodr.create_road(xodr.Line(10), 2, left_lanes=2, right_lanes=2)
    pre.add_successor(xodr.ElementType.road, 1, xodr.ContactPoint.start)
    main.add_predecessor(xodr.ElementType.road, 0, xodr.ContactPoint.end)
    main.add_successor(xodr.ElementType.road, 2, xodr.ContactPoint.start)
    suc.add_predecessor(xodr.ElementType.road, 1, xodr.ContactPoint.end)
    pre.planview.set_start_point(0, 0, 0)
    pre.planview.adjust_geometries()
    suc.planview.set_start_point(40, 5, 0)
    suc.planview.adjust_geometries()
    assert BaseAdjusterFactory(main, pre, suc).create_road_adjuster().adjust_roads() == 1
    start = main.lanes.lanesections[0]
    assert np.isclose(start.rightlanes[0].get_width(0), 3.6)
    assert np.isclose(start.rightlanes[1].get_width(0), 2.5)
    assert np.isclose(start.leftlanes[0].get_width(0), 3.6)


def _lane_inner_edge(road, lane_id, at_end):
    """world (x, y) of the inner edge of a lane at the start or end of a road"""
    x, y, h = road.planview.get_end_point() if at_end else road.planview.get_start_point()
    lanesection = road.lanes.lanesections[-1 if at_end else 0]
    s = road.planview.get_total_length() - lanesection.s if at_end else 0
    lanes = lanesection.leftlanes if lane_id > 0 else lanesection.rightlanes
    widths = [lane.get_width(s) for lane in lanes]
    t = sum(widths[: abs(lane_id) - 1])
    t = t if lane_id > 0 else -t
    return np.array([x - t * np.sin(h), y + t * np.cos(h)])


def _linked_lane_errors(roads, connecting_road):
    """distance between the inner edges of every pair of linked lanes of a connecting road"""
    errors = []
    for link, at_end in ((connecting_road.predecessor, False), (connecting_road.successor, True)):
        neighbor = roads[str(link.element_id)]
        neighbor_end = link.contact_point == xodr.ContactPoint.end
        lanesection = connecting_road.lanes.lanesections[-1 if at_end else 0]
        for lane in lanesection.leftlanes + lanesection.rightlanes:
            for lane_link in lane.links.links:
                if lane_link.link_type == ("successor" if at_end else "predecessor"):
                    errors.append(
                        np.linalg.norm(
                            _lane_inner_edge(connecting_road, lane.lane_id, at_end)
                            - _lane_inner_edge(neighbor, int(lane_link.element_id), neighbor_end)
                        )
                    )
    return errors


@pytest.mark.parametrize("main_lanes", [(0, 1), (1, 0), (0, 2), (2, 0), (1, 1)])
def test_connecting_roads_meet_their_linked_lanes(main_lanes):
    """For every combination of contact points, lane offsets and fixed road:
    if create_lane_links links all lanes of the connecting road, the linked
    lanes must meet. For connecting roads with lanes on both sides only offset 0
    is checked: with a non-zero offset create_lane_links shifts the lanes
    outwards on both sides, which no placement can satisfy."""
    checked = 0
    for pre_cp, suc_cp, off_p, off_s, fixed in itertools.product(
        [xodr.ContactPoint.start, xodr.ContactPoint.end],
        [xodr.ContactPoint.start, xodr.ContactPoint.end],
        [-2, -1, 0, 1, 2],
        [-2, -1, 0, 1, 2],
        ["pre", "suc"],
    ):
        if min(main_lanes) > 0 and (off_p != 0 or off_s != 0):
            continue
        pre = xodr.create_road(xodr.Line(10), 0, left_lanes=2, right_lanes=2)
        suc = xodr.create_road(xodr.Line(20), 2, left_lanes=2, right_lanes=2)
        main = xodr.create_road(xodr.Line(10), 1, road_type=100, left_lanes=main_lanes[0], right_lanes=main_lanes[1])
        for road, cp in ((pre, pre_cp), (suc, suc_cp)):
            add = road.add_predecessor if cp == xodr.ContactPoint.start else road.add_successor
            add(xodr.ElementType.junction, 100)
        main.add_predecessor(xodr.ElementType.road, 0, pre_cp, lane_offset=off_p)
        main.add_successor(xodr.ElementType.road, 2, suc_cp, lane_offset=off_s)
        fixed_road = pre if fixed == "pre" else suc
        fixed_road.planview.set_start_point(1, 2, np.pi / 5)
        fixed_road.planview.adjust_geometries()
        roads = {"0": pre, "1": main, "2": suc}
        adjusters = [f.create_road_adjuster() for f in RoadBuilder(roads).create_road_adjusters()]
        while sum(a.adjust_roads() for a in adjusters):
            pass
        create_lane_links(pre, main)
        create_lane_links(main, suc)
        if any(
            abs(int(link.element_id)) > len(roads[str(nb)].lanes.lanesections[0].leftlanes)
            for lane in main.lanes.lanesections[0].leftlanes + main.lanes.lanesections[0].rightlanes
            for link, nb in zip(lane.links.links, (0, 2))
        ):
            continue  # linked to a lane that does not exist: not a valid network
        errors = _linked_lane_errors(roads, main)
        if len(errors) != 2 * sum(main_lanes):
            continue  # not all lanes linked: not a valid network
        checked += 1
        assert max(errors) < 1e-6, (pre_cp, suc_cp, off_p, off_s, fixed, errors)
    assert checked >= 8


def _connects_with_end(road, junction_id):
    return bool(
        road.successor
        and road.successor.element_type == xodr.ElementType.junction
        and road.successor.element_id == junction_id
    )


@pytest.mark.parametrize("main", ["wide", "narrow"])
@pytest.mark.parametrize("fixed", ["main", "neighbor"])
def test_direct_junction_creator_lanes_meet(main, fixed):
    """Roads connected by DirectJunctionCreator: the lanes it links must meet,
    whichever road is the main road. The wide road (2+2 lanes, 3.5 m) and the
    narrow road (3.0 m) have different lane widths, so the skipped lanes must be
    taken from the wide road."""
    checked = 0
    for wide_end, narrow_end, narrow_lanes, wide_lane, narrow_lane, wide_incoming in itertools.product(
        [True, False], [True, False], [(0, 1), (1, 0), (1, 1)], [-2, 2], [-1, 1], [True, False]
    ):
        if (narrow_lane < 0 and narrow_lanes[1] == 0) or (narrow_lane > 0 and narrow_lanes[0] == 0):
            continue
        # end to start keeps the driving direction, so the lane ids keep their sign
        if (wide_end != narrow_end) != (np.sign(wide_lane) == np.sign(narrow_lane)):
            continue
        wide = xodr.create_road(xodr.Line(10), 1, left_lanes=2, right_lanes=2, lane_width=3.5)
        narrow = xodr.create_road(
            xodr.Line(10), 2, left_lanes=narrow_lanes[0], right_lanes=narrow_lanes[1], lane_width=3.0
        )
        (wide.add_successor if wide_end else wide.add_predecessor)(xodr.ElementType.junction, 100)
        (narrow.add_successor if narrow_end else narrow.add_predecessor)(xodr.ElementType.junction, 100)
        creator = xodr.DirectJunctionCreator(100, "direct")
        if wide_incoming:
            creator.add_connection(wide, narrow, wide_lane, narrow_lane)
        else:
            creator.add_connection(narrow, wide, narrow_lane, wide_lane)

        main_road, neighbor = (wide, narrow) if main == "wide" else (narrow, wide)
        fixed_road = main_road if fixed == "main" else neighbor
        fixed_road.planview.set_start_point(1, 2, np.pi / 5)
        fixed_road.planview.adjust_geometries()
        side = "suc" if _connects_with_end(main_road, 100) else "pre"
        adjuster = BaseAdjusterFactory(main=main_road, **{side: neighbor}).create_road_adjuster()
        assert adjuster.adjust_roads() == 1

        for connection in creator.junction.connections:
            incoming = wide if connection.incoming_road == wide.id else narrow
            linked = narrow if incoming is wide else wide
            for incoming_lane, linked_lane in connection.links:
                np.testing.assert_allclose(
                    _lane_inner_edge(incoming, incoming_lane, _connects_with_end(incoming, 100)),
                    _lane_inner_edge(linked, linked_lane, _connects_with_end(linked, 100)),
                    atol=1e-6,
                    err_msg=str((wide_end, narrow_end, narrow_lanes, wide_lane, narrow_lane, wide_incoming)),
                )
        checked += 1
    assert checked == 32
