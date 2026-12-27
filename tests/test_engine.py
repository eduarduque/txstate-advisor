import networkx as nx
import pytest

from engine import profile as profiles
from engine.graph import (
    build_context_for_llm, build_graph, eligible_courses, eligible_now, load_data, planned_courses,
    remaining_requirements,
)


@pytest.fixture(scope="module")
def data():
    return load_data()


def test_catalog_has_no_unknown_courses_or_prereq_loops(data):
    courses = data["courses"]
    assert set(build_graph(courses).nodes) == set(courses)
    assert nx.is_directed_acyclic_graph(build_graph(courses))

    req = data["degree_requirements"]["CS"]
    for key in ("required_cs_core", "required_cs_project_choose_one", "cs_elective_pool",
                "required_math", "required_core_gen_ed", "required_natural_science"):
        assert set(req[key]) <= set(courses), key


def test_course_opens_only_when_its_prereqs_are_completed(data):
    courses = data["courses"]
    assert "CS 2308" not in eligible_now([], [], [], courses)
    assert "CS 2308" in eligible_now(["CS 1428"], [], [], courses)
    assert "CS 2308" not in eligible_now(["CS 1428"], [], ["CS 2308"], courses)

    # A prereq in progress opens the course for next term only
    assert "CS 2308" not in eligible_now([], ["CS 1428"], [], courses)
    assert "CS 2308" in eligible_courses([], ["CS 1428"], [], courses)


def test_registered_courses_are_found():
    student = {
        "completed": ["CS 1428"],
        "in_progress": [],
        "planned_next_semester": ["CS 2308"],
        "spring_registered": {"courses": ["MATH 2471.005 Calculus I", "CS 1428", "CS 2308"], "note": "x"},
    }
    assert planned_courses(student) == ["CS 2308", "MATH 2471"]
    assert planned_courses({}) == []


@pytest.mark.parametrize("where", range(3))
def test_electives_count_like_every_other_requirement(data, where):
    schedule = [[], [], []]
    before = remaining_requirements(*schedule, "CS", data)["elective_credits_still_needed"]
    schedule[where] = ["CS 4347"]
    after = remaining_requirements(*schedule, "CS", data)
    assert before - after["elective_credits_still_needed"] == data["courses"]["CS 4347"]["credits"]
    assert "CS 4347" not in after["elective_options"]


def test_context_works_for_a_blank_profile(data):
    text = build_context_for_llm(profiles.DEFAULT_PROFILE, data)
    assert "Completed: none" in text
    assert "Missing CS core: CS 1428" in text


@pytest.mark.parametrize("student, answer", [
    ({}, "No"),
    ({"f1_status": True}, "YES"),
    ({"international_student_status": {"status": "F-1"}}, "YES"),
])
def test_context_flags_f1_students(data, student, answer):
    assert f"F-1 international student: {answer}" in build_context_for_llm(student, data)


def test_new_profiles_do_not_share_data(tmp_path, monkeypatch):
    monkeypatch.setattr(profiles, "PROFILE_PATH", tmp_path / "profile.json")
    student = profiles.load_profile()
    profiles.mark_in_progress("cs 1428", student)
    profiles.mark_completed("cs 1428", student)
    profiles.save_profile(student)

    assert profiles.load_profile()["completed"] == ["CS 1428"]
    assert student["in_progress"] == []
    assert profiles.DEFAULT_PROFILE["completed"] == []
