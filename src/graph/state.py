from typing import TypedDict


class CareerState(TypedDict, total=False):
    cv_text: str
    parsed_cv: dict
    target_position: str
    evaluation: dict
    jobs: list
    matched_jobs: list
    messages: list
