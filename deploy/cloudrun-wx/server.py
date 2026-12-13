"""云托管入口：监听 PORT（CloudRun 注入），启用 CORS，启动时初始化云端 PG 数据。"""
import os

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from backend.app import app as flask_app, seed

PORT = int(os.environ.get("PORT", "80"))


# CORS：允许线上静态页面域名调用本 API
def _add_cors(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, PATCH, DELETE, OPTIONS"
    return response


flask_app.after_request(_add_cors)


@flask_app.before_request
def _preflight():
    if request.method == "OPTIONS":
        return jsonify({"code": 0}), 200


if __name__ == "__main__":
    try:
        seed()
    except Exception as e:
        print("seed warning:", e)
    print(f"zhiyue api listening on {PORT}")
    flask_app.run(host="0.0.0.0", port=PORT, debug=False, use_reloader=False)
