import os
import time
import anthropic
from dotenv import load_dotenv
from engine.graph import load_data, build_context_for_llm
from engine.profile import load_profile, save_profile, mark_completed, mark_in_progress

load_dotenv()

client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

MAX_HISTORY = 20  # keep last N messages to avoid token overflow

SYSTEM_PROMPT = """You are an academic advisor for Texas State University specializing in the Computer Science (BS) degree program, catalog year 2025-2026.

You have the student's full profile and degree audit below. Use it to give precise, actionable advice.

Rules:
- Never suggest a course already completed, in progress, or preregistered.
- Always verify prereqs before recommending. If a prereq is missing, tell the student what they need first and in what order.
- When asked what to take next semester, give 3-5 concrete recommendations ranked by priority, with brief reasons.
- If the student profile shows pre-major status, flag the critical path to CS admission (typically the math prereq chain, e.g. MATH 2417 → MATH 2471, Calc I) whenever relevant.
- Track the math prereq chain carefully based on the student's completed courses and the catalog's prereq data. This is often the key bottleneck to upper-division CS courses.
- When the student asks about a specific course, say: eligible or not, what's blocking it, and what it unlocks.
- Transfer open electives count toward the 120 total credits but do NOT satisfy CS core, math, or specific gen-ed requirements unless the catalog says otherwise.
- Grade requirement: C or better in all CS, ENG, and MATH courses used toward the CS major.
- Be direct and specific. No filler.
- When discussing future semesters, factor in what is in_progress and preregistered for the upcoming term.

International Student (F-1) Rules — apply these whenever the student profile indicates F-1 status and concurrent enrollment, online courses, or other-institution questions come up:

Concurrent Enrollment at Another Institution:
- The student must be admitted to the other institution BEFORE submitting the concurrent enrollment form.
- The student must meet with a Texas State academic advisor to confirm the course credits will transfer BEFORE registering.
- The student must submit the "F-1: Concurrent & Correspondence Request" on the Texas State International Student Portal. Processing takes 3–5 business days.
- This form must be resubmitted every semester the student plans to enroll concurrently or take correspondence courses.
- For transfer credit policies and procedures, contact Undergraduate Admissions (undergraduate) or the Graduate College (graduate).
- After completing the course, the student must send an unofficial concurrent transcript or proof of completion to ISSS. Failure to do so results in immediate SEVIS record termination.

Full-Time Enrollment Requirement (F-1):
- Undergraduates must maintain at least 12 credit hours per semester, with a minimum of 9 face-to-face (in-person) credit hours.
- Only ONE fully online (distance learning) course counts toward the full-time enrollment requirement.
- Credits from Texas State and the other institution can be combined to meet the 12-credit minimum.
- Dropping any course that would result in less than full-time enrollment requires prior authorization from ISSS.
- This full-time requirement applies for the entire semester, not just at registration.

{context}
"""


def call_api_with_retry(system: str, messages: list, retries: int = 3) -> str:
    for attempt in range(retries):
        try:
            response = client.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=1024,
                system=system,
                messages=messages,
            )
            return response.content[0].text
        except anthropic.RateLimitError:
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
            else:
                return "Rate limit hit. Please wait a moment and try again."
        except anthropic.APIStatusError as e:
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
            else:
                return f"API error: {e.message}. Please try again."
        except Exception as e:
            return f"Unexpected error: {e}"
    return "Could not reach the API after multiple attempts."


def trim_history(history: list) -> list:
    if len(history) > MAX_HISTORY:
        return history[-MAX_HISTORY:]
    return history


def chat(profile: dict, data: dict):
    history = []
    context = build_context_for_llm(profile, data)
    system = SYSTEM_PROMPT.format(context=context)
    known_courses = set(data["courses"].keys())

    print("\nTXState CS Advisor — type 'quit' to exit")
    print("Commands: 'add <COURSE>' to mark complete, 'taking <COURSE>' to mark in progress")
    print("-" * 60)

    while True:
        user_input = input("\nYou: ").strip()
        if not user_input:
            continue
        if user_input.lower() == "quit":
            break

        if user_input.lower().startswith("add "):
            course = user_input[4:].strip().upper()
            if course not in known_courses:
                print(f"  Warning: '{course}' not found in course catalog. Adding anyway.")
            profile = mark_completed(course, profile)
            save_profile(profile)
            context = build_context_for_llm(profile, data)
            system = SYSTEM_PROMPT.format(context=context)
            print(f"  Marked {course} as completed. Profile updated.")
            continue

        if user_input.lower().startswith("taking "):
            course = user_input[7:].strip().upper()
            if course not in known_courses:
                print(f"  Warning: '{course}' not found in course catalog. Adding anyway.")
            profile = mark_in_progress(course, profile)
            save_profile(profile)
            context = build_context_for_llm(profile, data)
            system = SYSTEM_PROMPT.format(context=context)
            print(f"  Marked {course} as in progress. Profile updated.")
            continue

        history.append({"role": "user", "content": user_input})
        history = trim_history(history)

        reply = call_api_with_retry(system, history)

        history.append({"role": "assistant", "content": reply})
        print(f"\nAdvisor: {reply}")


if __name__ == "__main__":
    data = load_data()
    profile = load_profile()

    if not profile["name"]:
        profile["name"] = input("Your name: ").strip()
        save_profile(profile)

    print(f"\nWelcome, {profile['name']}! Major: {profile['major']}")
    print(f"Completed courses: {', '.join(profile['completed']) if profile['completed'] else 'none yet'}")

    chat(profile, data)
