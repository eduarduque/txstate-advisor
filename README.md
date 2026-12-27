# TXState Advisor

A CLI chatbot that acts as an academic advisor for the Texas State University Computer Science (BS) degree plan, catalog year 2025-2026. It tracks completed/in-progress courses, maps prerequisite chains, computes what's still needed to graduate, and feeds that context to the Claude API so it can answer advising questions conversationally.

> **This is a guide, not the final word.** The course data and prereq chains are entered by hand and have not been independently verified against every edge case of the current TXST catalog. Treat its answers as a starting point for your own research, not a substitute for talking to an actual academic advisor. Before registering for anything, confirm prereqs, requirements, and deadlines directly with Texas State's advising office or the official degree audit. This tool needs more real-world use (and correction) before its answers should be trusted at face value.

## What it does

- Tracks completed and in-progress courses
- Maps prerequisite chains for the CS degree plan
- Computes what's eligible to take now and what's still missing to graduate
- Answers advising questions conversationally via the Claude API, grounded in your actual course data

## Setup

```bash
pip install -r requirements.txt
```

Create a `.env` file in the project root:

```
ANTHROPIC_API_KEY=your-key-here
```

On first run, if `data/student_profile.json` doesn't exist yet, it's created automatically from a blank default profile — fill in your own completed courses, major, etc. as you go (or edit the JSON directly).

## Run

```bash
python advisor.py
```

## CLI commands while chatting

- `add CS 1428` — mark a course as completed, updates your profile on disk
- `taking CS 2308` — mark a course as in progress
- `quit` — exit

## Tests

```bash
pip install pytest
python -m pytest
```

They check the prereq and graduation logic with made-up students, and that every course in the catalog data points to courses that exist. They don't call Claude.

## Key files

- `data/courses.json` — TX State CS degree plan (courses, prereqs, requirements). Update this if the catalog changes.
- `data/student_profile.json` — your academic record (completed courses, GPA, credits, notes). Not tracked in git — this is personal data.
- `engine/graph.py` — prereq graph logic: computes eligible courses and graduation gaps.
- `engine/profile.py` — load/save/update the student profile.
- `advisor.py` — main CLI loop + Claude API integration.

## Stack

Python, the `anthropic` SDK, NetworkX for the prereq graph, `python-dotenv` for config.
