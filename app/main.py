from flask import Flask, jsonify, render_template_string, request

from app.database import SessionLocal, init_db
from app.dp_engine import query_course_dp, query_course_raw
from app.models import ALLOWED_TAGS, CourseBudget, Review

app = Flask(__name__)

DEMO_HTML = """
<!DOCTYPE html>
<html>
<head>
  <title>PrivRate — DP Course Review Aggregator</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 900px; margin: 2rem auto; padding: 0 1rem; color: #1f2937; }
    h1 { margin-bottom: 0.25rem; }
    .subtitle { color: #4b5563; margin-bottom: 1.5rem; }
    .controls { display: flex; gap: 0.75rem; align-items: center; margin-bottom: 1.5rem; flex-wrap: wrap; }
    select, input, button { padding: 0.5rem 0.75rem; font-size: 0.95rem; border-radius: 6px; border: 1px solid #d1d5db; }
    button { background: #2563eb; color: white; border: none; cursor: pointer; font-weight: 600; }
    button:hover { background: #1d4ed8; }
    button.secondary { background: #4b5563; }
    .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 1.25rem; }
    .card { border: 1px solid #e5e7eb; border-radius: 8px; padding: 1.25rem; background: #f9fafb; }
    .badge { display: inline-block; padding: 0.2rem 0.55rem; border-radius: 999px; font-size: 0.8rem; font-weight: 600; }
    .ok { background: #dcfce7; color: #166534; }
    .warn { background: #fee2e2; color: #991b1b; }
    .big-num { font-size: 2.25rem; font-weight: 700; margin: 0.5rem 0; }
    table { width: 100%; border-collapse: collapse; margin-top: 0.75rem; font-size: 0.9rem; }
    td, th { text-align: left; padding: 0.35rem 0.25rem; border-bottom: 1px solid #e5e7eb; }
  </style>
</head>
<body>
  <h1>PrivRate</h1>
  <div class="subtitle">Differentially Private Course Review Aggregation with Entity Budget Tracking</div>

  <div class="controls">
    <label>Course:
      <select id="courseSelect">
        {% for c in courses %}
        <option value="{{ c.course_id }}">{{ c.course_id }} — {{ c.course_name }}</option>
        {% endfor %}
      </select>
    </label>
    <label>&epsilon; (rating): <input id="epsRating" type="number" step="0.05" min="0.05" max="2.0" value="0.25" style="width:70px;"></label>
    <label>&epsilon; (tags): <input id="epsTags" type="number" step="0.05" min="0.05" max="2.0" value="0.25" style="width:70px;"></label>
    <button onclick="runQuery()">Run DP Query</button>
    <button class="secondary" onclick="resetBudget()">Reset Budget</button>
  </div>

  <div id="output" class="grid" style="display:none;">
    <div class="card">
      <h3>Public DP Output (Student View)</h3>
      <div id="budgetBadge"></div>
      <div class="big-num" id="dpAvg">—</div>
      <div id="budgetStats" style="font-size:0.9rem; color:#4b5563;"></div>
      <table><thead><tr><th>Tag</th><th>Noisy Count</th></tr></thead><tbody id="dpTags"></tbody></table>
    </div>
    <div class="card">
      <h3>Raw Ground Truth (Internal Only)</h3>
      <span class="badge warn">Unprotected Baseline</span>
      <div class="big-num" id="rawAvg">—</div>
      <div id="sampleSize" style="font-size:0.9rem; color:#4b5563;"></div>
      <table><thead><tr><th>Tag</th><th>Exact Count</th></tr></thead><tbody id="rawTags"></tbody></table>
    </div>
  </div>

  <script>
    async function runQuery() {
      const cid = document.getElementById('courseSelect').value;
      const er = document.getElementById('epsRating').value;
      const et = document.getElementById('epsTags').value;
      const res = await fetch(`/api/courses/${cid}/compare?eps_rating=${er}&eps_tags=${et}`);
      const data = await res.json();

      document.getElementById('output').style.display = 'grid';
      document.getElementById('dpAvg').innerText = data.dp.dp_average_rating.toFixed(2) + " / 5.0";
      document.getElementById('rawAvg').innerText = data.raw.true_average_rating.toFixed(2) + " / 5.0";
      document.getElementById('sampleSize').innerText = `Exact sample size N = ${data.dp.review_count}`;
      document.getElementById('budgetStats').innerText =
        `Spent ε: ${data.dp.spent_epsilon} / ${data.dp.total_epsilon} (Queries: ${data.dp.query_count})`;

      const badge = document.getElementById('budgetBadge');
      badge.innerHTML = data.dp.budget_exhausted
        ? '<span class="badge warn">Budget Exhausted — Serving Cached Summary</span>'
        : '<span class="badge ok">Fresh ε-DP Query Executed</span>';

      const dpBody = document.getElementById('dpTags');
      const rawBody = document.getElementById('rawTags');
      dpBody.innerHTML = '';
      rawBody.innerHTML = '';
      for (const [tag, count] of Object.entries(data.dp.dp_tag_counts)) {
        dpBody.innerHTML += `<tr><td>${tag}</td><td>${count}</td></tr>`;
        rawBody.innerHTML += `<tr><td>${tag}</td><td>${data.raw.true_tag_counts[tag]}</td></tr>`;
      }
    }

    async function resetBudget() {
      const cid = document.getElementById('courseSelect').value;
      await fetch(`/api/courses/${cid}/reset_budget`, { method: 'POST' });
      runQuery();
    }
  </script>
</body>
</html>
"""


@app.route("/")
def index():
    db = SessionLocal()
    try:
        courses = db.query(CourseBudget).all()
        return render_template_string(DEMO_HTML, courses=courses)
    finally:
        db.close()


@app.route("/api/courses", methods=["GET"])
def list_courses():
    db = SessionLocal()
    try:
        courses = db.query(CourseBudget).all()
        return jsonify(
            [
                {
                    "course_id": c.course_id,
                    "course_name": c.course_name,
                    "total_epsilon": c.total_epsilon,
                    "spent_epsilon": c.spent_epsilon,
                    "query_count": c.query_count,
                }
                for c in courses
            ]
        )
    finally:
        db.close()


@app.route("/api/courses/<course_id>/summary", methods=["GET"])
def get_dp_summary(course_id: str):
    eps_rating = float(request.args.get("eps_rating", 0.25))
    eps_tags = float(request.args.get("eps_tags", 0.25))
    if eps_rating <= 0 or eps_tags <= 0:
        return jsonify({"error": "Epsilon parameters must be positive."}), 400

    db = SessionLocal()
    try:
        result = query_course_dp(db, course_id, eps_rating=eps_rating, eps_tags=eps_tags)
        return jsonify(result)
    except ValueError as e:
        return jsonify({"error": str(e)}), 404
    finally:
        db.close()


@app.route("/api/courses/<course_id>/compare", methods=["GET"])
def compare_dp_vs_raw(course_id: str):
    """Demo/evaluation endpoint comparing DP output against ground truth."""
    eps_rating = float(request.args.get("eps_rating", 0.25))
    eps_tags = float(request.args.get("eps_tags", 0.25))
    if eps_rating <= 0 or eps_tags <= 0:
        return jsonify({"error": "Epsilon parameters must be positive."}), 400

    db = SessionLocal()
    try:
        dp_res = query_course_dp(db, course_id, eps_rating=eps_rating, eps_tags=eps_tags)
        raw_avg, raw_tags = query_course_raw(db, course_id)
        return jsonify(
            {
                "dp": dp_res,
                "raw": {
                    "true_average_rating": raw_avg,
                    "true_tag_counts": raw_tags,
                },
            }
        )
    except ValueError as e:
        return jsonify({"error": str(e)}), 404
    finally:
        db.close()


@app.route("/api/courses/<course_id>/reviews", methods=["POST"])
def submit_review(course_id: str):
    payload = request.get_json(silent=True) or {}
    rating = payload.get("rating")
    tag = payload.get("tag")

    if rating is None or not (1.0 <= float(rating) <= 5.0):
        return jsonify({"error": "Rating must be between 1.0 and 5.0."}), 400
    if tag not in ALLOWED_TAGS:
        return jsonify({"error": f"Tag must be one of {ALLOWED_TAGS}."}), 400

    db = SessionLocal()
    try:
        course = db.query(CourseBudget).filter(CourseBudget.course_id == course_id).first()
        if not course:
            return jsonify({"error": f"Course '{course_id}' not found."}), 404

        review = Review(course_id=course_id, rating=float(rating), tag=tag)
        db.add(review)
        db.commit()
        return jsonify({"status": "created", "course_id": course_id}), 201
    finally:
        db.close()


@app.route("/api/courses/<course_id>/reset_budget", methods=["POST"])
def reset_course_budget(course_id: str):
    db = SessionLocal()
    try:
        course = db.query(CourseBudget).filter(CourseBudget.course_id == course_id).first()
        if not course:
            return jsonify({"error": f"Course '{course_id}' not found."}), 404

        course.spent_epsilon = 0.0
        course.query_count = 0
        course.cached_noisy_avg = None
        course.cached_noisy_tags = None
        db.commit()
        return jsonify({"status": "reset", "course_id": course_id})
    finally:
        db.close()


if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=5000)