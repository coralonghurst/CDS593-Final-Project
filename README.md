# PrivRate: Differentially Private Course Review Aggregation

**PrivRate** is a prototype course review aggregator built for **CDS 593 (Privacy-Conscious Computer Systems)** at Boston University. It releases $\varepsilon$-differentially private ($\varepsilon$-DP) course star ratings and tag histograms, and keeps a persistent per-course privacy budget ledger that freezes outputs once the budget is spent, which blocks query-averaging attacks.

See the final report for the design rationale and full evaluation.

## Key Features
- **Bounded inputs:** Star ratings are clamped to $[1.0, 5.0]$ and free-text comments are replaced by six predefined tags. Neighboring datasets differ in one student's review (the review count $N$ is public), so $\Delta_{\text{rating}} = 4.0 / N$ and $\Delta_{\text{tags}} = 2$.
- **CSPRNG-backed Laplace mechanism:** Noise is drawn by inverse-CDF Laplace sampling from Python's OS cryptographic RNG (`secrets.SystemRandom`) rather than the default Mersenne Twister.
- **Persistent per-course budget ledger:** Each course has a semester budget ($\varepsilon_{\text{total}} = 2.0$) stored in SQLite. Each fresh query deducts $\varepsilon_{\text{rating}} + \varepsilon_{\text{tags}}$ (sequential composition).
- **Budget-exhaustion caching:** Once the remaining budget is below the query cost, PrivRate serves the last cached noisy summary at no additional privacy cost.
- **Comparison dashboard:** A Flask UI shows the public DP summary next to the raw ground truth, with a budget bar, noise indicator, tag charts, and a small-class warning when $N < 35$.

## Repository Structure
```text
privrate/
├── app/
│   ├── database.py        # SQLAlchemy engine, SessionLocal, and init_db()
│   ├── dp_engine.py       # CSPRNG Laplace sampler, DP aggregators, and budget ledger
│   ├── main.py            # Flask REST API and demo dashboard
│   └── models.py          # ORM schema: Review and CourseBudget tables
├── scripts/
│   ├── seed_data.py       # Seeds 7 synthetic courses (N = 5 to 200)
│   └── benchmark.py       # Q1 (RMSE), Q2 (N* threshold), Q3 (latency) evaluations
├── plots/                 # Figures written by benchmark.py
└── requirements.txt
```

## Setup
Requires **Python 3.10+** (tested on Windows 11 with Conda and Python 3.12).

```bash
pip install -r requirements.txt
```

## Running the Project
1. **Seed the SQLite database** (safe to re-run; it clears existing data first):
   ```bash
   python scripts/seed_data.py
   ```
   This creates seven synthetic courses, from a 5-student seminar (`CDS-790`) to a 200-student lecture (`CDS-110`), each with $\varepsilon_{\text{total}} = 2.0$.

2. **Start the API and dashboard:**
   ```bash
   python -m app.main
   ```
   Open **http://127.0.0.1:5000**. Default query costs are `eps_rating = 0.25` and `eps_tags = 0.25` (0.50 per query), so each course allows 4 fresh queries before freezing.

3. **Run the benchmarks and regenerate the plots:**
   ```bash
   python scripts/benchmark.py
   ```
   Prints the Q1, Q2, and Q3 results and saves the figures to `plots/`.

## API Endpoints
| Method & Path | Description |
| :--- | :--- |
| `GET /` | Demo dashboard |
| `GET /api/courses` | List courses and their budget state |
| `GET /api/courses/<course_id>/summary` | Budget-checked DP summary (`?eps_rating=0.25&eps_tags=0.25`) |
| `POST /api/courses/<course_id>/reviews` | Submit a review (`{"rating": 4.5, "tag": "clear_lectures"}`) |
| `POST /api/courses/<course_id>/reset_budget` | Start a new semester budget and clear the cache |
| `GET /api/courses/<course_id>/compare` | DP output plus raw ground truth |

> **Demo only:** `/compare` and the dashboard's raw-value panel return exact statistics and must be disabled in any real deployment. `reset_budget` must be restricted to administrators, since anyone who can reset a budget can undo the ledger.