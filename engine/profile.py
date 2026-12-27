import copy
import json
from pathlib import Path

PROFILE_PATH = Path(__file__).parent.parent / "data" / "student_profile.json"

DEFAULT_PROFILE = {
    "name": "",
    "major": "CS",
    "completed": [],
    "in_progress": []
}


def load_profile() -> dict:
    if not PROFILE_PATH.exists():
        profile = copy.deepcopy(DEFAULT_PROFILE)
        save_profile(profile)
        return profile
    with open(PROFILE_PATH, encoding="utf-8") as f:
        return json.load(f)


def save_profile(profile: dict):
    with open(PROFILE_PATH, "w", encoding="utf-8") as f:
        json.dump(profile, f, indent=2)


def mark_completed(course: str, profile: dict) -> dict:
    course = course.upper()
    if course not in profile["completed"]:
        profile["completed"].append(course)
    if course in profile["in_progress"]:
        profile["in_progress"].remove(course)
    return profile


def mark_in_progress(course: str, profile: dict) -> dict:
    course = course.upper()
    if course not in profile["in_progress"] and course not in profile["completed"]:
        profile["in_progress"].append(course)
    return profile
