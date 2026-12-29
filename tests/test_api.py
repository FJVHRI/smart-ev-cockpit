"""离线回归。每个测试使用新的本地 HTTP 服务与 SQLite 临时库。"""
import json
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from urllib.parse import quote

from api_sandbox import ROOT, temporary_api

ORDERS = "/service/orders"
CAR = "/vehicles/1"
CHARGE = CAR + "/charging"
# 测试用透明画布与合成笔迹均为 100 × 50 的 RGBA PNG。
BLANK = (
    "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAGQAAAAyCAYAAACqNX6+AAAAK0lEQVR4nO3BAQ0A"
    "AADCoPdPbQ43oAAAAAAAAAAAAAAAAAAAAAAAAADo0gBOUgABkUS+FwAAAABJRU5ErkJggg=="
)
collection = json.loads((ROOT / "docs" / "Api.json").read_text(encoding="utf-8"))
MARK = next(v["value"] for v in collection["variable"] if v["key"] == "signature")


def order(**changes):
    return {
        "type": "常规保养", "city": "天津市", "stationId": 1, "vehicleId": 1,
        "date": (date.today() + timedelta(days=3)).isoformat(), "time": "10:30",
        "contact": "测试车主", "phone": "13800000000", "requestId": "test-key-001",
        **changes,
    }


class ApiRegression(unittest.TestCase):
    def setUp(self):
        context = temporary_api()
        self.server = context.__enter__()
        self.addCleanup(context.__exit__, None, None, None)

    def call(self, path, body=None, expected=200):
        status, data = self.server.call(path, body)
        self.assertEqual(status, expected, (path, data))
        if expected >= 400:
            self.assertTrue(data["message"])
        return data

    def test_restart_keeps_weather_controls_and_orders(self):
        selected = self.call("/weather/current", {"city": "北京市"})
        self.call(CAR + "/lock", {"locked": False})
        booking = self.call(ORDERS, order())
        self.server.stop()
        self.server.start()
        self.assertEqual(self.call("/weather/current")["city"], "北京市")
        self.assertEqual(self.call("/weather/forecast"), selected["forecast"])
        self.assertFalse(self.call(CAR)["locked"])
        self.assertEqual(self.call(ORDERS + "/" + booking["id"])["status"], "已预约")

    def test_weather_invalid_city_preserves_selection(self):
        initial = self.call("/weather/current")
        self.call("/weather/current", {"city": "不存在市"}, 400)
        self.assertEqual(self.call("/weather/current"), initial)
        self.assertEqual(len(self.call("/weather/forecast?city=" + quote("哈尔滨市"))), 7)
        self.assertEqual(self.call("/weather/current")["city"], initial["city"])

    def test_unknown_vehicle_and_boolean_fields(self):
        self.call("/vehicles/999", expected=404)
        for value in ["false", 0, None]:
            with self.subTest(value=value):
                self.call(CAR + "/lock", {"locked": value}, 400)
        self.assertIs(self.call(CAR)["locked"], True)

    def test_location_rejects_non_text(self):
        before = self.call("/chargers")
        for location in (False, 0):
            with self.subTest(location=location):
                self.call("/chargers", {"name": "测试桩", "location": location}, 400)
        self.assertEqual(self.call("/chargers"), before)

    def test_nonfinite_number_rejected_before_unlock(self):
        payload = b'{"locked":false,"extra":NaN}'
        self.assertEqual(self.server.call_raw("POST", CAR + "/lock", payload)[0], 400)
        self.assertTrue(self.call(CAR)["locked"])

    def test_duplicate_keys_rejected_before_action(self):
        payload = b'{"locked":false,"locked":true}'
        events = self.call(CAR + "/events")
        self.assertEqual(self.server.call_raw("POST", CAR + "/lock", payload)[0], 400)
        self.assertEqual(self.call(CAR + "/events"), events)

    def test_unsupported_methods_return_json(self):
        for method in ("PUT", "PATCH", "DELETE"):
            with self.subTest(method=method):
                status, data = self.server.call_raw(method, CAR)
                self.assertEqual(status, 405)
                self.assertTrue(data["message"])

    def test_charger_power_and_target_boundaries(self):
        for power in [0, 181, -1, True]:
            with self.subTest(power=power):
                self.call("/chargers", {"name": "功率测试", "power": power}, 400)
        for target in [78, 101]:
            with self.subTest(target=target):
                self.call(CHARGE + "/start", {"chargerId": 1, "target": target}, 400)
        self.assertFalse(self.call("/chargers/1")["busy"])

    def test_two_cars_compete_for_one_charger(self):
        second = self.call("/vehicles", {"model": "测试车", "plate": "津AD11223"})
        def start(vehicle_id):
            return self.server.call(f"/vehicles/{vehicle_id}/charging/start", {"chargerId": 1})[0]

        with ThreadPoolExecutor(2) as pool:
            codes = list(pool.map(start, [1, second["id"]]))
        self.assertCountEqual(codes, [200, 409])
        self.assertEqual(sum(c["charging"] for c in self.call("/vehicles")), 1)

    def test_stop_charging_freezes_power_and_records_history(self):
        initial = self.call(CHARGE + "/start", {"chargerId": 1})
        time.sleep(0.8)
        stop = self.call(CHARGE + "/stop", {})
        self.assertGreater(stop["battery"], initial["battery"])
        self.assertGreater(stop["energy"], 0)
        self.assertFalse(self.call("/chargers/1")["busy"])
        self.assertEqual(self.call(CHARGE)["power"], 0)
        record = self.call(CHARGE + "/history")[0]
        self.assertEqual(record["status"], "已停止")
        self.assertEqual(record["endBattery"], self.call(CAR)["battery"])

    def test_target_reached_without_manual_stop(self):
        fast = self.call("/chargers", {"name": "测试快充", "power": 180})
        self.call(CHARGE + "/start", {"chargerId": fast["id"], "target": 79})
        # 90 kWh 的 1% 需 0.9 kWh。180 kW、120 倍速下仅需约 0.15 秒。
        time.sleep(0.5)
        self.assertFalse(self.call("/chargers/" + str(fast["id"]))["busy"])
        self.assertEqual(self.call(CAR)["battery"], 79)
        self.assertFalse(self.call(CHARGE)["charging"])
        self.assertEqual(self.call(CHARGE + "/history")[0]["status"], "已完成")

    def test_booking_rejects_invalid_input(self):
        original = self.call(ORDERS)
        for changes in [
            {"phone": "10086"}, {"contact": " "}, {"stationId": 3},
            {"date": "2022-02-30"}, {"date": "2000-01-01"}, {"time": "07:59"},
            {"time": "18:01"}, {"time": "12:60"},
        ]:
            with self.subTest(changes=changes):
                self.call(ORDERS, order(**changes), 400)
        self.assertEqual(self.call(ORDERS), original)

    def test_signature_must_have_visible_marks(self):
        for signature in ["", "data:image/png;base64,YWJj", BLANK]:
            with self.subTest(length=len(signature)):
                self.call(ORDERS, order(type="车辆维修", planIds=[1], signature=signature), 400)

    def test_repair_price_and_repeated_payment(self):
        payload = order(type="车辆维修", planIds=[1, 3], signature=MARK, price=1)
        created = self.call(ORDERS, payload)
        self.assertEqual(created["price"], 1760)
        self.assertEqual(created["days"], 2)
        self.assertEqual(created["status"], "待支付")
        detail = ORDERS + "/" + created["id"]
        for _ in range(2):
            self.assertEqual(self.call(detail + "/pay", {})["status"], "已预约")
        self.assertEqual(self.call(detail)["signature"], MARK)

    def test_concurrent_identical_orders_are_idempotent(self):
        before = len(self.call(ORDERS))
        with ThreadPoolExecutor(4) as pool:
            ids = list(pool.map(lambda _: self.call(ORDERS, order())["id"], range(4)))
        self.assertEqual(len(set(ids)), 1)
        self.assertEqual(len(self.call(ORDERS)), before + 1)
        self.call(ORDERS, order(time="11:00"), 409)

    def test_cancel_frees_same_vehicle_slot(self):
        first = self.call(ORDERS, order())
        replacement = order(requestId="test-key-002")
        self.call(ORDERS, replacement, 409)
        path = ORDERS + "/" + first["id"] + "/cancel"
        self.assertEqual(self.call(path, {})["status"], "已取消")
        self.assertNotEqual(self.call(ORDERS, replacement)["id"], first["id"])

    def test_half_up_and_duplicate_violations(self):
        rows = self.call("/analytics/summary")
        self.assertEqual([row["group"] for row in rows], ["70后", "80后", "90后"])
        row = rows[-1]
        self.assertEqual((row["total"], row["violated"]), (64, 20))
        self.assertEqual((row["violationRate"], row["cleanRate"]), (31.3, 68.8))
        records = self.call("/analytics/violations")
        vehicle_ids = {r["carId"] for r in records}
        self.assertGreater(len(records), len(vehicle_ids))
        self.assertEqual(sum(r["violated"] for r in rows), len(vehicle_ids))


if __name__ == "__main__":
    unittest.main()
