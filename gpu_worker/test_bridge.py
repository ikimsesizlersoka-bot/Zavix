"""Bridge tests with an actual loopback worker and mocked Flask boundary."""
import os
import socket
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import uvicorn
from dkvideo_local_video import BASE, WorkerClient, WorkerError, register_local_video, safe_id
from gpu_worker.test_worker import FakeEngine, TOKEN, payload
from gpu_worker.worker import create_app

class BridgeTests(unittest.TestCase):
    def test_configuration_and_invalid_url(self):
        with patch.dict(os.environ, {"DKVIDEO_GPU_ENABLED":"0"}, clear=True):
            with self.assertRaises(WorkerError):
                WorkerClient.configured()
        for url in ["http://example.com", "https://user:pass@example.com", "https://example.com?secret=1"]:
            with self.assertRaises(WorkerError):
                WorkerClient(url, TOKEN)
        with self.assertRaises(WorkerError):
            WorkerClient("https://example.com", "short")
        with self.assertRaises(WorkerError):
            safe_id("../file")
        self.assertEqual(safe_id(str(uuid4())).__len__(), 36)

    def test_loopback_api_and_range(self):
        with tempfile.TemporaryDirectory() as td:
            engine = FakeEngine()
            app = create_app(token=TOKEN, directory=Path(td), engine=engine)
            listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
            server = uvicorn.Server(uvicorn.Config(app, log_level="error", lifespan="off"))
            thread = threading.Thread(target=server.run, kwargs={"sockets":[listener]}, daemon=True)
            thread.start()
            try:
                for _ in range(100):
                    if server.started:
                        break
                    time.sleep(.02)
                self.assertTrue(server.started)
                client = WorkerClient(f"http://127.0.0.1:{port}", TOKEN)
                self.assertTrue(client.json("/health")["ready"])
                req = payload()
                job = client.json("/jobs", req)
                self.assertEqual(job["id"], req["request_id"])
                engine.release.set()
                for _ in range(400):
                    record = client.json("/jobs/"+job["id"])
                    if record["status"] == "succeeded":
                        break
                    time.sleep(.02)
                self.assertEqual(record["status"], "succeeded")
                with client.open("/jobs/"+job["id"]+"/video",
                                 extra_headers={"Range":"bytes=0-99", "Accept":"video/mp4"}) as video:
                    self.assertEqual(video.status, 206)
                    self.assertEqual(len(video.read()), 100)
                    self.assertEqual(video.headers.get_content_type(), "video/mp4")
                wrong = WorkerClient(f"http://127.0.0.1:{port}", "x"*32)
                with self.assertRaises(WorkerError) as ex:
                    wrong.json("/health")
                self.assertEqual(ex.exception.code, 503)
            finally:
                server.should_exit = True
                engine.release.set()
                thread.join(5)
                app.state.store.executor.shutdown(wait=True)
                listener.close()

    def test_route_owner_csrf_terms_and_idempotent_contract(self):
        routes={}
        class App:
            def register(self,method,path):
                def wrap(func):
                    routes[(method,path)] = func
                    return func
                return wrap
            def get(self,p): return self.register("GET",p)
            def post(self,p): return self.register("POST",p)
        data={"payload":{},"owner":False,"terms":True}
        class Reply:
            def __init__(self,body,status): self.body=body;self.status=status;self.headers={}
        flask=types.SimpleNamespace(request=types.SimpleNamespace(get_json=lambda silent=True:data["payload"],headers={}),
                                    Response=None,make_response=Reply)
        with patch.dict(sys.modules, {"flask":flask}):
            register_local_video(App(), lambda:data["owner"],lambda value:value=="valid",lambda:data["terms"])
        submit=routes[("POST",BASE+"/jobs")]
        self.assertEqual(routes[("GET",BASE+"/health")]().status,403)
        self.assertEqual(submit().status,403)
        data["owner"]=True
        self.assertEqual(submit().status,403)
        data["payload"] = dict(payload(), csrf="valid", consent=True,language="tr",style="Gerçekçi",motion="normal")
        data["terms"]=False
        self.assertEqual(submit().status,400)
        data["terms"]=True
        with patch.object(WorkerClient,"configured") as config:
            config.return_value.json.return_value={"status":"queued","id":data["payload"]["request_id"]}
            self.assertEqual(submit().status,202)
            path, sent = config.return_value.json.call_args.args
            self.assertEqual(path,"/jobs")
            self.assertEqual(sent["duration"],5)
            self.assertEqual(sent["language"],"tr")
            self.assertNotIn("csrf",sent)
            self.assertNotIn("consent",sent)
            data["payload"]["duration"]=60
            self.assertEqual(submit().status,400)
            self.assertEqual(config.return_value.json.call_count,1)

if __name__ == "__main__":
    unittest.main()
