"""DKVideo independent Wan GPU worker — private pilot, not a public API."""
import os, sys, secrets, subprocess, threading, time, shutil
from pathlib import Path
from flask import Flask, request, jsonify, send_file
from hmac import compare_digest

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16384
ROOT = Path(os.environ.get("DKAI_WAN_DIR", "/opt/Wan2.2")).resolve()
MODEL = Path(os.environ.get("DKAI_MODEL_DIR", "/models/Wan2.2-TI2V-5B")).resolve()
OUT = Path(os.environ.get("DKAI_OUTPUT_DIR", "./dkai-output")).resolve()
OUT.mkdir(parents=True, exist_ok=True)
TOKEN = os.environ.get("DKAI_WORKER_TOKEN", "")
SIZES = {"16:9": "1280*704", "9:16": "704*1280"}
jobs = {}
lock = threading.Lock()

@app.before_request
def auth():
    if len(TOKEN) < 32 or not compare_digest(request.headers.get("Authorization","").encode(), ("Bearer "+TOKEN).encode()):
        return jsonify(error="Unauthorized"), 401

def ready():
    return (ROOT/"generate.py").is_file() and MODEL.is_dir() and bool(shutil.which("ffprobe")) and bool(shutil.which("nvidia-smi"))

@app.get("/health")
def health():
    return jsonify(ready=ready(), model="Wan2.2-TI2V-5B")

def run_job(jid, prompt, ratio):
    target = OUT/(jid+".mp4")
    try:
        cmd = [sys.executable, str(ROOT/"generate.py"), "--task", "ti2v-5B", "--size", SIZES[ratio], "--ckpt_dir", str(MODEL), "--offload_model", "True", "--convert_model_dtype", "--t5_cpu", "--prompt", prompt, "--save_file", str(target)]
        with (OUT/(jid+".log")).open("wb") as log:
            subprocess.run(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=1800)
        probe = subprocess.run(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=width,height,avg_frame_rate:format=duration","-of","json",str(target)],capture_output=True,text=True,check=True,timeout=30)
        import json
        info=json.loads(probe.stdout)
        if not info.get("streams") or float(info["format"]["duration"]) <= 0:
            raise RuntimeError("invalid output")
        with lock: jobs[jid].update(status="complete", metadata=info)
    except Exception as exc:
        target.unlink(missing_ok=True)
        with lock: jobs[jid].update(status="error", error=type(exc).__name__)

@app.post("/jobs")
def submit():
    data=request.get_json(silent=True)
    if not isinstance(data,dict): return jsonify(error="Invalid JSON"),400
    prompt=data.get("prompt")
    ratio=data.get("ratio","9:16")
    if not isinstance(prompt,str) or not 1<=len(prompt.strip())<=2000 or not isinstance(ratio,str) or ratio not in SIZES:
        return jsonify(error="Invalid prompt or ratio"),400
    if not ready(): return jsonify(error="Worker not configured"),503
    with lock:
        if any(j["status"]=="running" for j in jobs.values()): return jsonify(error="GPU busy"),409
        for old,j in list(jobs.items()):
            if time.time()-j["created"]>86400:
                for suffix in (".mp4",".log"): (OUT/(old+suffix)).unlink(missing_ok=True)
                del jobs[old]
        jid=secrets.token_hex(16)
        jobs[jid]={"status":"running","created":time.time()}
        threading.Thread(target=run_job,args=(jid,prompt.strip(),ratio),daemon=True).start()
    return jsonify(id=jid,status="running"),202

@app.get("/jobs/<jid>")
def status(jid):
    with lock:
        job=jobs.get(jid)
        return (jsonify(dict(job)) if job else (jsonify(error="Not found"),404))

@app.get("/jobs/<jid>/video")
def video(jid):
    with lock:
        if jobs.get(jid,{}).get("status")!="complete":return jsonify(error="Not ready"),404
    return send_file(OUT/(jid+".mp4"),mimetype="video/mp4",as_attachment=request.args.get("download")=="1",download_name="DKVideo-"+jid+".mp4")

if __name__=="__main__":
    app.run(host="127.0.0.1",port=int(os.environ.get("PORT","8000")),threaded=True)
