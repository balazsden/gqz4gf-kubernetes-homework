"""API boundary checks; the cluster experiments cover deployment behavior."""
import importlib.util
import pathlib
import time
import unittest

source = pathlib.Path(__file__).parents[1] / "python-app" / "app.py"
spec = importlib.util.spec_from_file_location("homework", source)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = module.app.test_client()

    def test_api_contract(self):
        self.assertEqual(self.client.get("/health").status_code, 200)
        self.assertIn("message", self.client.get("/api/message").json)
        self.assertTrue(self.client.get("/api/info").json["hostname"])

    def test_invalid_duration(self):
        for value in ("nan", "inf", "-1", "abc"):
            self.assertEqual(self.client.get(f"/api/compute?seconds={value}").status_code, 400)

    def test_real_cpu_work(self):
        result = self.client.get("/api/compute?seconds=0.1").json
        self.assertGreater(result["result"], 0)
        self.assertGreaterEqual(result["execution_time"], 0.09)

    def test_maximum_duration(self):
        started = time.monotonic()
        result = self.client.get("/api/compute?seconds=900").json
        self.assertEqual(result["requested_seconds"], 15)
        self.assertLess(time.monotonic() - started, 18)


if __name__ == "__main__":
    unittest.main()
