import os
import sys
import time
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database import SessionLocal
from app.dp_engine import compute_dp_rating_mean, query_course_dp, query_course_raw
from app.models import CourseBudget

PLOTS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "plots"))
os.makedirs(PLOTS_DIR, exist_ok=True)


def run_rmse_benchmark(trials: int = 1000, seed: int = 123) -> pd.DataFrame:
    """Q1: Monte Carlo RMSE across varying class sizes N and epsilon values."""
    rng = np.random.default_rng(seed)
    sample_sizes = [5, 10, 15, 25, 50, 100, 200]
    epsilons = [0.1, 0.25, 0.5, 1.0, 2.0]

    records = []
    for n in sample_sizes:
        # Generate a fixed synthetic class rating distribution around 4.0
        ratings = np.clip(np.round(rng.normal(4.0, 0.7, size=n) * 2) / 2, 1.0, 5.0).tolist()
        true_mean = float(np.mean(ratings))

        for eps in epsilons:
            sq_errors = []
            abs_errors = []
            for _ in range(trials):
                noisy = compute_dp_rating_mean(ratings, epsilon=eps)
                err = noisy - true_mean
                sq_errors.append(err ** 2)
                abs_errors.append(abs(err))

            rmse = float(np.sqrt(np.mean(sq_errors)))
            p90_err = float(np.percentile(abs_errors, 90))
            records.append(
                {
                    "N": n,
                    "epsilon": eps,
                    "RMSE": round(rmse, 4),
                    "P90_Abs_Error": round(p90_err, 4),
                }
            )

    df = pd.DataFrame(records)

    # Plot Q1: RMSE vs Sample Size across Epsilon values
    plt.figure(figsize=(8, 5))
    for eps in epsilons:
        sub = df[df["epsilon"] == eps]
        plt.plot(sub["N"], sub["RMSE"], marker="o", linewidth=2, label=f"ε = {eps}")

    plt.axhline(0.5, color="gray", linestyle="--", linewidth=1, label="±0.5 Star Utility Target")
    plt.title("PrivRate Utility vs. Privacy: Rating RMSE by Class Size (N)")
    plt.xlabel("Class Sample Size (N reviews)")
    plt.ylabel("Root Mean Squared Error (Stars)")
    plt.xscale("log")
    plt.xticks(sample_sizes, [str(s) for s in sample_sizes])
    plt.grid(True, which="both", linestyle=":", alpha=0.6)
    plt.legend()
    plt.tight_layout()
    out_path = os.path.join(PLOTS_DIR, "rmse_vs_sample_size.png")
    plt.savefig(out_path, dpi=300)
    plt.close()

    return df


def run_small_class_threshold(trials: int = 1000, seed: int = 456) -> dict:
    """Q2: Find minimum sample size N* where 90th-percentile error <= 0.5 stars."""
    rng = np.random.default_rng(seed)
    n_values = list(range(3, 55))
    eps_choices = [0.25, 0.5, 1.0]
    thresholds = {}

    plt.figure(figsize=(8, 5))
    for eps in eps_choices:
        p90_list = []
        found_n = None
        for n in n_values:
            ratings = np.clip(np.round(rng.normal(4.0, 0.7, size=n) * 2) / 2, 1.0, 5.0).tolist()
            true_mean = float(np.mean(ratings))
            abs_errs = [abs(compute_dp_rating_mean(ratings, epsilon=eps) - true_mean) for _ in range(trials)]
            p90 = float(np.percentile(abs_errs, 90))
            p90_list.append(p90)
            if found_n is None and p90 <= 0.5:
                found_n = n

        thresholds[eps] = found_n
        plt.plot(n_values, p90_list, linewidth=2, label=f"ε = {eps} (N* = {found_n})")

    plt.axhline(0.5, color="red", linestyle="--", linewidth=1.2, label="Max Tolerable Error (0.5 Stars)")
    plt.title("Small-Class Feasibility: 90th-Percentile Error vs. Enrollment (N)")
    plt.xlabel("Class Sample Size (N reviews)")
    plt.ylabel("90th-Percentile Absolute Error (Stars)")
    plt.grid(True, linestyle=":", alpha=0.6)
    plt.legend()
    plt.tight_layout()
    out_path = os.path.join(PLOTS_DIR, "small_class_feasibility.png")
    plt.savefig(out_path, dpi=300)
    plt.close()

    return thresholds


def run_latency_benchmark(iterations: int = 1000) -> dict:
    """Q3: Compare latency of raw baseline query vs. budget-tracked DP query."""
    db = SessionLocal()
    try:
        course_id = "CDS-505"  # N = 50
        course = db.query(CourseBudget).filter(CourseBudget.course_id == course_id).first()
        if not course:
            raise RuntimeError("Run scripts/seed_data.py before benchmarking.")

        # 1. Measure Raw Baseline Latency
        raw_times_ms = []
        for _ in range(iterations):
            t0 = time.perf_counter()
            query_course_raw(db, course_id)
            raw_times_ms.append((time.perf_counter() - t0) * 1000.0)

        # 2. Measure Fresh DP Query + SQLite Budget Ledger Write Latency
        dp_fresh_times_ms = []
        for _ in range(iterations):
            course.spent_epsilon = 0.0
            course.query_count = 0
            db.commit()

            t0 = time.perf_counter()
            query_course_dp(db, course_id, eps_rating=0.25, eps_tags=0.25)
            dp_fresh_times_ms.append((time.perf_counter() - t0) * 1000.0)

        # 3. Measure Exhausted-Budget Cached Fallback Latency
        course.spent_epsilon = course.total_epsilon
        db.commit()
        dp_cached_times_ms = []
        for _ in range(iterations):
            t0 = time.perf_counter()
            query_course_dp(db, course_id, eps_rating=0.25, eps_tags=0.25)
            dp_cached_times_ms.append((time.perf_counter() - t0) * 1000.0)

        # Reset course cleanly afterwards
        course.spent_epsilon = 0.0
        course.query_count = 0
        course.cached_noisy_avg = None
        course.cached_noisy_tags = None
        db.commit()

        stats = {
            "Raw Baseline": {
                "p50": np.percentile(raw_times_ms, 50),
                "p95": np.percentile(raw_times_ms, 95),
                "p99": np.percentile(raw_times_ms, 99),
            },
            "DP + Budget Write": {
                "p50": np.percentile(dp_fresh_times_ms, 50),
                "p95": np.percentile(dp_fresh_times_ms, 95),
                "p99": np.percentile(dp_fresh_times_ms, 99),
            },
            "DP Cached Fallback": {
                "p50": np.percentile(dp_cached_times_ms, 50),
                "p95": np.percentile(dp_cached_times_ms, 95),
                "p99": np.percentile(dp_cached_times_ms, 99),
            },
        }

        # Plot Q3: Latency bar chart
        labels = list(stats.keys())
        p50_vals = [stats[k]["p50"] for k in labels]
        p95_vals = [stats[k]["p95"] for k in labels]

        x = np.arange(len(labels))
        width = 0.35
        plt.figure(figsize=(7.5, 4.8))
        plt.bar(x - width / 2, p50_vals, width, label="p50 (Median)")
        plt.bar(x + width / 2, p95_vals, width, label="p95 Tail Latency")
        plt.ylabel("Latency (milliseconds)")
        plt.title("Query Execution Latency: Raw Baseline vs. PrivRate DP Engine")
        plt.xticks(x, labels)
        plt.grid(True, axis="y", linestyle=":", alpha=0.6)
        plt.legend()
        plt.tight_layout()
        out_path = os.path.join(PLOTS_DIR, "latency_comparison.png")
        plt.savefig(out_path, dpi=300)
        plt.close()

        return stats
    finally:
        db.close()


if __name__ == "__main__":
    print("Running Q1: Monte Carlo RMSE Benchmark...")
    df_rmse = run_rmse_benchmark(trials=1000)
    print(df_rmse.pivot(index="N", columns="epsilon", values="RMSE"))

    print("\nRunning Q2: Small-Class Feasibility Threshold (P90 Error <= 0.5 stars)...")
    thresholds = run_small_class_threshold(trials=1000)
    for eps, n_star in thresholds.items():
        print(f"  epsilon = {eps}: Minimum viable class size N* = {n_star}")

    print("\nRunning Q3: End-to-End Query Latency Benchmark (1,000 iterations)...")
    latency_stats = run_latency_benchmark(iterations=1000)
    for mode, vals in latency_stats.items():
        print(f"  {mode:20s} -> p50: {vals['p50']:.3f} ms | p95: {vals['p95']:.3f} ms | p99: {vals['p99']:.3f} ms")

    print(f"\nAll charts saved to: {PLOTS_DIR}")