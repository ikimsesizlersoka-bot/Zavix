"""Isolated Studio UI test server. Never import into production."""
import ast
from pathlib import Path
from flask import Flask, Response, jsonify, request

app = Flask(__name__)
tree = ast.parse(Path(__file__).with_name("studio.py").read_text(encoding="utf-8"))
env = {}
names = {"_DK411_HTML", "_DK411_JS"}
for node in tree.body:
    targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AugAssign) else []
    if any(isinstance(t, ast.Name) and t.id in names for t in targets):
        exec(compile(ast.Module(body=[node], type_ignores=[]), "studio.py", "exec"), env)

@app.get("/")
@app.get("/studio-beta/create")
def editor():
    return Response('<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>DKVideo Studio Test</title><style>body{margin:0;background:#111}</style></head><body><p style="text-align:center;color:#aaa;font:12px system-ui">DKVideo — bağımsız editör test ortamı</p>'+env["_DK411_HTML"]+'<script src="/editor.js"></script></body></html>',mimetype="text/html")

@app.get("/editor.js")
def script():
    return Response(env["_DK411_JS"],mimetype="application/javascript")

@app.route("/studio-beta/quota", methods=["GET","POST"])
def quota():
    return jsonify(remaining=5,csrf="isolated-test",ticket="isolated-test")

@app.get("/guest-terms")
def terms():
    return jsonify(accepted=True,permissions={"image":False})

@app.post("/studio-beta/voice")
@app.post("/studio-beta/image")
def unavailable():
    return jsonify(error="Bu bağımsız test ortamında sunucu tabanlı AI araçları kapalıdır."),503

@app.get("/health")
def health():
    return jsonify(status="ok",environment="isolated-studio-test")
