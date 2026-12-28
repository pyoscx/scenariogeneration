import scenariogeneration.xodr as xodr

from scenariogeneration.xodr.road_linkers import (
    BaseAdjusterFactory,
    RoadBuilder,
    ConnectionLayout,
)
from scenariogeneration.xodr.links import create_lane_links
import itertools
import warnings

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
        adjuster = factory.create_road_adjusters()[0]
        assert adjuster.adjust_roads() == 0
        assert not main.is_adjusted("planview")
        assert not pre.is_adjusted("planview")
        assert not suc.is_adjusted("planview")

    def test_pre_set(self, roads):
        pre, main, suc = roads
        pre.planview.set_start_point(0, 0, -np.pi)
        pre.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjusters()[0]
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
        adjuster = factory.create_road_adjusters()[0]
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
        adjuster = factory.create_road_adjusters()[0]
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
        adjuster = factory.create_road_adjusters()[0]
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
        adjuster = factory.create_road_adjusters()[0]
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
        adjuster = factory.create_road_adjusters()[0]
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
        adjuster = factory.create_road_adjusters()[0]
        assert adjuster.adjust_roads() == 0
        assert not main.is_adjusted("planview")
        assert not pre.is_adjusted("planview")
        assert not suc.is_adjusted("planview")

    def test_pre_set(self, roads):
        pre, main, suc = roads
        pre.planview.set_start_point(0, 0, -np.pi)
        pre.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjusters()[0]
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
        adjuster = factory.create_road_adjusters()[0]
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
        adjuster = factory.create_road_adjusters()[0]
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
        adjuster = factory.create_road_adjusters()[0]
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
        adjuster = factory.create_road_adjusters()[0]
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
        adjuster = factory.create_road_adjusters()[0]
        assert adjuster.adjust_roads() == 0
        assert not main.is_adjusted("planview")
        assert not pre.is_adjusted("planview")
        assert not suc.is_adjusted("planview")

    def test_pre_set(self, roads):
        pre, main, suc = roads
        pre.planview.set_start_point(0, 0, 0)
        pre.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjusters()[0]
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
        adjuster = factory.create_road_adjusters()[0]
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
        adjuster = factory.create_road_adjusters()[0]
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
        adjuster = factory.create_road_adjusters()[0]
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
        adjuster = factory.create_road_adjusters()[0]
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
        adjuster = factory.create_road_adjusters()[0]
        assert adjuster.adjust_roads() == 0
        assert not main.is_adjusted("planview")
        assert not pre.is_adjusted("planview")
        assert not suc.is_adjusted("planview")

    def test_pre_set(self, roads):
        pre, main, suc = roads
        pre.planview.set_start_point(0, 0, 0)
        pre.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjusters()[0]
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
        adjuster = factory.create_road_adjusters()[0]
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
        adjuster = factory.create_road_adjusters()[0]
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
        adjuster = factory.create_road_adjusters()[0]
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
        adjuster = factory.create_road_adjusters()[0]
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

    @pytest.mark.parametrize(
        "roads",
        [
            "roads_suc_suc",
            "roads_pre_suc",
            "roads_suc_pre",
            "roads_pre_pre",
        ],
    )
    def test_adjustable_planview_not_both_set(self, request, roads):
        pre, main, suc = request.getfixturevalue(roads)
        suc.planview.set_start_point(10, 0, 0)
        suc.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjusters()[0]
        assert adjuster.adjust_roads() == 0

    @pytest.mark.parametrize(
        "roads,pre_from_end,suc_from_end",
        [
            ("roads_suc_suc", True, True),
            ("roads_pre_suc", False, True),
            ("roads_suc_pre", True, False),
            ("roads_pre_pre", False, False),
        ],
    )
    def test_adjustable_planview_both_set(
        self, request, roads, pre_from_end, suc_from_end
    ):
        pre, main, suc = request.getfixturevalue(roads)
        pre.planview.set_start_point(0, 0, 0)
        pre.planview.adjust_geometries()
        suc.planview.set_start_point(40, 0, 0)
        suc.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjusters()[0]
        assert adjuster.adjust_roads() == 1
        assert not isinstance(main.planview, xodr.AdjustablePlanview)
        assert adjuster.predecessor_data.layout == ConnectionLayout(
            False, pre_from_end
        )
        assert adjuster.successor_data.layout == ConnectionLayout(
            True, suc_from_end
        )

    def test_adjustable_suc_suc(self, roads_suc_suc):
        pre, main, suc = roads_suc_suc
        pre.planview.set_start_point(0, 0, 0)
        pre.planview.adjust_geometries()
        suc.planview.set_start_point(40, 0, np.pi)
        suc.planview.adjust_geometries()
        factory = BaseAdjusterFactory(main, pre, suc)
        adjuster = factory.create_road_adjusters()[0]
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
        adjuster = factory.create_road_adjusters()[0]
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
        adjuster = factory.create_road_adjusters()[0]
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
        adjuster = factory.create_road_adjusters()[0]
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
        adjuster = BaseAdjusterFactory(main, pre, suc).create_road_adjusters()[
            0
        ]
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
        adjuster = BaseAdjusterFactory(main, pre, suc).create_road_adjusters()[
            0
        ]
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
            factory.create_road_adjusters()[0]

    def test_adjustable_neighbor_not_linked_back(self):
        pre = xodr.create_road(xodr.Line(10), 0)
        main = xodr.create_road(xodr.AdjustablePlanview(), 1)
        suc = xodr.create_road(xodr.Line(10), 2)
        main.add_predecessor(xodr.ElementType.road, 0, xodr.ContactPoint.end)
        main.add_successor(xodr.ElementType.road, 2, xodr.ContactPoint.start)
        suc.add_predecessor(xodr.ElementType.road, 1, xodr.ContactPoint.end)
        # pre has no link to main
        with pytest.raises(xodr.UndefinedRoadNetwork):
            BaseAdjusterFactory(main, pre, suc).create_road_adjusters()[0]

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
            a
            for f in RoadBuilder(roads).create_factories()
            for a in f.create_road_adjusters()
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
            BaseAdjusterFactory(main, pre, suc).create_road_adjusters()[0]

    def test_create_road_adjuster_normal_roads(self):
        pre = xodr.create_road(xodr.Line(10), 0)
        main = xodr.create_road(xodr.Line(10), 1)
        suc = xodr.create_road(xodr.Line(10), 2)
        pre.add_predecessor(xodr.ElementType.road, 1, xodr.ContactPoint.start)
        main.add_predecessor(xodr.ElementType.road, 0, xodr.ContactPoint.start)
        main.add_successor(xodr.ElementType.road, 2, xodr.ContactPoint.start)
        suc.add_predecessor(xodr.ElementType.road, 1, xodr.ContactPoint.end)

        builder = RoadBuilder({"0": pre, "1": main, "2": suc})
        roadfactories = builder.create_factories()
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
        roadfactories = builder.create_factories()
        assert [f.main for f in roadfactories] == [pre, main, suc]
        assert roadfactories[1].pre.id == pre.id
        assert roadfactories[1].main.id == main.id
        assert roadfactories[1].suc.id == suc.id
        # the incoming roads reach the connecting road through the junction
        assert roadfactories[0].pre_junction_neighbors == [main]
        assert roadfactories[2].pre_junction_neighbors == [main]
        # only the connecting road places anything
        assert [len(f.create_road_adjusters()) for f in roadfactories] == [
            0,
            1,
            0,
        ]

    def test_create_road_adjuster_adjustable_planview(self):
        pre = xodr.create_road(xodr.Line(10), 0)
        main = xodr.create_road(xodr.AdjustablePlanview(), 1)
        suc = xodr.create_road(xodr.Line(10), 2)
        pre.add_predecessor(xodr.ElementType.road, 1, xodr.ContactPoint.start)
        main.add_predecessor(xodr.ElementType.road, 0, xodr.ContactPoint.start)
        main.add_successor(xodr.ElementType.road, 2, xodr.ContactPoint.start)
        suc.add_predecessor(xodr.ElementType.road, 1, xodr.ContactPoint.end)

        builder = RoadBuilder({"0": pre, "1": main, "2": suc})
        roadfactories = builder.create_factories()
        assert roadfactories[0].main.id == pre.id
        assert roadfactories[0].pre.id == main.id

        assert roadfactories[1].pre.id == pre.id
        assert roadfactories[1].main.id == main.id
        assert roadfactories[1].suc.id == suc.id

        assert roadfactories[2].main.id == suc.id
        assert roadfactories[2].pre.id == main.id


class TestAdjustersWithOffsets:
    start_x = 0
    start_y = 0
    start_h = 0

    def create_odr(self, pre, suc, main):
        odr = xodr.OpenDrive("my road")
        odr.add_road(pre)
        odr.add_road(suc)
        odr.add_road(main)

        road_builder = RoadBuilder(odr.roads)
        roads_adjusted = 1
        factories = road_builder.create_factories()
        adjusters = [a for x in factories for a in x.create_road_adjusters()]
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
        return pre, main, suc

    def prepre_suc_set_right_conn(self):
        pre, main, suc = self.get_roads_right_conn()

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
        suc.planview.set_start_point(self.start_x, self.start_y, self.start_h)
        suc.planview.adjust_geometries()
        return self.create_odr(pre, suc, main)

    def prepre_pre_set_right_conn(self):
        pre, main, suc = self.get_roads_right_conn()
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

        pre.planview.set_start_point(self.start_x, self.start_y, self.start_h)
        pre.planview.adjust_geometries()
        return self.create_odr(pre, suc, main)

    def presuc_suc_set_right_conn(self):
        pre, main, suc = self.get_roads_right_conn()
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
        suc.planview.set_start_point(self.start_x, self.start_y, self.start_h)
        suc.planview.adjust_geometries()
        return self.create_odr(pre, suc, main)

    def presuc_pre_set_right_conn(self):
        pre, main, suc = self.get_roads_right_conn()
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
        pre.planview.set_start_point(self.start_x, self.start_y, self.start_h)
        pre.planview.adjust_geometries()
        return self.create_odr(pre, suc, main)

    def sucpre_suc_set_right_conn(self):
        pre, main, suc = self.get_roads_right_conn()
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
        suc.planview.set_start_point(self.start_x, self.start_y, self.start_h)
        suc.planview.adjust_geometries()
        return self.create_odr(pre, suc, main)

    def sucpre_pre_set_right_conn(self):
        pre, main, suc = self.get_roads_right_conn()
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
        pre.planview.set_start_point(self.start_x, self.start_y, self.start_h)
        pre.planview.adjust_geometries()
        return self.create_odr(pre, suc, main)

    def sucsuc_suc_set_right_conn(self):
        pre, main, suc = self.get_roads_right_conn()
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
        suc.planview.set_start_point(self.start_x, self.start_y, self.start_h)
        suc.planview.adjust_geometries()
        return self.create_odr(pre, suc, main)

    def sucsuc_pre_set_right_conn(self):
        pre, main, suc = self.get_roads_right_conn()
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
        pre.planview.set_start_point(self.start_x, self.start_y, self.start_h)
        pre.planview.adjust_geometries()
        return self.create_odr(pre, suc, main)

    def get_roads_left_conn(self):
        pre = xodr.create_road(xodr.Line(10), 0, left_lanes=2, right_lanes=2)
        main = xodr.create_road(
            xodr.Line(10), 1, road_type=100, right_lanes=0, left_lanes=1
        )
        suc = xodr.create_road(xodr.Line(20), 2, left_lanes=2, right_lanes=2)
        return pre, main, suc

    def prepre_suc_set_left_conn(self):
        pre, main, suc = self.get_roads_left_conn()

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
        suc.planview.set_start_point(self.start_x, self.start_y, self.start_h)
        suc.planview.adjust_geometries()
        return self.create_odr(pre, suc, main)

    def prepre_pre_set_left_conn(self):
        pre, main, suc = self.get_roads_left_conn()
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

        pre.planview.set_start_point(self.start_x, self.start_y, self.start_h)
        pre.planview.adjust_geometries()
        return self.create_odr(pre, suc, main)

    def presuc_suc_set_left_conn(self):
        pre, main, suc = self.get_roads_left_conn()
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
        suc.planview.set_start_point(self.start_x, self.start_y, self.start_h)
        suc.planview.adjust_geometries()
        return self.create_odr(pre, suc, main)

    def presuc_pre_set_left_conn(self):
        pre, main, suc = self.get_roads_left_conn()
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
        pre.planview.set_start_point(self.start_x, self.start_y, self.start_h)
        pre.planview.adjust_geometries()
        return self.create_odr(pre, suc, main)

    def sucpre_suc_set_left_conn(self):
        pre, main, suc = self.get_roads_left_conn()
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
        suc.planview.set_start_point(self.start_x, self.start_y, self.start_h)
        suc.planview.adjust_geometries()
        return self.create_odr(pre, suc, main)

    def sucpre_pre_set_left_conn(self):
        pre, main, suc = self.get_roads_left_conn()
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
        pre.planview.set_start_point(self.start_x, self.start_y, self.start_h)
        pre.planview.adjust_geometries()
        return self.create_odr(pre, suc, main)

    def sucsuc_suc_set_left_conn(self):
        pre, main, suc = self.get_roads_left_conn()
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
        suc.planview.set_start_point(self.start_x, self.start_y, self.start_h)
        suc.planview.adjust_geometries()
        return self.create_odr(pre, suc, main)

    def sucsuc_pre_set_left_conn(self):
        pre, main, suc = self.get_roads_left_conn()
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
        pre.planview.set_start_point(self.start_x, self.start_y, self.start_h)
        pre.planview.adjust_geometries()
        return self.create_odr(pre, suc, main)

    _junction_cases = [
        (
            prepre_pre_set_left_conn,
            [
                (0.0, 0.0, 0.0),
                (0.0, -3.0, 3.141592653589793),
                (-10.0, 0.00, 3.141592653589793),
            ],
        ),
        (
            sucpre_pre_set_left_conn,
            [(0.0, 0.0, 0.0), (10.0, 3.0, 0.0), (20.0, 0.0, 0.0)],
        ),
        (
            presuc_pre_set_left_conn,
            [
                (0.0, 0.0, 0.0),
                (0.0, -3.0, 3.141592653589793),
                (-30.0, 0.0, 0.0),
            ],
        ),
        (
            sucsuc_pre_set_left_conn,
            [
                (0.0, 0.0, 0.0),
                (10.0, 3.0, 0.0),
                (40.0, 0.0, 3.141592653589793),
            ],
        ),
        (
            prepre_suc_set_left_conn,
            [
                (-10.0, 0.0, 3.141592653589793),
                (-10.0, 3.0, 0.0),
                (0.0, 0.0, 0.0),
            ],
        ),
        (
            sucpre_suc_set_left_conn,
            [(-20.0, 0.0, 0.0), (-10.0, 3, 0.0), (0.0, 0.0, 0.0)],
        ),
        (
            presuc_suc_set_left_conn,
            [
                (30.0, 0.0, 0.0),
                (30.0, -3.0, 3.141592653589793),
                (0.0, 0.0, 0.0),
            ],
        ),
        (
            sucsuc_suc_set_left_conn,
            [
                (40.0, 0.0, 3.141592653589793),
                (30.0, -3.0, 3.141592653589793),
                (0.0, 0.0, 0.0),
            ],
        ),
        (
            prepre_pre_set_right_conn,
            [
                (0.0, 0.0, 0.0),
                (0.0, 3.0, 3.141592653589793),
                (-10.0, 0.00, 3.141592653589793),
            ],
        ),
        (
            sucpre_pre_set_right_conn,
            [(0.0, 0.0, 0.0), (10.0, -3.0, 0.0), (20.0, 0.0, 0.0)],
        ),
        (
            presuc_pre_set_right_conn,
            [
                (0.0, 0.0, 0.0),
                (0.0, 3.0, 3.141592653589793),
                (-30.0, 0.0, 0.0),
            ],
        ),
        (
            sucsuc_pre_set_right_conn,
            [
                (0.0, 0.0, 0.0),
                (10.0, -3.0, 0.0),
                (40.0, 0.0, 3.141592653589793),
            ],
        ),
        (
            prepre_suc_set_right_conn,
            [
                (-10.0, 0.0, 3.141592653589793),
                (-10.0, -3.0, 0.0),
                (0.0, 0.0, 0.0),
            ],
        ),
        (
            sucpre_suc_set_right_conn,
            [(-20.0, 0.0, 0.0), (-10.0, -3, 0.0), (0.0, 0.0, 0.0)],
        ),
        (
            presuc_suc_set_right_conn,
            [
                (30.0, 0.0, 0.0),
                (30.0, 3.0, 3.141592653589793),
                (0.0, 0.0, 0.0),
            ],
        ),
        (
            sucsuc_suc_set_right_conn,
            [
                (40.0, 0.0, 3.141592653589793),
                (30.0, 3.0, 3.141592653589793),
                (0.0, 0.0, 0.0),
            ],
        ),
    ]

    @pytest.mark.parametrize("network,expected", _junction_cases)
    def test_junction_connections(self, network, expected):
        odr = network(self)
        final_assert = True
        road_names = ["pre", "main", "suc"]
        for i in range(3):
            x, y, z = odr.roads[str(i)].planview.get_start_point()

            if not all(np.isclose((x, y, z), expected[i], atol=0.00001)):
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
                (
                    ex * np.cos(theta) - ey * np.sin(theta),
                    ex * np.sin(theta) + ey * np.cos(theta),
                ),
                atol=1e-6,
            )
            assert np.isclose(np.cos(h - eh - theta), 1.0, atol=1e-9)


class TestDirectAdjusters:
    @pytest.fixture
    def setup_with_right_lane(self):
        pre = xodr.create_road(xodr.Line(10), 0, left_lanes=2, right_lanes=2)
        suc = xodr.create_road(xodr.Line(10), 2, left_lanes=0, right_lanes=1)
        return pre, suc

    @pytest.fixture
    def setup_with_left_lane(self):
        pre = xodr.create_road(xodr.Line(10), 0, left_lanes=2, right_lanes=2)
        suc = xodr.create_road(xodr.Line(10), 2, left_lanes=1, right_lanes=0)
        return pre, suc

    @pytest.fixture
    def setup_with_both_lane(self):
        pre = xodr.create_road(xodr.Line(10), 0, left_lanes=2, right_lanes=2)
        suc = xodr.create_road(xodr.Line(10), 2, left_lanes=1, right_lanes=1)
        return pre, suc

    @pytest.mark.parametrize(
        "neighbor_id,expected", [(2, (10, -3.0, 0)), (3, (10, 3.0, 0))]
    )
    def test_several_roads_in_direct_junction(
        self, setup_with_right_lane, neighbor_id, expected
    ):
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
        adjuster = BaseAdjusterFactory(
            main=pre, suc=neighbor
        ).create_road_adjusters()[0]
        assert adjuster.successor_connection.layout == ConnectionLayout(
            main_from_end=True, neighbor_from_end=False, direct_junction=True
        )
        assert adjuster.adjust_roads() == 1
        np.testing.assert_almost_equal(
            neighbor.planview.get_start_point(), expected
        )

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
        adjuster = BaseAdjusterFactory(
            main=pre, suc=other
        ).create_road_adjusters()[0]
        assert adjuster.successor_connection is None
        assert adjuster.predecessor_connection is None
        assert adjuster.adjust_roads() == 0
        assert not other.is_adjusted("planview")

    # (suc lanes (left, right), case, fixed road, fixed start point, expected start and end of the other road)
    # case: <how pre connects>_<how suc connects> to the direct junction, e.g. "suc_pre": pre's successor and suc's predecessor.
    # The offsets come from DirectJunctionCreator, the expected values are the result of the old algorithm
    # (OpenDrive.adjust_startpoints) on the same network.
    @pytest.mark.parametrize(
        "suc_lanes,case,fixed,fixed_start,expected_start,expected_end",
        [
            (
                (0, 1),
                "suc_pre",
                "suc",
                (10, 0, 0),
                (0.0, 3.0, 0.0),
                (10.0, 3.0, 0.0),
            ),
            (
                (0, 1),
                "suc_pre",
                "pre",
                (0, 0, 0),
                (10.0, -3.0, 0.0),
                (20.0, -3.0, 0.0),
            ),
            (
                (0, 1),
                "pre_suc",
                "suc",
                (20, 0, np.pi),
                (10.0, -3.0, np.pi),
                (0.0, -3.0, np.pi),
            ),
            (
                (0, 1),
                "pre_suc",
                "pre",
                (0, 0, np.pi),
                (10.0, 3.0, np.pi),
                (0.0, 3.0, np.pi),
            ),
            (
                (0, 1),
                "suc_suc",
                "suc",
                (20, 0, np.pi),
                (0.0, -3.0, 0.0),
                (10.0, -3.0, 0.0),
            ),
            (
                (0, 1),
                "suc_suc",
                "pre",
                (0, 0, 0),
                (20.0, 3.0, np.pi),
                (10.0, 3.0, np.pi),
            ),
            (
                (0, 1),
                "pre_pre",
                "suc",
                (10, 0, 0),
                (10.0, 3.0, np.pi),
                (0.0, 3.0, np.pi),
            ),
            (
                (0, 1),
                "pre_pre",
                "pre",
                (10, 0, np.pi),
                (10.0, -3.0, 0.0),
                (20.0, -3.0, 0.0),
            ),
            (
                (1, 0),
                "suc_pre",
                "suc",
                (10, 0, 0),
                (0.0, -3.0, 0.0),
                (10.0, -3.0, 0.0),
            ),
            (
                (1, 0),
                "suc_pre",
                "pre",
                (0, 0, 0),
                (10.0, 3.0, 0.0),
                (20.0, 3.0, 0.0),
            ),
            (
                (1, 0),
                "pre_suc",
                "suc",
                (20, 0, np.pi),
                (10.0, 3.0, np.pi),
                (0.0, 3.0, np.pi),
            ),
            (
                (1, 0),
                "pre_suc",
                "pre",
                (0, 0, np.pi),
                (10.0, -3.0, np.pi),
                (0.0, -3.0, np.pi),
            ),
            (
                (1, 0),
                "suc_suc",
                "suc",
                (20, 0, np.pi),
                (0.0, 3.0, 0.0),
                (10.0, 3.0, 0.0),
            ),
            (
                (1, 0),
                "suc_suc",
                "pre",
                (0, 0, 0),
                (20.0, -3.0, np.pi),
                (10.0, -3.0, np.pi),
            ),
            (
                (1, 0),
                "pre_pre",
                "suc",
                (10, 0, 0),
                (10.0, -3.0, np.pi),
                (0.0, -3.0, np.pi),
            ),
            (
                (1, 0),
                "pre_pre",
                "pre",
                (10, 0, np.pi),
                (10.0, 3.0, 0.0),
                (20.0, 3.0, 0.0),
            ),
            (
                (1, 1),
                "suc_pre",
                "suc",
                (10, 0, 0),
                (0.0, 0.0, 0.0),
                (10.0, 0.0, 0.0),
            ),
            (
                (1, 1),
                "suc_pre",
                "pre",
                (0, 0, 0),
                (10.0, 0.0, 0.0),
                (20.0, 0.0, 0.0),
            ),
            (
                (1, 1),
                "pre_suc",
                "suc",
                (20, 0, np.pi),
                (10.0, 0.0, np.pi),
                (0.0, 0.0, np.pi),
            ),
            (
                (1, 1),
                "pre_suc",
                "pre",
                (0, 0, np.pi),
                (10.0, 0.0, np.pi),
                (0.0, 0.0, np.pi),
            ),
            (
                (1, 1),
                "suc_suc",
                "suc",
                (20, 0, np.pi),
                (0.0, 0.0, 0.0),
                (10.0, 0.0, 0.0),
            ),
            (
                (1, 1),
                "suc_suc",
                "pre",
                (0, 0, 0),
                (20.0, 0.0, np.pi),
                (10.0, 0.0, np.pi),
            ),
            (
                (1, 1),
                "pre_pre",
                "suc",
                (10, 0, 0),
                (10.0, 0.0, np.pi),
                (0.0, 0.0, np.pi),
            ),
            (
                (1, 1),
                "pre_pre",
                "pre",
                (10, 0, np.pi),
                (10.0, 0.0, 0.0),
                (20.0, 0.0, 0.0),
            ),
        ],
    )
    def test_direct_junction(
        self, suc_lanes, case, fixed, fixed_start, expected_start, expected_end
    ):
        pre, suc = _direct_junction_pair(case, (2, 2), suc_lanes)
        fixed_road, free_road = (suc, pre) if fixed == "suc" else (pre, suc)
        fixed_road.planview.set_start_point(*fixed_start)
        fixed_road.planview.adjust_geometries()
        if case.endswith("suc"):
            factory = BaseAdjusterFactory(main=suc, suc=pre)
        else:
            factory = BaseAdjusterFactory(main=suc, pre=pre)
        assert factory.create_road_adjusters()[0].adjust_roads() == 1
        np.testing.assert_almost_equal(
            free_road.planview.get_start_point(), expected_start
        )
        np.testing.assert_almost_equal(
            free_road.planview.get_end_point(), expected_end
        )


def _direct_junction_pair(case: str, pre_lanes: tuple, suc_lanes: tuple):
    """Two roads connected through direct junction 200 by DirectJunctionCreator.

    case: <how pre connects>_<how suc connects>, e.g. "suc_pre". A suc road with
    lanes on one side is connected to lane 2 of pre on the matching side, a suc
    road with lanes on both sides is connected to the common lanes (offset 0).
    """
    pre = xodr.create_road(
        xodr.Line(10), 0, left_lanes=pre_lanes[0], right_lanes=pre_lanes[1]
    )
    suc = xodr.create_road(
        xodr.Line(10), 2, left_lanes=suc_lanes[0], right_lanes=suc_lanes[1]
    )
    pre_end, suc_end = case.startswith("suc"), case.endswith("suc")
    (pre.add_successor if pre_end else pre.add_predecessor)(
        xodr.ElementType.junction, 200
    )
    (suc.add_successor if suc_end else suc.add_predecessor)(
        xodr.ElementType.junction, 200
    )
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
        assert factory.create_road_adjusters()[0].adjust_roads() == 1
        return (
            free_road.planview.get_start_point(),
            free_road.planview.get_end_point(),
        )

    reference = run(0)
    rotated = run(theta)
    for (rx, ry, rh), (x, y, h) in zip(reference, rotated):
        np.testing.assert_allclose(
            (x, y),
            (
                rx * np.cos(theta) - ry * np.sin(theta),
                rx * np.sin(theta) + ry * np.cos(theta),
            ),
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
        lanesection = xodr.LaneSection(
            s_start, xodr.standard_lane(rm=xodr.std_roadmark_solid())
        )
        for records, add in (
            (left, lanesection.add_left_lane),
            (right, lanesection.add_right_lane),
        ):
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
    (
        4,
        [[(3, 0.1, 0)], [(3, 0, 0)]],
        [[(3, 0.1, 0)], [(3, 0, 0), (2.5, 0, 3)]],
    ),
]
# same widths at the end of the road, with one constant lane section
_CONSTANT_AT_END = [
    (0, [[(3.6, 0, 0)], [(3, 0, 0)]], [[(3.6, 0, 0)], [(2.5, 0, 0)]])
]


def _road_pos(road):
    return np.concatenate(
        [road.planview.get_start_point(), road.planview.get_end_point()]
    )


@pytest.mark.parametrize("fixed", ["pre", "suc"])
@pytest.mark.parametrize("offset", [-2, -1, 1, 2])
def test_common_junction_offset_uses_lane_width_at_contact(fixed, offset):
    """the offset to a connecting road must use the lane widths of the incoming
    road at the contact point (multiple lane sections and width records)"""

    def run(pre_sections):
        pre = _road_with_lane_sections(0, pre_sections)
        lanes = (0, 1) if offset < 0 else (1, 0)
        main = xodr.create_road(
            xodr.Line(10),
            1,
            road_type=100,
            left_lanes=lanes[0],
            right_lanes=lanes[1],
        )
        suc = xodr.create_road(xodr.Line(10), 2, left_lanes=2, right_lanes=2)
        pre.add_successor(xodr.ElementType.junction, 100)
        suc.add_predecessor(xodr.ElementType.junction, 100)
        main.add_predecessor(
            xodr.ElementType.road, 0, xodr.ContactPoint.end, lane_offset=offset
        )
        main.add_successor(
            xodr.ElementType.road,
            2,
            xodr.ContactPoint.start,
            lane_offset=offset,
        )
        fixed_road = pre if fixed == "pre" else suc
        fixed_road.planview.set_start_point(1, 2, np.pi / 5)
        fixed_road.planview.adjust_geometries()
        roads = {"0": pre, "1": main, "2": suc}
        adjusters = [
            a
            for f in RoadBuilder(roads).create_factories()
            for a in f.create_road_adjusters()
        ]
        while sum(a.adjust_roads() for a in adjusters):
            pass
        return [_road_pos(r) for r in (pre, main, suc)]

    for widening, constant in zip(run(_WIDENING), run(_CONSTANT_AT_END)):
        np.testing.assert_allclose(widening, constant, atol=1e-9)


@pytest.mark.parametrize("fixed", ["main", "neighbor"])
@pytest.mark.parametrize("neighbor_end", [True, False])
def test_direct_junction_offset_uses_lane_width_at_contact(
    fixed, neighbor_end
):
    """direct junction offsets must use the lane widths of the main road at its end"""

    def run(main_sections):
        main = _road_with_lane_sections(2, main_sections)
        neighbor = xodr.create_road(
            xodr.Line(10), 0, left_lanes=1, right_lanes=1
        )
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
        adjuster = BaseAdjusterFactory(
            main=main, suc=neighbor
        ).create_road_adjusters()[0]
        assert adjuster.adjust_roads() == 1
        return [_road_pos(r) for r in (main, neighbor)]

    for widening, constant in zip(run(_WIDENING), run(_CONSTANT_AT_END)):
        np.testing.assert_allclose(widening, constant, atol=1e-9)


def test_adjustable_planview_uses_lane_width_at_contact():
    pre = _road_with_lane_sections(0, _WIDENING)
    main = xodr.create_road(
        xodr.AdjustablePlanview(),
        1,
        left_lanes=None,
        right_lanes=None,
        center_road_mark=None,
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
    assert (
        BaseAdjusterFactory(main, pre, suc)
        .create_road_adjusters()[0]
        .adjust_roads()
        == 1
    )
    start = main.lanes.lanesections[0]
    assert np.isclose(start.rightlanes[0].get_width(0), 3.6)
    assert np.isclose(start.rightlanes[1].get_width(0), 2.5)
    assert np.isclose(start.leftlanes[0].get_width(0), 3.6)


def _lane_inner_edge(road, lane_id, at_end):
    """world (x, y) of the inner edge of a lane at the start or end of a road"""
    x, y, h = (
        road.planview.get_end_point()
        if at_end
        else road.planview.get_start_point()
    )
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
    for link, at_end in (
        (connecting_road.predecessor, False),
        (connecting_road.successor, True),
    ):
        neighbor = roads[str(link.element_id)]
        neighbor_end = link.contact_point == xodr.ContactPoint.end
        lanesection = connecting_road.lanes.lanesections[-1 if at_end else 0]
        for lane in lanesection.leftlanes + lanesection.rightlanes:
            for lane_link in lane.links.links:
                if lane_link.link_type == (
                    "successor" if at_end else "predecessor"
                ):
                    errors.append(
                        np.linalg.norm(
                            _lane_inner_edge(
                                connecting_road, lane.lane_id, at_end
                            )
                            - _lane_inner_edge(
                                neighbor,
                                int(lane_link.element_id),
                                neighbor_end,
                            )
                        )
                    )
    return errors


@pytest.mark.parametrize(
    "main_lanes", [(0, 1), (1, 0), (0, 2), (2, 0), (1, 1)]
)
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
        main = xodr.create_road(
            xodr.Line(10),
            1,
            road_type=100,
            left_lanes=main_lanes[0],
            right_lanes=main_lanes[1],
        )
        for road, cp in ((pre, pre_cp), (suc, suc_cp)):
            add = (
                road.add_predecessor
                if cp == xodr.ContactPoint.start
                else road.add_successor
            )
            add(xodr.ElementType.junction, 100)
        main.add_predecessor(
            xodr.ElementType.road, 0, pre_cp, lane_offset=off_p
        )
        main.add_successor(xodr.ElementType.road, 2, suc_cp, lane_offset=off_s)
        fixed_road = pre if fixed == "pre" else suc
        fixed_road.planview.set_start_point(1, 2, np.pi / 5)
        fixed_road.planview.adjust_geometries()
        roads = {"0": pre, "1": main, "2": suc}
        adjusters = [
            a
            for f in RoadBuilder(roads).create_factories()
            for a in f.create_road_adjusters()
        ]
        while sum(a.adjust_roads() for a in adjusters):
            pass
        create_lane_links(pre, main)
        create_lane_links(main, suc)
        if any(
            abs(int(link.element_id))
            > len(roads[str(nb)].lanes.lanesections[0].leftlanes)
            for lane in main.lanes.lanesections[0].leftlanes
            + main.lanes.lanesections[0].rightlanes
            for link, nb in zip(lane.links.links, (0, 2))
        ):
            continue  # linked to a lane that does not exist: not a valid network
        errors = _linked_lane_errors(roads, main)
        if len(errors) != 2 * sum(main_lanes):
            continue  # not all lanes linked: not a valid network
        checked += 1
        assert max(errors) < 1e-6, (
            pre_cp,
            suc_cp,
            off_p,
            off_s,
            fixed,
            errors,
        )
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
    for (
        wide_end,
        narrow_end,
        narrow_lanes,
        wide_lane,
        narrow_lane,
        wide_incoming,
    ) in itertools.product(
        [True, False],
        [True, False],
        [(0, 1), (1, 0), (1, 1)],
        [-2, 2],
        [-1, 1],
        [True, False],
    ):
        if (narrow_lane < 0 and narrow_lanes[1] == 0) or (
            narrow_lane > 0 and narrow_lanes[0] == 0
        ):
            continue
        # end to start keeps the driving direction, so the lane ids keep their sign
        if (wide_end != narrow_end) != (
            np.sign(wide_lane) == np.sign(narrow_lane)
        ):
            continue
        wide = xodr.create_road(
            xodr.Line(10), 1, left_lanes=2, right_lanes=2, lane_width=3.5
        )
        narrow = xodr.create_road(
            xodr.Line(10),
            2,
            left_lanes=narrow_lanes[0],
            right_lanes=narrow_lanes[1],
            lane_width=3.0,
        )
        (wide.add_successor if wide_end else wide.add_predecessor)(
            xodr.ElementType.junction, 100
        )
        (narrow.add_successor if narrow_end else narrow.add_predecessor)(
            xodr.ElementType.junction, 100
        )
        creator = xodr.DirectJunctionCreator(100, "direct")
        if wide_incoming:
            creator.add_connection(wide, narrow, wide_lane, narrow_lane)
        else:
            creator.add_connection(narrow, wide, narrow_lane, wide_lane)

        main_road, neighbor = (
            (wide, narrow) if main == "wide" else (narrow, wide)
        )
        fixed_road = main_road if fixed == "main" else neighbor
        fixed_road.planview.set_start_point(1, 2, np.pi / 5)
        fixed_road.planview.adjust_geometries()
        side = "suc" if _connects_with_end(main_road, 100) else "pre"
        adjuster = BaseAdjusterFactory(
            main=main_road, **{side: neighbor}
        ).create_road_adjusters()[0]
        assert adjuster.adjust_roads() == 1

        for connection in creator.junction.connections:
            incoming = wide if connection.incoming_road == wide.id else narrow
            linked = narrow if incoming is wide else wide
            for incoming_lane, linked_lane in connection.links:
                np.testing.assert_allclose(
                    _lane_inner_edge(
                        incoming,
                        incoming_lane,
                        _connects_with_end(incoming, 100),
                    ),
                    _lane_inner_edge(
                        linked, linked_lane, _connects_with_end(linked, 100)
                    ),
                    atol=1e-6,
                    err_msg=str(
                        (
                            wide_end,
                            narrow_end,
                            narrow_lanes,
                            wide_lane,
                            narrow_lane,
                            wide_incoming,
                        )
                    ),
                )
        checked += 1
    assert checked == 32


def _run_builder(roads):
    """run all adjusters from RoadBuilder until nothing changes, return the number of adjusted roads"""
    adjusters = [
        a
        for f in RoadBuilder(roads).create_factories()
        for a in f.create_road_adjusters()
    ]
    while sum(a.adjust_roads() for a in adjusters):
        pass
    return sum(r.is_adjusted("planview") for r in roads.values())


class TestBuilderDirectJunction:
    def test_one_adjuster_per_direct_connection(self):
        """main has two neighbours after its end: one factory per road, and
        main's factory gives an adjuster for each neighbour, both neighbours
        one back to main"""
        main = xodr.create_road(xodr.Line(10), 1, left_lanes=2, right_lanes=2)
        straight = xodr.create_road(
            xodr.Line(10), 2, left_lanes=2, right_lanes=2
        )
        ramp = xodr.create_road(xodr.Line(10), 3, left_lanes=0, right_lanes=1)
        main.add_successor(xodr.ElementType.junction, 200)
        straight.add_predecessor(xodr.ElementType.junction, 200)
        ramp.add_predecessor(xodr.ElementType.junction, 200)
        creator = xodr.DirectJunctionCreator(200, "direct")
        creator.add_connection(main, straight)
        creator.add_connection(main, ramp, -2, -1)

        factories = RoadBuilder(
            {"1": main, "2": straight, "3": ramp}
        ).create_factories()
        assert [f.main for f in factories] == [main, straight, ramp]
        assert factories[0].suc_junction_neighbors == [straight, ramp]
        pairs = [
            (
                a.main_road.id,
                a.predecessor.id if a.predecessor else None,
                a.successor.id if a.successor else None,
            )
            for f in factories
            for a in f.create_road_adjusters()
        ]
        assert pairs == [
            (1, None, 2),
            (1, None, 3),
            (2, 1, None),
            (3, 1, None),
        ]

    def test_direct_and_road_links_on_the_same_road(self):
        """a road with a normal predecessor and a direct junction after its end"""
        pre = xodr.create_road(xodr.Line(10), 0, left_lanes=2, right_lanes=2)
        main = xodr.create_road(xodr.Line(10), 1, left_lanes=2, right_lanes=2)
        suc = xodr.create_road(xodr.Line(10), 2, left_lanes=2, right_lanes=2)
        pre.add_successor(xodr.ElementType.road, 1, xodr.ContactPoint.start)
        main.add_predecessor(xodr.ElementType.road, 0, xodr.ContactPoint.end)
        main.add_successor(xodr.ElementType.junction, 200)
        suc.add_predecessor(xodr.ElementType.junction, 200)
        xodr.DirectJunctionCreator(200, "direct").add_connection(main, suc)
        pre.planview.set_start_point(1, 2, np.pi / 5)
        pre.planview.adjust_geometries()

        assert _run_builder({"0": pre, "1": main, "2": suc}) == 3
        np.testing.assert_allclose(
            suc.planview.get_start_point(),
            main.planview.get_end_point(),
            atol=1e-9,
        )

    def test_adjustable_planview_with_direct_neighbor(self):
        """an AdjustablePlanview gets one adjuster holding the roads reached
        through the junction; its neighbour's own direct adjuster is kept and
        skips it until it is created"""
        pre = xodr.create_road(xodr.Line(10), 0, left_lanes=1, right_lanes=1)
        main = xodr.create_road(
            xodr.AdjustablePlanview(), 1, left_lanes=1, right_lanes=1
        )
        neighbor = xodr.create_road(
            xodr.Line(10), 2, left_lanes=1, right_lanes=1
        )
        pre.add_successor(xodr.ElementType.road, 1, xodr.ContactPoint.start)
        main.add_predecessor(xodr.ElementType.road, 0, xodr.ContactPoint.end)
        main.add_successor(xodr.ElementType.junction, 200)
        neighbor.add_predecessor(xodr.ElementType.junction, 200)
        xodr.DirectJunctionCreator(200, "direct").add_connection(
            main, neighbor
        )
        factories = RoadBuilder(
            {"0": pre, "1": main, "2": neighbor}
        ).create_factories()
        adjustable = [f for f in factories if f.main is main]
        assert len(adjustable) == 1
        assert adjustable[0].pre is pre
        assert adjustable[0].suc_junction_neighbors == [neighbor]
        assert [len(f.create_road_adjusters()) for f in factories] == [1, 1, 1]
        (neighbor_adjuster,) = [f for f in factories if f.main is neighbor][
            0
        ].create_road_adjusters()
        assert neighbor_adjuster.predecessor is main

    @pytest.mark.parametrize("fixed", ["1", "2", "3", "4"])
    @pytest.mark.parametrize(
        "flip", list(itertools.product([False, True], repeat=2))
    )
    def test_network_with_several_neighbors_per_side(self, fixed, flip):
        """main splits into a straight road and a ramp (junction 200), the ramp
        continues into road 4 (junction 201). Every road can be the fixed one and
        the straight road and road 4 can be defined in either direction: all
        roads must be placed and every lane pair the creators link must meet.
        """
        flip_straight, flip_four = flip
        main = xodr.create_road(xodr.Line(10), 1, left_lanes=2, right_lanes=2)
        straight = xodr.create_road(
            xodr.Line(30), 2, left_lanes=2, right_lanes=2
        )
        ramp = xodr.create_road(
            xodr.Arc(-1 / 40, angle=np.pi / 4), 3, left_lanes=0, right_lanes=1
        )
        four = xodr.create_road(xodr.Line(20), 4, left_lanes=1, right_lanes=1)
        main.add_successor(xodr.ElementType.junction, 200)
        ramp.add_predecessor(xodr.ElementType.junction, 200)
        ramp.add_successor(xodr.ElementType.junction, 201)
        (
            straight.add_successor
            if flip_straight
            else straight.add_predecessor
        )(xodr.ElementType.junction, 200)
        (four.add_successor if flip_four else four.add_predecessor)(
            xodr.ElementType.junction, 201
        )
        j200 = xodr.DirectJunctionCreator(200, "split")
        if flip_straight:
            j200.add_connection(main, straight, [-1, -2, 1, 2], [1, 2, -1, -2])
        else:
            j200.add_connection(main, straight)
        j200.add_connection(main, ramp, -2, -1)
        j201 = xodr.DirectJunctionCreator(201, "ramp end")
        j201.add_connection(ramp, four, -1, 1 if flip_four else -1)

        roads = {"1": main, "2": straight, "3": ramp, "4": four}
        roads[fixed].planview.set_start_point(1, 2, np.pi / 5)
        roads[fixed].planview.adjust_geometries()
        assert _run_builder(roads) == 4

        for creator in (j200, j201):
            jid = creator.junction.id
            for connection in creator.junction.connections:
                incoming = roads[str(connection.incoming_road)]
                linked = roads[str(connection.connecting_road)]
                for incoming_lane, linked_lane in connection.links:
                    np.testing.assert_allclose(
                        _lane_inner_edge(
                            incoming,
                            incoming_lane,
                            _connects_with_end(incoming, jid),
                        ),
                        _lane_inner_edge(
                            linked,
                            linked_lane,
                            _connects_with_end(linked, jid),
                        ),
                        atol=1e-6,
                    )


def _rotate(theta, x, y, h):
    c, s = np.cos(theta), np.sin(theta)
    return c * x - s * y, s * x + c * y, h + theta


def _same_heading(h1, h2):
    return abs((h1 - h2 + np.pi) % (2 * np.pi) - np.pi) < 1e-6


class TestAdjustablePlanviewJunction:
    """AdjustablePlanview roads reached through a junction (item 13): every lane
    pair the junction links must meet, and the headings must match."""

    @pytest.mark.parametrize("theta", [0, 2.3])
    @pytest.mark.parametrize("adjustable_incoming", [True, False])
    @pytest.mark.parametrize(
        "layout", ["same", "wide", "wide_widening", "narrow"]
    )
    @pytest.mark.parametrize("neighbor_end", [False, True])
    @pytest.mark.parametrize("adjustable_end", [True, False])
    def test_direct_junction(
        self, adjustable_end, neighbor_end, layout, adjustable_incoming, theta
    ):
        """road A (fixed) - Adjustable - direct junction - road B (fixed).
        Physically A ends at x=0 and B starts at x=60; adjustable_end/neighbor_end
        say which end of the Adjustable/B touches the junction."""
        same_direction = adjustable_end != neighbor_end
        sign = 1 if same_direction else -1
        if layout == "same":
            adj_lanes, b_lanes, adj_lane, b_lane = (2, 2), (2, 2), None, None
        elif layout in ("wide", "wide_widening"):
            adj_lanes, adj_lane, b_lane = (2, 2), -2, -1 * sign
            b_lanes = (0, 1) if b_lane < 0 else (1, 0)
        else:
            adj_lanes, adj_lane, b_lane = (0, 1), -1, -2 * sign
            b_lanes = (2, 2)
        width = (
            dict(lane_width=3, lane_width_end=4)
            if layout == "wide_widening"
            else {}
        )
        adjustable = xodr.create_road(
            xodr.AdjustablePlanview(), 1, adj_lanes[0], adj_lanes[1], **width
        )
        road_a = xodr.create_road(xodr.Line(20), 0, adj_lanes[0], adj_lanes[1])
        # different lane widths show which road's lanes the offset is summed on;
        # without an offset all lanes are linked, so they need the same width
        road_b = xodr.create_road(
            xodr.Line(20),
            2,
            b_lanes[0],
            b_lanes[1],
            lane_width=3 if layout == "same" else 3.5,
        )

        # Adjustable - A (road link) on the end that does not touch the junction
        if adjustable_end:
            adjustable.add_predecessor(
                xodr.ElementType.road, 0, xodr.ContactPoint.end
            )
            road_a.add_successor(
                xodr.ElementType.road, 1, xodr.ContactPoint.start
            )
            road_a.planview.set_start_point(*_rotate(theta, -20, 0, 0))
            adjustable.add_successor(xodr.ElementType.junction, 100)
        else:
            adjustable.add_successor(
                xodr.ElementType.road, 0, xodr.ContactPoint.start
            )
            road_a.add_predecessor(
                xodr.ElementType.road, 1, xodr.ContactPoint.end
            )
            road_a.planview.set_start_point(*_rotate(theta, 0, 0, np.pi))
            adjustable.add_predecessor(xodr.ElementType.junction, 100)
        if neighbor_end:
            road_b.add_successor(xodr.ElementType.junction, 100)
            road_b.planview.set_start_point(*_rotate(theta, 80, 10, np.pi))
        else:
            road_b.add_predecessor(xodr.ElementType.junction, 100)
            road_b.planview.set_start_point(*_rotate(theta, 60, 10, 0))
        road_a.planview.adjust_geometries()
        road_b.planview.adjust_geometries()

        creator = xodr.DirectJunctionCreator(100, "direct")
        lanes = () if adj_lane is None else (adj_lane, b_lane)
        if adjustable_incoming:
            creator.add_connection(adjustable, road_b, *lanes)
        else:
            creator.add_connection(road_b, adjustable, *lanes[::-1])

        roads = {"0": road_a, "1": adjustable, "2": road_b}
        assert _run_builder(roads) == 3
        assert not isinstance(adjustable.planview, xodr.AdjustablePlanview)

        adj_h = (
            adjustable.planview.get_end_point()
            if adjustable_end
            else adjustable.planview.get_start_point()
        )[2]
        b_h = (
            road_b.planview.get_end_point()
            if neighbor_end
            else road_b.planview.get_start_point()
        )[2]
        assert _same_heading(adj_h, b_h if same_direction else b_h + np.pi)
        checked = 0
        for connection in creator.junction.connections:
            incoming = roads[str(connection.incoming_road)]
            linked = roads[str(connection.connecting_road)]
            for incoming_lane, linked_lane in connection.links:
                np.testing.assert_allclose(
                    _lane_inner_edge(
                        incoming,
                        incoming_lane,
                        _connects_with_end(incoming, 100),
                    ),
                    _lane_inner_edge(
                        linked, linked_lane, _connects_with_end(linked, 100)
                    ),
                    atol=1e-6,
                )
                checked += 1
        assert checked > 0

    @pytest.mark.parametrize("theta", [0, 2.3])
    @pytest.mark.parametrize("offset", [None, -2, -1, 1, 2])
    def test_common_junction_creator(self, offset, theta):
        """road1 (fixed) - common junction - Adjustable (connected with its start) - road4 (fixed)"""
        road1 = xodr.create_road(xodr.Line(100), 1, 2, 2)
        road1.planview.set_start_point(*_rotate(theta, 0, 0, 0))
        adjustable = xodr.create_road(xodr.AdjustablePlanview(), 2, 2, 2)
        road4 = xodr.create_road(xodr.Line(100), 4, 2, 2)
        road4.planview.set_start_point(*_rotate(theta, 300, 50, 0))
        jc = xodr.CommonJunctionCreator(100, "my junc")
        jc.add_incoming_road_cartesian_geometry(road1, 0, 0, 0, "successor")
        jc.add_incoming_road_cartesian_geometry(
            adjustable, 30, 0, -np.pi, "predecessor"
        )
        if offset is None:
            jc.add_connection(1, 2)
        else:
            jc.add_connection(1, 2, offset, offset)
        road4.add_predecessor(xodr.ElementType.road, 2, xodr.ContactPoint.end)
        adjustable.add_successor(
            xodr.ElementType.road, 4, xodr.ContactPoint.start
        )
        road1.planview.adjust_geometries()
        road4.planview.adjust_geometries()

        roads = {
            str(r.id): r
            for r in [road1, adjustable, road4] + jc.get_connecting_roads()
        }
        assert _run_builder(roads) == len(roads)
        for connecting in jc.get_connecting_roads():
            create_lane_links(connecting, road1)
            create_lane_links(connecting, adjustable)
            errors = _linked_lane_errors(roads, connecting)
            assert errors and max(errors) < 1e-6, errors
        np.testing.assert_allclose(
            adjustable.planview.get_end_point(),
            road4.planview.get_start_point(),
            atol=1e-6,
        )

    @pytest.mark.parametrize("offset", [0, -1, 1])
    def test_hand_made_common_junction_at_the_end(self, offset):
        """CommonJunctionCreator rejects an AdjustablePlanview connected with its
        end, but a hand-made junction can still do it: the end of the Adjustable
        must meet the connecting road (with its lane offset)"""
        road0 = xodr.create_road(xodr.Line(20), 0, 2, 2)
        road0.planview.set_start_point(0, 0, 0)
        adjustable = xodr.create_road(xodr.AdjustablePlanview(), 1, 2, 2)
        road2 = xodr.create_road(xodr.Line(50), 2, 2, 2)
        road2.planview.set_start_point(130, 40, 0)
        right = 1 if offset < 0 else 0
        connecting = xodr.create_road(
            xodr.Line(30),
            10,
            left_lanes=1 - right if offset else 2,
            right_lanes=right if offset else 2,
            road_type=100,
        )
        road0.add_successor(xodr.ElementType.road, 1, xodr.ContactPoint.start)
        adjustable.add_predecessor(
            xodr.ElementType.road, 0, xodr.ContactPoint.end
        )
        adjustable.add_successor(xodr.ElementType.junction, 100)
        road2.add_predecessor(xodr.ElementType.junction, 100)
        connecting.add_predecessor(
            xodr.ElementType.road, 1, xodr.ContactPoint.end, lane_offset=offset
        )
        connecting.add_successor(
            xodr.ElementType.road,
            2,
            xodr.ContactPoint.start,
            lane_offset=offset,
        )

        road0.planview.adjust_geometries()
        road2.planview.adjust_geometries()
        roads = {"0": road0, "1": adjustable, "2": road2, "10": connecting}
        assert _run_builder(roads) == 4
        create_lane_links(connecting, adjustable)
        create_lane_links(connecting, road2)
        errors = _linked_lane_errors(roads, connecting)
        assert errors and max(errors) < 1e-6, errors

    def test_lanes_from_neighbors_through_a_junction(self):
        main = xodr.create_road(
            xodr.AdjustablePlanview(),
            1,
            left_lanes=None,
            right_lanes=None,
            center_road_mark=None,
        )
        pre = xodr.create_road(xodr.Line(10), 0)
        neighbor = xodr.create_road(xodr.Line(10), 2)
        pre.add_successor(xodr.ElementType.road, 1, xodr.ContactPoint.start)
        main.add_predecessor(xodr.ElementType.road, 0, xodr.ContactPoint.end)
        main.add_successor(xodr.ElementType.junction, 200)
        neighbor.add_predecessor(xodr.ElementType.junction, 200)
        main.succ_direct_junction[2] = 0
        neighbor.pred_direct_junction[1] = 0
        factory = RoadBuilder(
            {"0": pre, "1": main, "2": neighbor}
        ).create_factories()[1]
        assert factory.main is main
        with pytest.raises(xodr.UndefinedRoadNetwork):
            factory.create_road_adjusters()[0]

    def test_nothing_connected_through_the_junction(self):
        pre = xodr.create_road(xodr.Line(10), 0)
        main = xodr.create_road(xodr.AdjustablePlanview(), 1)
        pre.add_successor(xodr.ElementType.road, 1, xodr.ContactPoint.start)
        main.add_predecessor(xodr.ElementType.road, 0, xodr.ContactPoint.end)
        main.add_successor(xodr.ElementType.junction, 200)
        factories = RoadBuilder({"0": pre, "1": main}).create_factories()
        with pytest.raises(xodr.UndefinedRoadNetwork, match="junction 200"):
            [a for f in factories for a in f.create_road_adjusters()]


_SIDES = ["predecessor", "successor"]
_CONTACTS = [xodr.ContactPoint.start, xodr.ContactPoint.end]


def _link(road, side, element_type, element_id, contact_point=None):
    add = road.add_predecessor if side == "predecessor" else road.add_successor
    if contact_point is None:
        add(element_type, element_id)
    else:
        add(element_type, element_id, contact_point)


def _end_of(side):
    return (
        xodr.ContactPoint.start
        if side == "predecessor"
        else xodr.ContactPoint.end
    )


def _side_at(contact_point):
    return (
        "predecessor"
        if contact_point == xodr.ContactPoint.start
        else "successor"
    )


def _create_all(roads):
    return [
        a
        for f in RoadBuilder(roads).create_factories()
        for a in f.create_road_adjusters()
    ]


class TestConnectionSanityCheck:
    """item 15: links between two roads must agree, like the old
    _connection_sanity_check. A neighbour that links back at the wrong end or
    with the wrong contact point is a MixingDrivingDirection, a neighbour that
    does not link back at all is an UndefinedRoadNetwork."""

    @pytest.mark.parametrize("adjustable", [False, True])
    @pytest.mark.parametrize(
        "back_side,back_contact",
        list(itertools.product(_SIDES, _CONTACTS)) + [(None, None)],
    )
    @pytest.mark.parametrize("main_contact", _CONTACTS)
    @pytest.mark.parametrize("main_side", _SIDES)
    def test_two_roads(
        self, main_side, main_contact, back_side, back_contact, adjustable
    ):
        main = xodr.create_road(
            xodr.AdjustablePlanview() if adjustable else xodr.Line(10), 1
        )
        neighbor = xodr.create_road(xodr.Line(10), 2)
        _link(main, main_side, xodr.ElementType.road, 2, main_contact)
        roads = {"1": main, "2": neighbor}
        if adjustable:
            # an AdjustablePlanview needs a road on its other side too
            other_side = (
                "successor" if main_side == "predecessor" else "predecessor"
            )
            other = xodr.create_road(xodr.Line(10), 3)
            _link(
                main,
                other_side,
                xodr.ElementType.road,
                3,
                xodr.ContactPoint.start,
            )
            other.add_predecessor(
                xodr.ElementType.road, 1, _end_of(other_side)
            )
            roads["3"] = other
        if back_side is not None:
            _link(neighbor, back_side, xodr.ElementType.road, 1, back_contact)

        if back_side is None:
            with pytest.raises(
                xodr.UndefinedRoadNetwork, match="does not link back"
            ):
                _create_all(roads)
        elif back_side == _side_at(main_contact) and back_contact == _end_of(
            main_side
        ):
            _create_all(roads)
        else:
            with pytest.raises(xodr.MixingDrivingDirection):
                _create_all(roads)

    @pytest.mark.parametrize("incoming_side", _SIDES + [None])
    @pytest.mark.parametrize("contact", _CONTACTS)
    def test_connecting_road(self, contact, incoming_side):
        """a connecting road's contact point must name the end of the incoming
        road that links to the junction"""
        incoming = xodr.create_road(xodr.Line(10), 0)
        connecting = xodr.create_road(xodr.Line(10), 1, road_type=100)
        outgoing = xodr.create_road(xodr.Line(10), 2)
        connecting.add_predecessor(xodr.ElementType.road, 0, contact)
        connecting.add_successor(
            xodr.ElementType.road, 2, xodr.ContactPoint.start
        )
        outgoing.add_predecessor(xodr.ElementType.junction, 100)
        if incoming_side is not None:
            _link(incoming, incoming_side, xodr.ElementType.junction, 100)
        roads = {"0": incoming, "1": connecting, "2": outgoing}

        if incoming_side is None:
            with pytest.raises(
                xodr.UndefinedRoadNetwork, match="junction 100"
            ):
                _create_all(roads)
        elif incoming_side == _side_at(contact):
            _create_all(roads)
        else:
            with pytest.raises(xodr.MixingDrivingDirection):
                _create_all(roads)

    def test_missing_contact_point(self):
        main = xodr.create_road(xodr.Line(10), 1)
        neighbor = xodr.create_road(xodr.Line(10), 2)
        main.add_successor(xodr.ElementType.road, 2)
        neighbor.add_predecessor(
            xodr.ElementType.road, 1, xodr.ContactPoint.end
        )
        with pytest.raises(xodr.MixingDrivingDirection):
            _create_all({"1": main, "2": neighbor})


class TestPlanviewMismatchCheck:
    """adjust_startpoints warns about linked roads that do not meet."""

    @staticmethod
    def _two_roads(pre_start=None, suc_start=None):
        pre = xodr.create_road(xodr.Line(10), 1)
        suc = xodr.create_road(xodr.Line(10), 2)
        pre.add_successor(xodr.ElementType.road, 2, xodr.ContactPoint.start)
        suc.add_predecessor(xodr.ElementType.road, 1, xodr.ContactPoint.end)
        if pre_start is not None:
            pre.planview.set_start_point(*pre_start)
        if suc_start is not None:
            suc.planview.set_start_point(*suc_start)
        odr = xodr.OpenDrive("check")
        odr.add_road(pre)
        odr.add_road(suc)
        return odr

    @staticmethod
    def _mismatch_warnings(odr):
        with warnings.catch_warnings(record=True) as record:
            warnings.simplefilter("always")
            odr.adjust_startpoints()
        return [
            str(w.message) for w in record if "do not meet" in str(w.message)
        ]

    @pytest.mark.parametrize(
        "pre_start, suc_start",
        [(None, None), ((0, 0, 0), (10, 0, 0)), ((5, 5, 1), None)],
        ids=["placed", "both_fixed_meeting", "one_fixed"],
    )
    def test_roads_that_meet(self, pre_start, suc_start):
        odr = self._two_roads(pre_start, suc_start)
        assert self._mismatch_warnings(odr) == []

    def test_fixed_roads_apart(self):
        odr = self._two_roads((0, 0, 0), (13, 4, 0))
        # one message for the pair, though both roads see the gap
        assert self._mismatch_warnings(odr) == [
            "Road 1 (end) and road 2 (start) are linked but do not meet: "
            "5 m apart, headings differ by 0 rad."
        ]

    def test_fixed_roads_with_different_headings(self):
        odr = self._two_roads((0, 0, 0), (10, 0, 0.5))
        (message,) = self._mismatch_warnings(odr)
        assert "headings differ by 0.5 rad" in message

    def test_pose_mismatch_is_the_same_from_both_roads(self):
        odr = self._two_roads((0, 0, 0), (13, 4, 0.5))
        for road in odr.roads.values():
            road.planview.adjust_geometries()
        mismatches = []
        for factory in RoadBuilder(odr.roads).create_factories():
            (adjuster,) = factory.create_road_adjusters()
            connection = (
                adjuster.successor_connection
                or adjuster.predecessor_connection
            )
            mismatches.append(connection.pose_mismatch())
        assert mismatches[0] == pytest.approx(mismatches[1])
        assert mismatches[0][1] == pytest.approx(0.5)

    def test_unplaced_neighbor_is_not_checked(self):
        odr = self._two_roads((0, 0, 0))
        odr.roads["1"].planview.adjust_geometries()
        factory = next(
            f
            for f in RoadBuilder(odr.roads).create_factories()
            if f.main is odr.roads["1"]
        )
        (adjuster,) = factory.create_road_adjusters()
        assert adjuster.check() == []

    def test_adjustable_planview_adjuster_finds_nothing(self):
        main = xodr.create_road(
            xodr.AdjustablePlanview(), 1, left_lanes=1, right_lanes=1
        )
        pre = xodr.create_road(xodr.Line(10), 0)
        suc = xodr.create_road(xodr.Line(10), 2)
        main.add_predecessor(xodr.ElementType.road, 0, xodr.ContactPoint.end)
        main.add_successor(xodr.ElementType.road, 2, xodr.ContactPoint.start)
        pre.add_successor(xodr.ElementType.road, 1, xodr.ContactPoint.start)
        suc.add_predecessor(xodr.ElementType.road, 1, xodr.ContactPoint.end)
        pre.planview.set_start_point(0, 0, 0)
        suc.planview.set_start_point(50, 20, 0.3)
        odr = xodr.OpenDrive("check")
        for road in (pre, main, suc):
            odr.add_road(road)
        # the AdjustablePlanview is fitted between its neighbors, so the
        # neighbors' check of the links finds it in place
        assert self._mismatch_warnings(odr) == []


class TestCommonJunctionOffsetSide:
    """The connecting roads of a CommonJunctionCreator fit both incoming roads.

    Both incoming roads are fixed where the junction creator was told they
    are, and their left and right lanes have different widths, so a lane
    offset taken from the wrong side of an incoming road shows up as a gap.
    """

    @staticmethod
    def _road(road_id, left, right, start):
        lanesection = xodr.LaneSection(0, xodr.Lane())
        for width in left:
            lanesection.add_left_lane(xodr.Lane(a=width))
        for width in right:
            lanesection.add_right_lane(xodr.Lane(a=width))
        lanes = xodr.Lanes()
        lanes.add_lanesection(lanesection)
        planview = xodr.PlanView(*start)
        planview.add_geometry(xodr.Line(60))
        return xodr.Road(road_id, planview, lanes)

    # (connection of road 1, connection of road 2, lane on 1, lane on 2),
    # only lanes with a consistent driving direction
    CASES = [
        (c1, c2, a, b)
        for c1, c2 in itertools.product(["successor", "predecessor"], repeat=2)
        for a, b in itertools.product([-2, -1, 1, 2], repeat=2)
        if (a < 0) == (c1 == "successor")
        and (b < 0) == (c2 == "predecessor")
        or (a > 0) == (c1 == "successor")
        and (b > 0) == (c2 == "predecessor")
    ]

    @pytest.mark.parametrize("c1, c2, lane_1, lane_2", CASES)
    def test_connecting_road_meets_both(self, c1, c2, lane_1, lane_2):
        road_1 = self._road(
            1,
            [4.0, 3.0],
            [2.0, 3.5],
            (-60, 0, 0) if c1 == "successor" else (0, 0, np.pi),
        )
        road_2 = self._road(
            2,
            [1.0, 1.5],
            [5.0, 8.0],
            (
                (40, -40, -np.pi / 2)
                if c2 == "predecessor"
                else (40, -100, np.pi / 2)
            ),
        )
        odr = xodr.OpenDrive("offset_side")
        odr.add_road(road_1)
        odr.add_road(road_2)
        junction_creator = xodr.CommonJunctionCreator(100, "j", startnum=3)
        junction_creator.add_incoming_road_cartesian_geometry(
            road_1, 0.0, 0.0, 0.0, c1
        )
        junction_creator.add_incoming_road_cartesian_geometry(
            road_2, 40.0, -40.0, np.pi / 2, c2
        )
        junction_creator.add_connection(1, 2, lane_1, lane_2)
        odr.add_junction_creator(junction_creator)
        with warnings.catch_warnings(record=True) as record:
            warnings.simplefilter("always")
            odr.adjust_roads_and_lanes()
        assert [
            str(w.message) for w in record if "do not meet" in str(w.message)
        ] == []
