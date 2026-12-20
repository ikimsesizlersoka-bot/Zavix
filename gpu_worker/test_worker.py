"""Offline tests: synthetic frames, no GPU, no paid provider."""
import tempfile
import threading
import time
import unittest
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from gpu_worker.engine import Cancelled, assemble_segments, run_ffmpeg, verify_video
from gpu_worker.worker import create_app

TOKEN = "test-only-" + "x" * 40
AUTH = {"Authorization": "Bearer " + TOKEN}
def payload(**kwargs):
    return {"request_id": str(uuid4()), "prompt": "Kırmızı bir kuş gökyüzünde uçuyor.",
            "ratio": "9:16", "duration": 5, **kwargs}

class FakeEngine:
    def __init__(self, ready=True):
        self.ready = ready
        self.started = threading.Event()
        self.release = threading.Event()
        self.calls = 0

    def readiness(self):
        return self.ready, "test GPU hazır" if self.ready else "GPU yok"

    def generate(self, config, output, report, is_cancelled):
        self.calls += 1
        self.started.set()
        report(40, "Test sahnesi")
        while not self.release.wait(.01):
            if is_cancelled():
                raise Cancelled()
        if is_cancelled():
            raise Cancelled()
        # This is a test fixture, never used by the production WanEngine.
        run_ffmpeg("-f", "lavfi", "-i", "color=c=red:s=480x832:r=16", "-t", "5",
                   "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", str(output))
        report(93, "Test çıktı")
        return {"duration": 5, "width": 480, "height": 832, "fps": 16}

class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.engine = FakeEngine()
        self.app = create_app(token=TOKEN, directory=Path(self.tmp.name), engine=self.engine)
        self.client = TestClient(self.app)

    def tearDown(self):
        self.engine.release.set()
        self.app.state.store.executor.shutdown(wait=True)
        self.client.close()
        self.tmp.cleanup()

    def wait(self, job, expected):
        for _ in range(400):
            s = self.client.get("/jobs/" + job, headers=AUTH).json()
            if s["status"] == expected:
                return s
            time.sleep(.02)
        self.fail(s)

    def test_auth_and_validation(self):
        self.assertEqual(self.client.get("/health").status_code, 401)
        self.assertEqual(self.client.post("/jobs", json=payload()).status_code, 401)
        self.assertEqual(self.client.get("/health", headers=AUTH).json()["fps"], 16)
        for req in [payload(duration=7), payload(prompt=" "), payload(ratio="3:2"),
                    payload(duration=60), payload(prompt="x"*2001)]:
            self.assertEqual(self.client.post("/jobs", json=req, headers=AUTH).status_code, 422)
        self.engine.ready = False
        self.assertEqual(self.client.post("/jobs", json=payload(), headers=AUTH).status_code, 503)

    def test_idempotency_queue_and_video(self):
        req = payload()
        job = req["request_id"]
        self.assertEqual(self.client.post("/jobs", json=req, headers=AUTH).status_code, 202)
        self.assertTrue(self.engine.started.wait(2))
        self.assertEqual(self.client.post("/jobs", json=req, headers=AUTH).status_code, 202)
        self.assertEqual(self.client.post("/jobs", json={**req,"prompt":"Farklı"}, headers=AUTH).status_code, 409)
        self.assertEqual(self.client.post("/jobs", json=payload(), headers=AUTH).status_code, 409)
        self.assertEqual(self.client.get(f"/jobs/{job}/video", headers=AUTH).status_code, 404)
        self.engine.release.set()
        state = self.wait(job, "succeeded")
        self.assertEqual(state["progress"], 100)
        self.assertNotIn("fingerprint", state)
        self.assertEqual(self.engine.calls, 1)
        response = self.client.get(f"/jobs/{job}/video", headers={**AUTH,"Range":"bytes=0-99"})
        self.assertEqual(response.status_code, 206)
        self.assertEqual(len(response.content), 100)
        self.assertEqual(self.client.get(f"/jobs/{job}/video").status_code, 401)

    def test_cancel(self):
        req = payload()
        job = req["request_id"]
        self.assertEqual(self.client.post("/jobs", json=req, headers=AUTH).status_code, 202)
        self.assertTrue(self.engine.started.wait(2))
        self.assertTrue(self.client.post(f"/jobs/{job}/cancel", headers=AUTH).json()["cancel_requested"])
        self.wait(job, "canceled")
        self.assertEqual(self.client.get(f"/jobs/{job}/video", headers=AUTH).status_code, 404)

    def test_native_fps_and_long_duration(self):
        directory = Path(self.tmp.name)
        segments = []
        for i, color in enumerate(["red","blue"]):
            path = directory / f"native-{i}.mp4"
            run_ffmpeg("-f", "lavfi", "-i", f"color=c={color}:s=480x832:r=16",
                       "-frames:v", "81", "-c:v", "libx264", "-preset", "ultrafast", str(path))
            segments.append(path)
        output = directory / "long.mp4"
        result = assemble_segments(segments, output, "9:16")
        self.assertEqual(result["duration"], 10)
        self.assertEqual((result["width"], result["height"], result["fps"], result["scenes"]), (468,832,16,2))
        verify_video(output, 10, 468, 832)

if __name__ == "__main__":
    unittest.main()
