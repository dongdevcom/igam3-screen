import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import uptime_kuma
import kuma_screen


class KumaTest(unittest.TestCase):
    def test_auto_alerts_only_when_needed(self):
        good = dict(name="Healthy", status=1, ping=8, uptime=1)
        rows = [good] + [dict(good, name="Issue", status=s) for s in (0, 2, 3, 4)]
        def labels(data, tick):
            with patch("PIL.ImageDraw.ImageDraw.text") as draw:
                kuma_screen.render(data, (480, 320), "auto", tick, 0)
                return [call.args[1] for call in draw.call_args_list]
        self.assertNotIn("Issue", labels(rows, 0))
        self.assertEqual(labels(rows, 1).count("Issue"), 4)
        self.assertNotIn("Healthy", labels(rows, 1))
        self.assertIn("Healthy", labels(rows, 2))
        self.assertIn("Healthy", labels([good], 1))

    def test_page_maintenance(self):
        notice = dict(title="Thử nghiệm hệ thống", description="Kiểm tra mạng",
                      status="under-maintenance", active=True)
        page = {"maintenanceList": [notice, dict(notice, active=False)]}
        notices = uptime_kuma.maintenance(page)
        self.assertEqual(notices, [(notice["title"], notice["description"])])
        self.assertEqual(uptime_kuma.maintenance({}), [])
        rows = [dict(status=1, name="A", ping=2, uptime=1)]
        for size in ((480, 320), (320, 480)):
            frame = kuma_screen.render(rows, size, "auto", 0, 0, notices=notices)
            self.assertEqual(frame.getpixel((13, 210)), (120, 172, 255))
            clear = kuma_screen.render(rows, size, "auto", 0, 0)
            self.assertNotEqual(frame.tobytes(), clear.tobytes())

    def test_url(self):
        self.assertEqual(uptime_kuma.api("https://example.org/sub/status/all/?a=1"),
                         ("https://example.org/sub/api/status-page/", "all"))
        for url in ("file:///status/a", "https://a/status/", "http://a/status/../foo", "https://a"):
            with self.assertRaises(ValueError):
                uptime_kuma.api(url)

    def test_parse_and_draw(self):
        page = {"publicGroupList": [{"name": "test", "monitorList": [
            {"id": i, "name": "Máy chủ " + str(i) * 50} for i in range(26)]}]}
        beats = {"heartbeatList": {str(i): [{"status": 1}, {"status": i % 4, "ping": 0}]
                                   for i in range(25)}, "uptimeList": {"0_24": 0}}
        rows = uptime_kuma.parse(page, beats)
        self.assertEqual([r["status"] for r in rows[:4]], [0, 1, 2, 3])
        self.assertEqual(rows[-1]["status"], 4)
        self.assertEqual(rows[0]["uptime"], 0)
        for size in ((480, 320), (320, 480)):
            for layout in ("overview", "grid", "list", "auto"):
                for tick in range(6):
                    self.assertEqual(kuma_screen.render(rows, size, layout, tick, 72, True).size, size)
            self.assertEqual(kuma_screen.render([], size, "auto", 0, 0, error=True).size, size)

    def test_missing_data(self):
        with self.assertRaises(ValueError):
            uptime_kuma.parse({"publicGroupList": []}, {})
        with patch("requests.get", side_effect=TimeoutError):
            with self.assertRaises(TimeoutError):
                uptime_kuma.fetch("https://example.org/status/all")


if __name__ == "__main__":
    unittest.main()
