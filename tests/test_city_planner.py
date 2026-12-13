"""Kiểm thử không cần mạng, dùng cùng các tệp tuyến với ứng dụng."""
from datetime import datetime, timedelta
from unittest import TestCase
from unittest.mock import patch

import requests

from src.db import DEFAULT_TZ
from src.services import city_planner, walking
from src.services.city_planner import nearby, plan, walk_leg
from src.services.service_hours import check_legs, latest_departure_for_stop, next_departure_for_stop, operating
from src.services.walking import MapUnavailable, nearest, places


def dt(day, hour, minute=0):
    return datetime(2026, 12, day, hour, minute, tzinfo=DEFAULT_TZ)


class ScheduleTests(TestCase):
    @patch("src.services.service_hours._departures_index")
    def test_timetable_exact_boundary_overnight_and_wait_limit(self, index):
        index.return_value = {("X", "TimeTableOut"): [6 * 3600, 23 * 3600 + 55 * 60]}
        self.assertEqual(next_departure_for_stop("X", True, 10, dt(14, 0, 5)), (dt(14, 0, 5), 0, None))
        self.assertEqual(next_departure_for_stop("X", True, 10, dt(14, 0, 6)), (None, None, dt(14, 6, 10)))
        self.assertEqual(latest_departure_for_stop("X", True, 0, 10, dt(14, 0, 5)),
                         (dt(13, 23, 55), dt(14, 0, 5), 0))
        self.assertEqual(latest_departure_for_stop("X", True, 0, 10, dt(14, 0, 4)), (None, None, None))
        self.assertEqual(latest_departure_for_stop("X", True, 0, 10, dt(14, 1, 36)), (None, None, None))

    def test_metro_weekend_and_holiday(self):
        self.assertIsNone(operating("M1", dt(14, 22, 1)))
        self.assertTrue(operating("M1", dt(14, 22)))
        for day in (18, 19, 20, 24, 31):
            self.assertTrue(operating("M1", dt(day, 22, 45)))
            self.assertFalse(operating("M1", dt(day, 23, 1)))
        self.assertFalse(operating("M1", dt(14, 4, 59)))
        self.assertFalse(operating("M1", dt(14, 0, 1)))
        self.assertFalse(operating("M1", dt(1, 12)))
        self.assertTrue(operating("M1", dt(14, 5)))

    def test_directions_and_overnight(self):
        self.assertTrue(operating("153_VE", dt(14, 5, 10)))
        self.assertFalse(operating("153_DI", dt(14, 5, 10)))
        self.assertFalse(operating("153_VE", dt(14, 22)))
        self.assertTrue(operating("153_DI", dt(14, 22)))
        self.assertTrue(operating("TIA", dt(14, 0, 20)))
        self.assertIsNone(operating("unknown", dt(14, 11)))

    def test_last_transfer_after_close(self):
        legs = [dict(mode="bus", route_code="153_DI", from_stop_name="A", wait_minutes=4, planned_minutes=18),
                dict(mode="walk", planned_minutes=5),
                dict(mode="metro", route_code="M1", from_stop_name="B", wait_minutes=3, planned_minutes=15)]
        self.assertIn("22:06", check_legs(legs, dt(14, 21, 40)))
        self.assertIsNone(check_legs(legs, dt(18, 21, 40)))


class AddressTests(TestCase):
    def test_complex_route_reuses_sections_without_sharing_results(self):
        moment = dt(14, 8)
        a = ("Quận 5", (10.7619, 106.6822))
        b = ("Suối Tiên", city_planner.network()[0]["M1-14"])
        start = nearby(a[1], moment, online=False, by_date=True)
        end = nearby(b[1], moment, reverse=True, online=False, by_date=True)
        preview = []
        city_planner._cached_sections.cache_clear()
        self.addCleanup(city_planner._cached_sections.cache_clear)
        args = (a, b, start, end, moment)
        options, err = city_planner.plan_options(*args, backwards=True, online=False, on_first_route=preview.append)
        self.assertIsNone(err)
        self.assertEqual(preview, [options[0]])
        self.assertEqual([(o["criteria"], o["minutes"], o["fare_vnd"]) for o in options], [
            (["time"], 64.29, 31000), (["fare"], 77.45, 13000),
            (["transfers"], 66.96, 24000), (["walk"], 85.45, 27000),
        ])
        options[0]["legs"].clear()
        with patch.object(city_planner, "_path", side_effect=AssertionError("Tìm lại đường cũ")):
            again, _ = city_planner.plan_options(*args, backwards=True, online=False)
        self.assertTrue(again[0]["legs"])

    @patch("src.services.walking.requests.Session.get", side_effect=requests.Timeout)
    def test_network_timeout_does_not_repeat_for_every_leg(self, get):
        walking._service.cache_clear()
        self.addCleanup(walking._service.cache_clear)
        for i in range(3):
            with self.assertRaises(MapUnavailable):
                walking._get(f"https://foot.test/route/{i}", ())
        self.assertEqual(get.call_count, 1)
        with self.assertRaises(MapUnavailable):
            walking._get("https://places.test/search", ())
        self.assertEqual(get.call_count, 2)

    @patch("src.services.walking._get")
    def test_geocode_and_local(self, api):
        api.return_value = {"features": [{"geometry": {"coordinates": [106.682, 10.76]},
                                          "properties": {"street": "An Dương Vương", "housenumber": "280"}}]}
        self.assertEqual(places("280 An Duong Vuong")[0][0], ("280 An Dương Vương", (10.76, 106.682)))
        api.side_effect = MapUnavailable
        rows, warning = places("280 An Duong Vuong")
        self.assertIn("trạm", warning)
        self.assertIn("Đại học Sư Phạm", rows[0][0])
        self.assertEqual(places("10.76, 106.68")[0][0][1], (10.76, 106.68))
        self.assertEqual(places("51.50, 100.60")[0], [])

    @patch("src.services.walking._get")
    def test_nearest_by_path_and_guide(self, api):
        api.return_value = {"code": "Ok", "distances": [[0, 650, 260]], "durations": [[0, 510, 200]]}
        start = (10.76, 106.68)
        end = (10.76, 106.682)
        choices, measured = nearest(start, [("near", (10.76, 106.681)), ("far", end)])
        self.assertTrue(measured)
        self.assertEqual(choices[0][1], "far")
        api.return_value = {"routes": [{"duration": 200, "distance": 260,
                                        "geometry": {"coordinates": [start[::-1], end[::-1]]},
                                        "legs": [{"steps": [{"maneuver": {"type": "turn", "modifier": "left"},
                                                             "distance": 200, "name": "An Dương Vương"}]}]}]}
        leg = walk_leg(("Điểm đi", "A", start), ("Trạm", "B", end))
        self.assertEqual(leg["shape"], [start, end])
        self.assertIn("Rẽ trái", leg["directions"][0])
        api.side_effect = MapUnavailable
        self.assertNotIn("shape", walk_leg(("Điểm đi", "A", start), ("Trạm", "B", end)))

    def test_real_osm_extract_when_offline(self):
        point = (10.7860641, 106.6933006)
        station = nearby(point, dt(14, 8), online=False)[0]
        leg = walk_leg(("Điểm đi", "A", point), (station["name"], station["code"], station["point"]),
                       online=False)
        self.assertTrue(leg["local_sample"])
        self.assertGreater(len(leg["shape"]), 2)
        self.assertIn("Phạm Ngọc Thạch", " ".join(leg["directions"]))
        self.assertGreater(leg["meters"], station["meters"])

    def test_route_and_reverse(self):
        a = ("Quận 5", (10.7603, 106.6823))
        b = ("Bến Thành", (10.7706, 106.69738))
        self.assertFalse(nearby(a[1], dt(14, 0, 10), online=False))
        for backwards in (False, True):
            moment = dt(14, 9)
            start = nearby(a[1], moment, online=False)
            end = nearby(b[1], moment, reverse=True, online=False)
            option, error = plan(a, b, start, end, moment, backwards, online=False)
            self.assertIsNone(error)
            legs = option["legs"]
            self.assertEqual(legs[0]["coordinates"][0], a[1])
            self.assertEqual(legs[-1]["coordinates"][-1], b[1])
            self.assertTrue(any(l.get("shape") and l["mode"] == "bus" for l in legs))
            self.assertLess(abs((legs[-1]["end_at"] if backwards else legs[0]["start_at"]) - moment),
                            timedelta(seconds=1))
            self.assertTrue(all(l["to_stop_code"] == r["from_stop_code"] for l, r in zip(legs, legs[1:])))
