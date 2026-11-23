import os
import sys
import numpy as np

# Allow running from project root via `python scripts/seed_data.py`
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database import SessionLocal, init_db
from app.models import ALLOWED_TAGS, CourseBudget, Review


SYNTHETIC_COURSES = [
    # (course_id, course_name, sample_size N, true_mean_target, true_std, total_epsilon)
    ("CDS-790", "Advanced Topics in Privacy Seminar", 5, 4.6, 0.4, 2.0),
    ("CDS-610", "Graduate Research Colloquium", 10, 3.2, 0.8, 2.0),
    ("CDS-593", "Privacy-Conscious Computer Systems", 15, 4.4, 0.5, 2.0),
    ("CDS-540", "Statistical Machine Learning", 25, 3.8, 0.7, 2.0),
    ("CDS-505", "Data Engineering at Scale", 50, 4.1, 0.6, 2.0),
    ("CDS-310", "Algorithms & Data Structures", 100, 3.5, 0.9, 2.0),
    ("CDS-110", "Introduction to Data Science", 200, 4.0, 0.8, 2.0),
]


def seed_database(seed: int = 42) -> None:
    rng = np.random.default_rng(seed)
    init_db()
    db = SessionLocal()

    try:
        # Clear existing records so re-running is idempotent
        db.query(Review).delete()
        db.query(CourseBudget).delete()
        db.commit()

        for course_id, name, n, mean_target, std, total_eps in SYNTHETIC_COURSES:
            budget = CourseBudget(
                course_id=course_id,
                course_name=name,
                total_epsilon=total_eps,
                spent_epsilon=0.0,
                query_count=0,
            )
            db.add(budget)

            # Sample ratings on a 1.0 - 5.0 Likert scale (0.5 step increments)
            raw_scores = rng.normal(loc=mean_target, scale=std, size=n)
            clamped_scores = np.clip(np.round(raw_scores * 2) / 2, 1.0, 5.0)

            # Assign non-uniform tag probabilities so rare tags exist in small classes
            tag_probs = [0.28, 0.22, 0.20, 0.14, 0.10, 0.06]
            sampled_tags = rng.choice(ALLOWED_TAGS, size=n, p=tag_probs)

            for score, tag in zip(clamped_scores, sampled_tags):
                db.add(
                    Review(
                        course_id=course_id,
                        rating=float(score),
                        tag=str(tag),
                    )
                )

        db.commit()
        print("Database seeded successfully!")
        for course_id, name, n, _, _, _ in SYNTHETIC_COURSES:
            rows = db.query(Review).filter(Review.course_id == course_id).all()
            true_avg = np.mean([r.rating for r in rows])
            print(f"  {course_id} (N={n:3d}): True Avg = {true_avg:.2f} | {name}")
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()