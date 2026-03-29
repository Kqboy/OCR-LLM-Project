"""
app.py  —  Flask 后端主入口
支持接口：
  POST /api/ocr      上传图片 → 返回识别文字
  POST /api/analyze  题目+答案 → 模型分析结果
  POST /api/save     保存错题到本地 JSON 文件
  GET  /api/errors   读取错题本列表
"""

import json
import os
from datetime import datetime
from flask import Flask, request, jsonify
from flask_cors import CORS

from ocr import ocr_image
from spark_analysis import analyze_homework

app = Flask(__name__)
CORS(app)  # 允许跨域（微信开发者工具本地调试需要）

ERROR_BOOK_FILE = "error_book.json"   # 错题保存文件

# ─────────────────────────────────────────
# 工具：读 / 写错题文件
# ─────────────────────────────────────────
def _load_errors():
    if not os.path.exists(ERROR_BOOK_FILE):
        return []
    with open(ERROR_BOOK_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def _save_errors(records):
    with open(ERROR_BOOK_FILE, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)


# ─────────────────────────────────────────
# 接口 1：OCR 识别
# ─────────────────────────────────────────
@app.route("/api/ocr", methods=["POST"])
def ocr_api():
    print("files:", request.files)
    try:
        if "file" not in request.files:
            return jsonify({"error": "没有上传图片"}), 400
        file = request.files["file"]
        if file.filename == "":
            return jsonify({"error": "空文件"}), 400
        text = ocr_image(file.read())
        print("📝 OCR 识别结果：\n", text)
        return jsonify({"text": text})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ─────────────────────────────────────────
# 接口 2：大模型分析
# ─────────────────────────────────────────
@app.route("/api/analyze", methods=["POST"])
def analyze():
    data = request.json or {}
    question = data.get("question", "").strip()
    student_answer = data.get("student_answer", "").strip()

    if not question or not student_answer:
        return jsonify({"error": "缺少题目或学生答案"}), 400

    try:
        result = analyze_homework(question, student_answer)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ─────────────────────────────────────────
# 接口 3：保存错题
# ─────────────────────────────────────────
@app.route("/api/save", methods=["POST"])
def save_error():
    data = request.json or {}
    question = data.get("question", "").strip()
    student_answer = data.get("student_answer", "").strip()
    analysis = data.get("analysis", {})

    if not question:
        return jsonify({"error": "题目不能为空"}), 400

    records = _load_errors()
    record = {
        "id": int(datetime.now().timestamp() * 1000),
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "question": question,
        "student_answer": student_answer,
        "analysis": analysis,
    }
    records.insert(0, record)   # 最新的放最前
    _save_errors(records)
    return jsonify({"success": True, "id": record["id"]})


# ─────────────────────────────────────────
# 接口 4：获取错题本
# ─────────────────────────────────────────
@app.route("/api/errors", methods=["GET"])
def get_errors():
    records = _load_errors()
    return jsonify(records)


# ─────────────────────────────────────────
# 删除单条错题
# ─────────────────────────────────────────
@app.route("/api/errors/<int:error_id>", methods=["DELETE"])
def delete_error(error_id):
    records = _load_errors()
    records = [r for r in records if r.get("id") != error_id]
    _save_errors(records)
    return jsonify({"success": True})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)