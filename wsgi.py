"""Render entry point: fail closed until private configuration is provided."""
import os

required = ("MONGODB_URI", "SECRET_KEY", "ADMIN_PASSWORD")
if any(not os.environ.get(key) for key in required):
    from flask import Flask
    app = Flask(__name__)
    @app.get("/")
    def setup_pending():
        return """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>DHWANI · Setup pending</title><body style="background:#f4f1fa;color:#28213c;font:18px system-ui;padding:10vh 8vw"><h1>dhwani ✳</h1><h2>Annotation Studio</h2><p>The service is online. Database and private configuration are pending.</p><p>Only the project administrator can finish setup in the hosting dashboard.</p></body></html>"""
else:
    from app import app
