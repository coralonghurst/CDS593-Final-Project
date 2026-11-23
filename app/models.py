from sqlalchemy import Column, Float, Integer, String, Text
from app.database import Base

ALLOWED_TAGS = [
    "clear_lectures",
    "tough_grader",
    "heavy_homework",
    "accessible_outside_class",
    "fair_exams",
    "engaging_discussions",
]


class Review(Base):
    __tablename__ = "reviews"

    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(String(32), index=True, nullable=False)
    rating = Column(Float, nullable=False)  # Clamped to [1.0, 5.0]
    tag = Column(String(64), nullable=False)


class CourseBudget(Base):
    __tablename__ = "course_budgets"

    course_id = Column(String(32), primary_key=True, index=True)
    course_name = Column(String(128), nullable=False)
    total_epsilon = Column(Float, default=2.0, nullable=False)
    spent_epsilon = Column(Float, default=0.0, nullable=False)
    query_count = Column(Integer, default=0, nullable=False)

    # Cached DP outputs served once spent_epsilon reaches total_epsilon
    cached_noisy_avg = Column(Float, nullable=True)
    cached_noisy_tags = Column(Text, nullable=True)  # JSON-encoded dict