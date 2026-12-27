import json
import re
import networkx as nx
from pathlib import Path

DATA_PATH = Path(__file__).parent.parent / "data" / "courses.json"


def load_data():
    with open(DATA_PATH, encoding="utf-8") as f:
        return json.load(f)


def build_graph(courses: dict) -> nx.DiGraph:
    G = nx.DiGraph()
    for code, info in courses.items():
        G.add_node(code, **info)
        for prereq in info.get("prereqs", []):
            G.add_edge(prereq, code)
    return G


def planned_courses(profile: dict) -> list[str]:
    """Course codes already registered for a coming term.

    Reads `planned_next_semester` and any `<term>_registered` block, whose entries
    may carry extra text such as a section number.
    """
    entries = list(profile.get("planned_next_semester", []))
    for key, value in profile.items():
        if key.endswith("_registered") and isinstance(value, dict):
            entries += value.get("courses", [])

    done = set(profile.get("completed", [])) | set(profile.get("in_progress", []))
    planned = []
    for entry in entries:
        match = re.match(r"([A-Z]{2,4})\s*(\d{4})", str(entry))
        if match:
            code = f"{match[1]} {match[2]}"
            if code not in done and code not in planned:
                planned.append(code)
    return planned


def eligible_courses(completed: list[str], in_progress: list[str], planned: list[str], courses: dict) -> list[str]:
    """Return courses whose prereqs are satisfied (completed or currently in progress) and are not already scheduled."""
    already_scheduled = set(completed) | set(in_progress) | set(planned)
    prereqs_satisfied_by = set(completed) | set(in_progress)
    result = []
    for code, info in courses.items():
        if code in already_scheduled:
            continue
        prereqs = set(info.get("prereqs", []))
        if prereqs.issubset(prereqs_satisfied_by):
            result.append(code)
    return result


def remaining_requirements(completed: list[str], in_progress: list[str], planned: list[str], major: str, data: dict) -> dict:
    """Return what's still needed to graduate."""
    req = data["degree_requirements"].get(major, {})
    satisfied = set(completed) | set(in_progress) | set(planned)

    missing_cs_core = [c for c in req.get("required_cs_core", []) if c not in satisfied]
    missing_math = [c for c in req.get("required_math", []) if c not in satisfied]
    missing_gen_ed = [c for c in req.get("required_core_gen_ed", []) if c not in satisfied]
    missing_natural_science = [c for c in req.get("required_natural_science", []) if c not in satisfied]

    project_options = req.get("required_cs_project_choose_one", [])
    project_done = any(c in satisfied for c in project_options)

    # Same rule as the lists above: anything finished, under way or registered counts
    scheduled_electives = [c for c in req.get("cs_elective_pool", []) if c in satisfied]
    elective_credits_done = sum(
        data["courses"].get(c, {}).get("credits", 3) for c in scheduled_electives
    )
    elective_credits_needed = max(0, req.get("cs_advanced_electives_credits_needed", 12) - elective_credits_done)

    return {
        "missing_cs_core": missing_cs_core,
        "missing_math": missing_math,
        "missing_gen_ed": missing_gen_ed,
        "missing_natural_science": missing_natural_science,
        "project_done": project_done,
        "project_options": project_options,
        "elective_credits_still_needed": elective_credits_needed,
        "elective_options": [c for c in req.get("cs_elective_pool", []) if c not in satisfied],
        "notes": req.get("notes", []),
    }


def eligible_now(completed: list[str], in_progress: list[str], planned: list[str], courses: dict) -> list[str]:
    """Return courses whose prereqs are fully completed (not just in progress) and are not already scheduled."""
    already_scheduled = set(completed) | set(in_progress) | set(planned)
    result = []
    for code, info in courses.items():
        if code in already_scheduled:
            continue
        prereqs = set(info.get("prereqs", []))
        if prereqs.issubset(set(completed)):
            result.append(code)
    return result


def build_context_for_llm(profile: dict, data: dict) -> str:
    """Build the text block Claude will reason over."""
    completed = profile.get("completed", [])
    in_progress = profile.get("in_progress", [])
    major = profile.get("major", "CS")
    courses = data["courses"]

    planned = planned_courses(profile)

    eligible = eligible_now(completed, in_progress, planned, courses)
    eligible_pending = [
        c for c in eligible_courses(completed, in_progress, planned, courses)
        if c not in eligible
    ]
    remaining = remaining_requirements(completed, in_progress, planned, major, data)

    def course_line(code):
        c = courses.get(code, {})
        return f"  {code} - {c.get('name', '?')} ({c.get('credits', '?')} cr) | prereqs: {c.get('prereqs', [])}"

    notes = profile.get("notes", [])
    transfer = profile.get("transfer_open_electives", [])
    pre_major = profile.get("pre_major", False)
    visa = profile.get("international_student_status", {}).get("status", "")
    f1_status = profile.get("f1_status", "F-1" in str(visa))

    transfer_summary = "; ".join(
        f"{t['txst_equiv']} ({t['original']}, {t['credits']}cr, {t['grade']})" for t in transfer
    ) if transfer else "none"

    eligible_lines = [course_line(c) for c in eligible] if eligible else ["  none"]
    eligible_pending_lines = [course_line(c) for c in eligible_pending] if eligible_pending else ["  none"]

    lines = [
        "STUDENT PROFILE",
        f"Name: {profile.get('name', '?')} | Major: {major} | Minor: {profile.get('minor', 'none')}",
        f"Classification: {profile.get('classification', '?')} | Catalog: {profile.get('catalog_year', '?')}",
        f"Pre-major status: {'YES — not yet formally admitted to CS major' if pre_major else 'No — admitted'}",
        f"F-1 international student: {'YES — apply the F-1 rules below for concurrent enrollment, online-course limits, and full-time enrollment' if f1_status else 'No'}",
        f"GPA (TXST): {profile.get('gpa_txst', '?')} | GPA (overall): {profile.get('gpa_overall', '?')} | Credits: {profile.get('credits_applied', '?')}/{profile.get('credits_required', 120)}",
        f"Completed: {', '.join(completed) if completed else 'none'}",
        f"In Progress (current term): {', '.join(in_progress) if in_progress else 'none'}",
        f"Registered for a coming term: {', '.join(planned) if planned else 'none'}",
        f"Transfer open electives (count toward 120cr, not toward CS major reqs): {transfer_summary}",
        "",
        "COURSES ELIGIBLE TO TAKE NOW (all prereqs completed, not yet started):",
        *eligible_lines,
        "",
        "COURSES ELIGIBLE NEXT TERM (prereqs currently in progress — pending passing grade):",
        *eligible_pending_lines,
        "",
        "STILL NEEDED TO GRADUATE (beyond courses finished, in progress or registered):",
        f"  Missing CS core: {', '.join(remaining['missing_cs_core']) if remaining['missing_cs_core'] else 'none'}",
        f"  Missing math: {', '.join(remaining['missing_math']) if remaining['missing_math'] else 'none'}",
        f"  Missing gen ed: {', '.join(remaining['missing_gen_ed']) if remaining['missing_gen_ed'] else 'none'}",
        f"  Missing natural science: {', '.join(remaining['missing_natural_science']) if remaining['missing_natural_science'] else 'none'}",
        f"  CS project: {'DONE' if remaining['project_done'] else 'NOT done — options: ' + ', '.join(remaining['project_options'])}",
        f"  CS elective credits still needed: {remaining['elective_credits_still_needed']} hrs | options: {', '.join(remaining['elective_options'])}",
        "",
        "IMPORTANT NOTES:",
        *[f"  - {n}" for n in remaining['notes']],
        *[f"  - {n}" for n in notes],
    ]
    return "\n".join(lines)
