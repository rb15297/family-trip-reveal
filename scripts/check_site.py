#!/usr/bin/env python3
"""Confirm question page count, trip order, question text, and answer grading."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS_DIR = ROOT / "questions"
INDEX_PATH = ROOT / "index.html"
APP_JS_PATH = ROOT / "assets" / "app.js"
RESULT_PATH = ROOT / "result.html"
REVEAL_PATH = ROOT / "reveal.html"
REVEAL_PHOTOS = [
    "01-la-jolla-beach.jpg",
    "02-downtown-san-diego-skyline.jpg",
    "03-coronado-beach.jpg",
    "04-la-jolla-shores.jpg",
    "05-hotel-del-coronado.jpg",
]

NORMALIZATION_CASES = [
    (1, "Postcard Inn", True),
    (1, "Postcard inn", True),
    (1, "  POSTCARD   INN!  ", True),
    (1, "Hilton", False),
    (2, "Chimney Tops Trail", True),
    (2, "Chimney tops trail", True),
    (2, "chimney-tops trail", True),
    (3, "Cocoa Beach", True),
    (3, "cocoa beach.", True),
    (4, "Hoover Dam", True),
    (5, "Fire alarm in the middle of the night", True),
    (5, "Fire alarm in hte middle of the night", True),
    (6, "Sylvan", True),
    (6, "Sylvan Lake", True),
    (6, "lake sylvan", True),
    (7, "Whale", True),
    (7, "whales", False),
    (8, "Alligator", True),
    (8, "Aligator", True),
    (9, "Bioluminescent bays", True),
    (9, "bioluminacent bays", True),
    (9, "bioluminescent bay", True),
    (10, "It was stuck", True),
    (10, "stuck", True),
    (11, "Dolphins", True),
    (11, "dolphin", True),
    (12, "Puerto Rico", True),
    (12, "Purto rico", True),
    (12, "Porto Rico", True),
    (13, "Wildfires", True),
    (13, "wildfire", True),
    (13, "wildfires", True),
    (13, "", False),
]

QUESTIONS = [
    {
        "file": "01.html",
        "name": "St. Pete",
        "slug": "st-pete-2020",
        "text": "What hotel did we stay at?",
    },
    {
        "file": "02.html",
        "name": "Smoky Mountains",
        "slug": "smoky-mountains",
        "text": "What is the name of everyone's favorite hiking trail?",
    },
    {
        "file": "03.html",
        "name": "florida-2021",
        "slug": "florida-2021",
        "text": "Where did we stay on the coldest winter trip?",
    },
    {
        "file": "04.html",
        "name": "Grand Canyon",
        "slug": "grand-canyon",
        "text": "What was the name of the dam we stopped at?",
    },
    {
        "file": "05.html",
        "name": "florida-2022",
        "slug": "florida-2022",
        "text": "What was a crazy thing that happened in Hollywood, Florida?",
    },
    {
        "file": "06.html",
        "name": "Black Hills",
        "slug": "black-hills-2022",
        "text": "What was the name of the lake that we went rock jumping into?",
    },
    {
        "file": "07.html",
        "name": "San Diego",
        "slug": "san-diego-2023",
        "text": "What did we see in the ocean?",
    },
    {
        "file": "08.html",
        "name": "Hilton Head",
        "slug": "hilton-head",
        "text": "What did we see when we walked to the beach?",
    },
    {
        "file": "09.html",
        "name": "Puerto Rico 2024",
        "slug": "puerto-rico-2024",
        "text": "What are the bays called with the glowing algae?",
    },
    {
        "file": "10.html",
        "name": "Galveston",
        "slug": "galveston-2025",
        "text": "Why didn't we ride the roller coaster?",
    },
    {
        "file": "11.html",
        "name": "St. Pete 2025",
        "slug": "st-pete-2025",
        "text": "What chased the boat?",
    },
    {
        "file": "12.html",
        "name": "Puerto Rico 2026",
        "slug": "puerto-rico-2026",
        "text": "Where is everyone's favorite place to vacation?",
    },
    {
        "file": "13.html",
        "name": "Glacier",
        "slug": "glacier",
        "text": "Why was it sooo smoky?",
    },
]


def fail(message: str) -> None:
    print(f"FAIL: {message}", file=sys.stderr)


def run_normalization_tests() -> list[str]:
    payload = json.dumps(NORMALIZATION_CASES)
    script = f"""
const api = require({json.dumps(str(APP_JS_PATH))});
const cases = {payload};
const failures = [];
for (const [question, answer, expected] of cases) {{
  const actual = api.isAccepted(question, answer);
  if (actual !== expected) {{
    failures.push(
      `Q${{question}} ${{JSON.stringify(answer)}}: expected ${{expected}}, got ${{actual}} (normalized=${{JSON.stringify(api.normalize(answer))}})`
    );
  }}
}}
const samples = [
  ["  Postcard   Inn! ", "postcard inn"],
  ["Fire alarm in hte middle of the night", "fire alarm in the middle of the night"],
  ["Aligator", "alligator"],
  ["bioluminacent bays", "bioluminescent bays"],
  ["Purto rico", "puerto rico"],
  ["Porto Rico", "puerto rico"],
  ["stuck", "it was stuck"],
  ["dolphin", "dolphins"],
  ["wildfire", "wildfires"],
];
for (const [raw, expected] of samples) {{
  const actual = api.normalize(raw);
  if (actual !== expected) {{
    failures.push(
      `normalize(${{JSON.stringify(raw)}}): expected ${{JSON.stringify(expected)}}, got ${{JSON.stringify(actual)}}`
    );
  }}
}}
if (failures.length) {{
  console.error(failures.join("\\n"));
  process.exit(1);
}}
console.log(`OK: ${{cases.length}} answer checks and ${{samples.length}} normalize checks`);
"""
    try:
        completed = subprocess.run(
            ["node", "-e", script],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        return ["node is required to run answer-normalization tests"]

    if completed.returncode != 0:
        details = (completed.stderr or completed.stdout or "normalization tests failed").strip()
        return [f"answer-normalization tests failed: {details}"]
    return []


def question_pages() -> list[Path]:
    return sorted(
        path
        for path in QUESTIONS_DIR.glob("*.html")
        if re.fullmatch(r"\d{2}\.html", path.name)
    )


def main() -> int:
    errors: list[str] = []

    if not INDEX_PATH.is_file():
        errors.append("missing index.html")
    else:
        index_html = INDEX_PATH.read_text(encoding="utf-8")
        if "questions/01.html" not in index_html:
            errors.append("index.html Start CTA does not point to questions/01.html")
        if "solve all of the questions" not in index_html.lower():
            errors.append(
                "index.html does not say the visitor must solve all of the questions"
            )

    pages = question_pages()
    expected_names = [item["file"] for item in QUESTIONS]
    actual_names = [path.name for path in pages]

    if len(pages) != 13:
        errors.append(f"expected 13 question pages, found {len(pages)}: {actual_names}")
    if actual_names != expected_names:
        errors.append(
            "question page order mismatch: "
            f"expected {expected_names}, found {actual_names}"
        )

    for item in QUESTIONS:
        path = QUESTIONS_DIR / item["file"]
        if not path.is_file():
            errors.append(f"missing {path.relative_to(ROOT)}")
            continue
        html = path.read_text(encoding="utf-8")
        if item["text"] not in html:
            errors.append(f"{item['file']} is missing question text: {item['text']}")
        if item["name"] not in html:
            errors.append(f"{item['file']} is missing trip name: {item['name']}")
        if f"../assets/trips/{item['slug']}/" not in html:
            errors.append(f"{item['file']} is missing photos for {item['slug']}")
        if "data-slideshow" not in html:
            errors.append(f"{item['file']} is missing the slideshow mount")
        if 'src="../assets/slideshow.js"' not in html:
            errors.append(f"{item['file']} is missing slideshow.js")
        if 'name="answer"' not in html and 'id="answer"' not in html:
            errors.append(f"{item['file']} is missing an answer field")
        if "Continue" not in html:
            errors.append(f"{item['file']} is missing Continue")
        if 'src="../assets/app.js"' not in html:
            errors.append(f"{item['file']} is missing app.js")
        question_number = int(item["file"][:2])
        if f'data-question="{question_number}"' not in html:
            errors.append(f"{item['file']} is missing data-question={question_number}")
        expected_next = (
            "../result.html" if question_number == 13 else f"{question_number + 1:02d}.html"
        )
        if f'data-next="{expected_next}"' not in html:
            errors.append(f"{item['file']} is missing data-next={expected_next}")
        lowered = html.lower()
        if "correct" in lowered or "incorrect" in lowered:
            errors.append(f"{item['file']} shows a correctness message")

    # Confirm each page's question text appears in trip order, not swapped.
    for index, item in enumerate(QUESTIONS):
        path = QUESTIONS_DIR / item["file"]
        if not path.is_file():
            continue
        html = path.read_text(encoding="utf-8")
        for other in QUESTIONS:
            if other["text"] == item["text"]:
                continue
            if other["text"] in html:
                errors.append(
                    f"{item['file']} contains another trip's question: {other['text']}"
                )
        if index > 0:
            previous = QUESTIONS[index - 1]
            previous_path = QUESTIONS_DIR / previous["file"]
            if previous_path.is_file() and previous["text"] not in previous_path.read_text(
                encoding="utf-8"
            ):
                errors.append(f"{previous['file']} lost its question text")

    if not APP_JS_PATH.is_file():
        errors.append("missing assets/app.js")
    else:
        app_js = APP_JS_PATH.read_text(encoding="utf-8")
        if "sessionStorage" not in app_js:
            errors.append("assets/app.js does not store answers in sessionStorage")
        if "tripReveal.passed" not in app_js and 'storageSet("passed"' not in app_js:
            errors.append("assets/app.js does not store tripReveal.passed")
        errors.extend(run_normalization_tests())

    if not RESULT_PATH.is_file():
        errors.append("missing result.html")
    else:
        result_html = RESULT_PATH.read_text(encoding="utf-8")
        if "tripReveal.passed" not in result_html and 'src="./assets/app.js"' not in result_html:
            errors.append("result.html does not read the stored grade")
        if "reveal/" in result_html or "la-jolla" in result_html.lower():
            errors.append("result.html reveals destination photos too early")
        for photo in REVEAL_PHOTOS:
            if photo in result_html:
                errors.append(f"result.html includes reveal photo {photo}")
        lowered_result = result_html.lower()
        if "san diego" in lowered_result:
            errors.append("result.html reveals the destination too early")

    if not REVEAL_PATH.is_file():
        errors.append("missing reveal.html")
    else:
        reveal_html = REVEAL_PATH.read_text(encoding="utf-8")
        if "This year's trip is San Diego" not in reveal_html:
            errors.append("reveal.html is missing the San Diego reveal heading")
        if "data-slideshow" not in reveal_html:
            errors.append("reveal.html is missing the slideshow mount")
        if "data-photos" not in reveal_html:
            errors.append("reveal.html is missing slideshow data-photos")
        if 'src="./assets/slideshow.js"' not in reveal_html and 'src="assets/slideshow.js"' not in reveal_html:
            errors.append("reveal.html is missing slideshow.js")
        if 'src="./assets/app.js"' not in reveal_html and 'src="assets/app.js"' not in reveal_html:
            errors.append("reveal.html is missing app.js")
        for photo in REVEAL_PHOTOS:
            if f"assets/reveal/{photo}" not in reveal_html:
                errors.append(f"reveal.html is missing reveal photo {photo}")
            photo_path = ROOT / "assets" / "reveal" / photo
            if not photo_path.is_file():
                errors.append(f"missing assets/reveal/{photo}")
        if "CREDITS.md" not in reveal_html:
            errors.append("reveal.html does not link to CREDITS.md")
        if "sessionStorage" not in reveal_html and "tripReveal.passed" not in reveal_html:
            if 'src="./assets/app.js"' not in reveal_html and 'src="assets/app.js"' not in reveal_html:
                errors.append("reveal.html does not gate on the stored grade")

    if errors:
        for message in errors:
            fail(message)
        print(f"{len(errors)} check(s) failed")
        return 1

    print("OK: 13 question pages in trip order with matching question text")
    for item in QUESTIONS:
        print(f"  {item['file']}: {item['name']} — {item['text']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
