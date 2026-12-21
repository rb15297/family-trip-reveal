#!/usr/bin/env python3
"""Confirm question page count, trip order, multiple-choice answers, and grading."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS_DIR = ROOT / "questions"
INDEX_PATH = ROOT / "index.html"
APP_JS_PATH = ROOT / "assets" / "app.js"
RESULT_PATH = ROOT / "result.html"
REVEAL_PATH = ROOT / "reveal.html"
REVEAL_PHOTOS = [
    "01-miami-beach-sunrise.jpg",
    "02-miami-beach-lifeguard-hut.jpg",
    "03-clearwater-beach-pier.jpg",
    "04-seven-mile-bridge.jpg",
    "05-key-west-fort-zachary-taylor-beach.jpg",
]

QUESTIONS = [
    {
        "file": "01.html",
        "name": "St. Pete",
        "slug": "st-pete-2020",
        "text": "What hotel did we stay at?",
        "answer": "Postcard Inn",
    },
    {
        "file": "02.html",
        "name": "Smoky Mountains",
        "slug": "smoky-mountains",
        "text": "What is the name of everyone's favorite hiking trail?",
        "answer": "Chimney Tops Trail",
    },
    {
        "file": "03.html",
        "name": "florida-2021",
        "slug": "florida-2021",
        "text": "Where did we stay on the coldest winter trip?",
        "answer": "Cocoa Beach",
    },
    {
        "file": "04.html",
        "name": "Grand Canyon",
        "slug": "grand-canyon",
        "text": "What was the name of the dam we stopped at?",
        "answer": "Hoover Dam",
    },
    {
        "file": "05.html",
        "name": "florida-2022",
        "slug": "florida-2022",
        "text": "What was a crazy thing that happened in Hollywood, Florida?",
        "answer": "Fire alarm in the middle of the night",
    },
    {
        "file": "06.html",
        "name": "Black Hills",
        "slug": "black-hills-2022",
        "text": "What was the name of the lake that we went rock jumping into?",
        "answer": "Sylvan",
    },
    {
        "file": "07.html",
        "name": "San Diego",
        "slug": "san-diego-2023",
        "text": "What did we see in the ocean?",
        "answer": "Whale",
    },
    {
        "file": "08.html",
        "name": "Hilton Head",
        "slug": "hilton-head",
        "text": "What did we see when we walked to the beach?",
        "answer": "Alligator",
    },
    {
        "file": "09.html",
        "name": "Puerto Rico 2024",
        "slug": "puerto-rico-2024",
        "text": "What are the bays called with the glowing algae?",
        "answer": "Bioluminescent bays",
    },
    {
        "file": "10.html",
        "name": "Galveston",
        "slug": "galveston-2025",
        "text": "Why didn't we ride the roller coaster?",
        "answer": "It was stuck",
    },
    {
        "file": "11.html",
        "name": "St. Pete 2025",
        "slug": "st-pete-2025",
        "text": "What chased the boat?",
        "answer": "Dolphins",
    },
    {
        "file": "12.html",
        "name": "Puerto Rico 2026",
        "slug": "puerto-rico-2026",
        "text": "Where is everyone's favorite place to vacation?",
        "answer": "Puerto Rico",
    },
    {
        "file": "13.html",
        "name": "Glacier",
        "slug": "glacier",
        "text": "Why was it sooo smoky?",
        "answer": "Wildfires",
    },
]


class ChoiceParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.choices: list[str] = []
        self._in_choice = False
        self._current: list[str] = []
        self.has_scene_overlay = False
        self.has_scene_bg = False
        self.has_scene_pane = False
        self.has_text_input = False
        self.has_continue = False
        self.continue_disabled = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {key: value or "" for key, value in attrs}
        classes = attr.get("class", "").split()
        if tag == "body" and "scene-overlay" in classes:
            self.has_scene_overlay = True
        if "scene-bg" in classes:
            self.has_scene_bg = True
        if "scene-pane" in classes:
            self.has_scene_pane = True
        if tag == "input" and attr.get("type", "text") in {"text", "search"}:
            self.has_text_input = True
        if tag == "button" and "choice" in classes:
            self._in_choice = True
            self._current = []
            choice = attr.get("data-choice", "").strip()
            if choice:
                self.choices.append(choice)
                self._in_choice = False
        if tag == "button" and "Continue" not in "".join(self._current):
            if "accent" in classes:
                self.has_continue = True
                self.continue_disabled = "disabled" in attr

    def handle_data(self, data: str) -> None:
        if self._in_choice:
            self._current.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "button" and self._in_choice:
            text = "".join(self._current).strip()
            if text:
                self.choices.append(text)
            self._in_choice = False
            self._current = []


def fail(message: str) -> None:
    print(f"FAIL: {message}", file=sys.stderr)


def parse_choices(html: str) -> ChoiceParser:
    parser = ChoiceParser()
    parser.feed(html)
    return parser


def run_choice_grading_tests(page_choices: dict[int, list[str]]) -> list[str]:
    payload = {
        "accepted": {str(index + 1): item["answer"] for index, item in enumerate(QUESTIONS)},
        "pages": {str(number): choices for number, choices in page_choices.items()},
    }
    script = f"""
const api = require({json.dumps(str(APP_JS_PATH))});
const payload = {json.dumps(payload)};
const failures = [];
for (const [question, answer] of Object.entries(payload.accepted)) {{
  if (!api.isAccepted(Number(question), answer)) {{
    failures.push(`Q${{question}} should accept ${{JSON.stringify(answer)}}`);
  }}
  const choices = payload.pages[question] || [];
  if (choices.length !== 4) {{
    failures.push(`Q${{question}} expected 4 choices, found ${{choices.length}}`);
  }}
  const matches = choices.filter((choice) => api.isAccepted(Number(question), choice));
  if (matches.length !== 1) {{
    failures.push(`Q${{question}} expected exactly one accepted choice, found ${{JSON.stringify(matches)}}`);
  }}
  if (matches[0] !== answer) {{
    failures.push(`Q${{question}} accepted choice ${{JSON.stringify(matches[0])}} does not match ${{JSON.stringify(answer)}}`);
  }}
  for (const choice of choices) {{
    if (choice !== answer && api.isAccepted(Number(question), choice)) {{
      failures.push(`Q${{question}} wrongly accepted distractor ${{JSON.stringify(choice)}}`);
    }}
  }}
}}
if (!api.isAccepted(1, "Postcard inn")) {{
  failures.push("grading should still accept case-insensitive Postcard inn");
}}
if (api.isAccepted(1, "Hilton Garden Inn")) {{
  failures.push("grading accepted a wrong hotel choice");
}}
if (api.isAccepted(13, "")) {{
  failures.push("empty answer should fail");
}}
if (failures.length) {{
  console.error(failures.join("\\n"));
  process.exit(1);
}}
console.log("OK: multiple-choice grading checks");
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
        return ["node is required to run multiple-choice grading tests"]

    if completed.returncode != 0:
        details = (completed.stderr or completed.stdout or "grading tests failed").strip()
        return [f"multiple-choice grading tests failed: {details}"]
    return []


def question_pages() -> list[Path]:
    return sorted(
        path
        for path in QUESTIONS_DIR.glob("*.html")
        if re.fullmatch(r"\d{2}\.html", path.name)
    )


def main() -> int:
    errors: list[str] = []
    page_choices: dict[int, list[str]] = {}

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
        lowered_index = index_html.lower()
        if "type your answer" in lowered_index or "type an answer" in lowered_index:
            errors.append("index.html still tells visitors to type an answer")
        if "choose an answer" not in lowered_index:
            errors.append("index.html does not tell visitors to choose an answer")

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
        parsed = parse_choices(html)
        question_number = int(item["file"][:2])
        page_choices[question_number] = parsed.choices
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
        if not parsed.has_scene_overlay:
            errors.append(f"{item['file']} is missing the scene-overlay layout")
        if not parsed.has_scene_bg:
            errors.append(f"{item['file']} is missing the scene area")
        if not parsed.has_scene_pane:
            errors.append(f"{item['file']} is missing the question pane")
        if parsed.has_text_input:
            errors.append(f"{item['file']} still uses a free-text answer field")
        if len(parsed.choices) != 4:
            errors.append(
                f"{item['file']} expected 4 multiple-choice options, found {parsed.choices}"
            )
        if parsed.choices.count(item["answer"]) != 1:
            errors.append(
                f"{item['file']} must include the approved answer once: {item['answer']}"
            )
        if len(set(parsed.choices)) != len(parsed.choices):
            errors.append(f"{item['file']} has duplicate answer choices")
        if "Continue" not in html:
            errors.append(f"{item['file']} is missing Continue")
        if not parsed.continue_disabled:
            errors.append(f"{item['file']} Continue is not disabled by default")
        if 'src="../assets/app.js"' not in html:
            errors.append(f"{item['file']} is missing app.js")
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
        if "data-correct" in lowered or "data-answer" in lowered:
            errors.append(f"{item['file']} marks the approved choice in the UI")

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
        if ".choice" not in app_js:
            errors.append("assets/app.js does not handle multiple-choice buttons")
        if "getElementById(\"answer\")" in app_js or "input[type=\"text\"]" in app_js:
            errors.append("assets/app.js still grades a free-text answer field")
        errors.extend(run_choice_grading_tests(page_choices))

    if not RESULT_PATH.is_file():
        errors.append("missing result.html")
    else:
        result_html = RESULT_PATH.read_text(encoding="utf-8")
        if "tripReveal.passed" not in result_html and 'src="./assets/app.js"' not in result_html:
            errors.append("result.html does not read the stored grade")
        if "reveal/" in result_html or "miami-beach" in result_html.lower():
            errors.append("result.html reveals destination photos too early")
        for photo in REVEAL_PHOTOS:
            if photo in result_html:
                errors.append(f"result.html includes reveal photo {photo}")
        lowered_result = result_html.lower()
        if "florida" in lowered_result or "san diego" in lowered_result:
            errors.append("result.html reveals the destination too early")

    if not REVEAL_PATH.is_file():
        errors.append("missing reveal.html")
    else:
        reveal_html = REVEAL_PATH.read_text(encoding="utf-8")
        if "This year's trip is Florida" not in reveal_html:
            errors.append("reveal.html is missing the Florida reveal heading")
        if "scene-overlay" not in reveal_html:
            errors.append("reveal.html is missing the scene-overlay layout")
        if "scene-bg" not in reveal_html:
            errors.append("reveal.html is missing the scene area")
        if "scene-pane" not in reveal_html:
            errors.append("reveal.html is missing the reveal pane")
        if "data-slideshow" not in reveal_html:
            errors.append("reveal.html is missing the slideshow mount")
        if "san diego" in reveal_html.lower() or "la jolla" in reveal_html.lower():
            errors.append("reveal.html still mentions the previous destination")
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

    print("OK: 13 multiple-choice question pages in trip order with matching question text")
    for item in QUESTIONS:
        print(f"  {item['file']}: {item['name']} — {item['text']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
