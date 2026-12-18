# PrivRate: Differentially Private Course Review Aggregation

**PrivRate** is a prototype course review aggregator built for **CDS 593 (Privacy-Conscious Computer Systems)** at Boston University. It enforces $\varepsilon$-differential privacy ($\varepsilon$-DP) on bounded course star ratings and categorical feedback tag histograms, paired with a persistent per-course privacy budget ledger that freezes outputs once exhausted to prevent query-averaging attacks.

## Key Features
- **Bounded Inputs & Sensitivity:** Star ratings are clamped to $[1.0, 5.0]$ ($\Delta_{\text{rating}} = 4.0 / N$) and free-text comments are replaced by six predefined tags ($\Delta_{\text{tags}} = 1$).
- **CSPRNG-Backed Laplace Mechanism:** Noise is drawn via inverse-CDF Laplace sampling powered by Python's OS-backed cryptographic RNG (`secrets.SystemRandom`) rather than predictable Mersenne Twister PRNGs.
- **Persistent Per-Course Privacy Ledger:** Inspired by *PrivateKube*, each course has a finite semester budget ($\varepsilon_{\text{total}} = 2.0$) stored in SQLite. Each fresh query deducts $\varepsilon_{\text{rating}} + \varepsilon_{\text{tags}}$ via sequential composition.
- **Budget Exhaustion Caching:** Once a course's remaining budget drops below the requested query cost, PrivRate serves the last cached noisy summary with zero additional privacy loss—keeping the platform usable while blocking query-averaging attacks.
- **Interactive Comparison Dashboard:** Side-by-side Flask UI comparing public $\varepsilon$-DP summaries against raw ground truth, complete with a budget progress bar, noise delta indicator, tag bar charts, and an automatic small-class warning banner when $N < 36$.

## Repository Structure
```text
privrate/
├── app/
│   ├── database.py        # SQLAlchemy engine, SessionLocal, and init_db()
│   ├── dp_engine.py       # CSPRNG Laplace sampler, DP aggregators, and budget ledger
│   ├── main.py            # Flask REST API and interactive side-by-side demo UI
│   └── models.py          # ORM schema: Review and CourseBudget tables
├── scripts/
│   ├── seed_data.py       # Seeds 7 synthetic courses (N = 5 to 200)
│   └── benchmark.py       # Runs Q1 (RMSE), Q2 (N* threshold), and Q3 (latency) evaluations
├── plots/
│   ├── rmse_vs_sample_size.png
│   ├── small_class_feasibility.png
│   └── latency_comparison.png
└── requirements.txt
```

## Setup & Installation
Requires **Python 3.10+** (tested on Windows 11 with Conda / Python 3.12).

```bash
pip install -r requirements.txt
```

## Running the Project
1. **Seed the synthetic SQLite database (idempotent):**
   ```bash
   python scripts/seed_data.py
   ```
   Populates 7 synthetic courses spanning small seminars to large lectures:

   | Course ID | Course Name | Sample Size ($N$) | Total Budget ($\varepsilon_{\text{total}}$) |
   | :--- | :--- | :---: | :---: |
   | `CDS-790` | Advanced Topics in Privacy Seminar | 5 | 2.0 |
   | `CDS-610` | Graduate Research Colloquium | 10 | 2.0 |
   | `CDS-593` | Privacy-Conscious Computer Systems | 15 | 2.0 |
   | `CDS-540` | Statistical Machine Learning | 25 | 2.0 |
   | `CDS-505` | Data Engineering at Scale | 50 | 2.0 |
   | `CDS-310` | Algorithms & Data Structures | 100 | 2.0 |
   | `CDS-110` | Introduction to Data Science | 200 | 2.0 |

2. **Start the Flask API and interactive demo UI:**
   ```bash
   python -m app.main
   ```
   Open **`http://127.0.0.1:5000`** in your browser. Default query costs are `eps_rating = 0.25` and `eps_tags = 0.25` (`0.50` per query, allowing 4 fresh queries per `2.0` budget before freezing on the 5th).

3. **Run the evaluation benchmarks & regenerate plots:**
   ```bash
   python scripts/benchmark.py
   ```
   Outputs Q1 (RMSE), Q2 ($N^*$ feasibility threshold), and Q3 (latency) tables to the terminal and saves figures to `plots/`.

