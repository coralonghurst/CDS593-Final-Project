from flask import Flask, jsonify, render_template_string, request

from app.database import SessionLocal, init_db
from app.dp_engine import query_course_dp, query_course_raw
from app.models import ALLOWED_TAGS, CourseBudget, Review

app = Flask(__name__)

DEMO_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>PrivRate — DP Course Review Aggregator</title>
  <style>
    :root {
      --bg: #f1f5f9;
      --surface: #ffffff;
      --border: #e2e8f0;
      --text: #0f172a;
      --muted: #64748b;
      --primary: #2563eb;
      --primary-hover: #1d4ed8;
      --accent: #0f172a;
      --ok-bg: #dcfce7;
      --ok-text: #166534;
      --warn-bg: #fef3c7;
      --warn-text: #92400e;
      --err-bg: #fee2e2;
      --err-text: #991b1b;
    }

    * { box-sizing: border-box; }
    body {
      font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      margin: 0;
      padding: 0 0 3rem;
    }

    .hero {
      background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
      color: #ffffff;
      padding: 2rem 1.5rem 2.75rem;
      margin-bottom: -1.75rem;
    }
    .hero-inner {
      max-width: 980px;
      margin: 0 auto;
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 1rem;
    }
    .brand { display: flex; align-items: center; gap: 0.75rem; }
    .brand-icon {
      width: 42px; height: 42px; border-radius: 10px;
      background: rgba(255, 255, 255, 0.14);
      display: grid; place-items: center;
      font-size: 1.35rem;
    }
    h1 { margin: 0; font-size: 1.75rem; letter-spacing: -0.02em; }
    .subtitle { margin: 0.2rem 0 0; color: #cbd5e1; font-size: 0.95rem; }
    .pill-meta {
      background: rgba(255, 255, 255, 0.12);
      border: 1px solid rgba(255, 255, 255, 0.2);
      padding: 0.35rem 0.8rem;
      border-radius: 999px;
      font-size: 0.82rem;
      font-weight: 500;
    }

    .container { max-width: 980px; margin: 0 auto; padding: 0 1.25rem; }

    .controls-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 1rem 1.25rem;
      box-shadow: 0 4px 16px rgba(15, 23, 42, 0.06);
      display: flex;
      flex-wrap: wrap;
      gap: 0.9rem;
      align-items: flex-end;
      margin-bottom: 1.25rem;
    }
    .field { display: flex; flex-direction: column; gap: 0.3rem; }
    .field label {
      font-size: 0.75rem; font-weight: 600;
      text-transform: uppercase; letter-spacing: 0.04em;
      color: var(--muted);
    }
    select, input {
      padding: 0.55rem 0.75rem;
      font-size: 0.95rem;
      border-radius: 8px;
      border: 1px solid #cbd5e1;
      background: #f8fafc;
      color: var(--text);
    }
    select { min-width: 290px; }
    input[type="number"] { width: 88px; }
    select:focus, input:focus {
      outline: 2px solid #93c5fd;
      border-color: var(--primary);
      background: #fff;
    }

    .btn-group { display: flex; gap: 0.5rem; margin-left: auto; }
    button {
      padding: 0.6rem 1.05rem;
      font-size: 0.92rem;
      font-weight: 600;
      border-radius: 8px;
      border: none;
      cursor: pointer;
      transition: transform 0.08s ease, background 0.15s ease;
    }
    button:active { transform: scale(0.98); }
    button.primary { background: var(--primary); color: #fff; }
    button.primary:hover { background: var(--primary-hover); }
    button.secondary { background: #e2e8f0; color: #1e293b; }
    button.secondary:hover { background: #cbd5e1; }

    .banner {
      display: none;
      padding: 0.75rem 1rem;
      border-radius: 10px;
      margin-bottom: 1.25rem;
      font-size: 0.9rem;
      font-weight: 500;
      border: 1px solid transparent;
    }
    .banner.warn {
      display: block;
      background: var(--warn-bg);
      color: var(--warn-text);
      border-color: #fde68a;
    }

    .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 1.25rem; }
    @media (max-width: 760px) {
      .grid { grid-template-columns: 1fr; }
      .btn-group { margin-left: 0; }
    }

    .card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 1.35rem;
      box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
    }
    .card.dp-card { border-top: 4px solid #2563eb; }
    .card.raw-card { border-top: 4px solid #ef4444; }

    .card-header {
      display: flex; justify-content: space-between; align-items: center;
      margin-bottom: 0.85rem; gap: 0.5rem; flex-wrap: wrap;
    }
    .card-title { margin: 0; font-size: 1.08rem; font-weight: 700; }

    .badge {
      display: inline-flex; align-items: center; gap: 0.3rem;
      padding: 0.25rem 0.65rem; border-radius: 999px;
      font-size: 0.78rem; font-weight: 600;
    }
    .badge.ok { background: var(--ok-bg); color: var(--ok-text); }
    .badge.warn { background: var(--err-bg); color: var(--err-text); }
    .badge.neutral { background: #e0e7ff; color: #3730a3; }

    .metric-row {
      display: flex; align-items: baseline; justify-content: space-between;
      gap: 0.75rem; flex-wrap: wrap;
      margin: 0.35rem 0 0.75rem;
    }
    .big-num { font-size: 2.6rem; font-weight: 800; letter-spacing: -0.03em; line-height: 1; }
    .big-num span { font-size: 1.15rem; font-weight: 500; color: var(--muted); }
    .stars { color: #f59e0b; font-size: 1.15rem; letter-spacing: 0.08em; }

    .budget-box {
      background: #f8fafc;
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 0.65rem 0.8rem;
      margin-bottom: 1.1rem;
    }
    .budget-labels {
      display: flex; justify-content: space-between;
      font-size: 0.82rem; color: var(--muted); margin-bottom: 0.4rem;
    }
    .budget-labels strong { color: var(--text); }
    .progress-track {
      width: 100%; height: 8px; border-radius: 999px;
      background: #e2e8f0; overflow: hidden;
    }
    .progress-fill {
      height: 100%; width: 0%;
      border-radius: 999px;
      background: #16a34a;
      transition: width 0.35s ease, background 0.35s ease;
    }

    .tag-list { display: flex; flex-direction: column; gap: 0.6rem; margin-top: 0.75rem; }
    .tag-row { display: grid; grid-template-columns: 155px 1fr 34px; align-items: center; gap: 0.6rem; font-size: 0.86rem; }
    .tag-name { color: #334155; font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .bar-bg { height: 10px; background: #f1f5f9; border-radius: 999px; overflow: hidden; }
    .bar-fill { height: 100%; border-radius: 999px; transition: width 0.35s ease; }
    .bar-fill.dp { background: #3b82f6; }
    .bar-fill.raw { background: #64748b; }
    .tag-val { text-align: right; font-weight: 700; font-variant-numeric: tabular-nums; }

    .empty-state {
      text-align: center; padding: 3rem 1.5rem;
      background: var(--surface); border: 1px dashed #cbd5e1;
      border-radius: 12px; color: var(--muted);
    }
  </style>
</head>
<body>
  <header class="hero">
    <div class="hero-inner">
      <div class="brand">
        <div class="brand-icon">&#128737;</div>
        <div>
          <h1>PrivRate</h1>
          <p class="subtitle">Differentially Private Course Review Aggregation &amp; Budget Ledger</p>
        </div>
      </div>
      <div class="pill-meta">&epsilon;-DP &bull; CSPRNG Laplace &bull; Per-Course Ledger</div>
    </div>
  </header>

  <main class="container">
    <section class="controls-card">
      <div class="field">
        <label for="courseSelect">Course</label>
        <select id="courseSelect">
          {% for c in courses %}
          <option value="{{ c.course_id }}">{{ c.course_id }} — {{ c.course_name }}</option>
          {% endfor %}
        </select>
      </div>
      <div class="field">
        <label for="epsRating">&epsilon; (rating)</label>
        <input id="epsRating" type="number" step="0.05" min="0.05" max="2.0" value="0.25" />
      </div>
      <div class="field">
        <label for="epsTags">&epsilon; (tags)</label>
        <input id="epsTags" type="number" step="0.05" min="0.05" max="2.0" value="0.25" />
      </div>
      <div class="btn-group">
        <button class="primary" onclick="runQuery()">Run DP Query</button>
        <button class="secondary" onclick="resetBudget()">Reset Budget</button>
      </div>
    </section>

    <div id="smallClassBanner" class="banner warn"></div>

    <div id="emptyState" class="empty-state">
      Select a course above and click <strong>Run DP Query</strong> to compare the public differentially private summary against the unprotected baseline.
    </div>

    <section id="output" class="grid" style="display:none;">
      <div class="card dp-card">
        <div class="card-header">
          <h3 class="card-title">Public DP Output (Student View)</h3>
          <span id="budgetBadge"></span>
        </div>

        <div class="metric-row">
          <div>
            <div class="big-num" id="dpAvg">—</div>
            <div class="stars" id="dpStars"></div>
          </div>
          <span id="noiseDelta" class="badge neutral"></span>
        </div>

        <div class="budget-box">
          <div class="budget-labels">
            <span>Privacy Budget Spent: <strong id="budgetText">—</strong></span>
            <span id="queryCountText">Queries: 0</span>
          </div>
          <div class="progress-track">
            <div id="budgetFill" class="progress-fill"></div>
          </div>
        </div>

        <div class="tag-list" id="dpTags"></div>
      </div>

      <div class="card raw-card">
        <div class="card-header">
          <h3 class="card-title">Raw Ground Truth (Internal Only)</h3>
          <span class="badge warn">Unprotected Baseline</span>
        </div>

        <div class="metric-row">
          <div>
            <div class="big-num" id="rawAvg">—</div>
            <div class="stars" id="rawStars"></div>
          </div>
          <span id="sampleSizeBadge" class="badge neutral"></span>
        </div>

        <div class="budget-box">
          <div class="budget-labels">
            <span>Exposure Risk: <strong id="exposureLabel">—</strong></span>
            <span>Exact Database Query</span>
          </div>
          <div class="progress-track">
            <div class="progress-fill" style="width:100%; background:#ef4444;"></div>
          </div>
        </div>

        <div class="tag-list" id="rawTags"></div>
      </div>
    </section>
  </main>

  <script>
    function formatTag(tag) {
      return tag.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
    }

    function renderStars(val) {
      const full = Math.round(val);
      return '★'.repeat(Math.max(0, Math.min(5, full))) + '☆'.repeat(Math.max(0, 5 - full));
    }

    async function runQuery() {
      const cid = document.getElementById('courseSelect').value;
      const er = document.getElementById('epsRating').value;
      const et = document.getElementById('epsTags').value;
      const res = await fetch(`/api/courses/${cid}/compare?eps_rating=${er}&eps_tags=${et}`);
      const data = await res.json();

      document.getElementById('emptyState').style.display = 'none';
      document.getElementById('output').style.display = 'grid';

      const dpVal = data.dp.dp_average_rating;
      const rawVal = data.raw.true_average_rating;
      const diff = dpVal - rawVal;
      const n = data.dp.review_count;

      document.getElementById('dpAvg').innerHTML = `${dpVal.toFixed(2)} <span>/ 5.0</span>`;
      document.getElementById('dpStars').textContent = renderStars(dpVal);
      document.getElementById('rawAvg').innerHTML = `${rawVal.toFixed(2)} <span>/ 5.0</span>`;
      document.getElementById('rawStars').textContent = renderStars(rawVal);

      document.getElementById('noiseDelta').textContent = `Noise Δ: ${diff >= 0 ? '+' : ''}${diff.toFixed(2)} stars`;
      document.getElementById('sampleSizeBadge').textContent = `Exact N = ${n}`;

      const banner = document.getElementById('smallClassBanner');
      if (n < 36) {
        banner.textContent = `⚠ Small-class notice: This course has N = ${n} reviews (below the N* = 36 viability cutoff at ε = 0.5). Noise swings are intentionally wider to protect individual students.`;
        banner.classList.add('warn');
        document.getElementById('exposureLabel').textContent = 'High (Small Seminar)';
      } else {
        banner.classList.remove('warn');
        document.getElementById('exposureLabel').textContent = 'Moderate (Larger Cohort)';
      }

      const pct = Math.min(100, (data.dp.spent_epsilon / data.dp.total_epsilon) * 100);
      document.getElementById('budgetText').textContent = `${data.dp.spent_epsilon} / ${data.dp.total_epsilon} ε`;
      document.getElementById('queryCountText').textContent = `Queries: ${data.dp.query_count}`;
      const fill = document.getElementById('budgetFill');
      fill.style.width = `${pct}%`;
      fill.style.background = pct >= 100 ? '#dc2626' : pct >= 70 ? '#d97706' : '#16a34a';

      const badge = document.getElementById('budgetBadge');
      badge.innerHTML = data.dp.budget_exhausted
        ? '<span class="badge warn">&#128274; Budget Exhausted — Cached</span>'
        : '<span class="badge ok">&#10003; Fresh ε-DP Query</span>';

      const allCounts = [
        ...Object.values(data.dp.dp_tag_counts),
        ...Object.values(data.raw.true_tag_counts),
        1
      ];
      const maxCount = Math.max(...allCounts);

      const dpBody = document.getElementById('dpTags');
      const rawBody = document.getElementById('rawTags');
      dpBody.innerHTML = '';
      rawBody.innerHTML = '';

      for (const [tag, count] of Object.entries(data.dp.dp_tag_counts)) {
        const rawCount = data.raw.true_tag_counts[tag] ?? 0;
        const dpWidth = Math.round((count / maxCount) * 100);
        const rawWidth = Math.round((rawCount / maxCount) * 100);

        dpBody.innerHTML += `
          <div class="tag-row">
            <span class="tag-name">${formatTag(tag)}</span>
            <div class="bar-bg"><div class="bar-fill dp" style="width:${dpWidth}%"></div></div>
            <span class="tag-val">${count}</span>
          </div>`;

        rawBody.innerHTML += `
          <div class="tag-row">
            <span class="tag-name">${formatTag(tag)}</span>
            <div class="bar-bg"><div class="bar-fill raw" style="width:${rawWidth}%"></div></div>
            <span class="tag-val">${rawCount}</span>
          </div>`;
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
