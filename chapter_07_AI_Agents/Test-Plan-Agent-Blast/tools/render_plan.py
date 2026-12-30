"""SOP: architecture/03_render_plan.md. Plan JSON to Markdown, no LLM."""
from datetime import datetime

from tools import config


def _text(value):
    return " ".join(str(value).split()).replace("<", "&lt;").replace("|", "\\|")


def _bullets(items):
    return [f"- {_text(i)}" for i in items] or ["- None stated"]


def _table(headers, rows):
    if not rows:
        return ["None"]
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    return lines + ["| " + " | ".join(_text(c) for c in row) + " |" for row in rows]


def to_markdown(plan, ticket, warnings, model):
    md = [
        f"# Test Plan: {ticket['key']}: {_text(plan['title'])}",
        "",
        "> Status: **DRAFT, pending human review.** Not approved until a QA owner signs off.",
        "",
        f"Ticket: {ticket['url']}  ",
        f"Generated: {datetime.now():%Y-%m-%d %H:%M} with {_text(model)}",
    ]

    def section(title, lines):
        md.extend(["", f"## {title}", "", *lines])

    if warnings:
        section("Warnings", _bullets(warnings))
    section("1. Scope and objective", [
        f"**Objective:** {_text(plan['objective'])}", "",
        "**In scope**", "", *_bullets(plan["in_scope"]), "",
        "**Out of scope**", "", *_bullets(plan["out_of_scope"]),
    ])
    section("2. Acceptance criteria", _table(
        ["ID", "Criterion"], [(a["id"], a["text"]) for a in plan["acceptance_criteria"]]))
    section("3. Gaps and questions for the author", _table(
        ["ID", "Area", "Severity", "Finding", "Question"],
        [(g["id"], g["area"], g["severity"], g["finding"], g["question"]) for g in plan["gaps"]]))
    section("4. Test scenarios", _table(
        ["ID", "Priority", "Type", "Scenario", "Maps to"],
        [(s["id"], s["priority"], s["type"], s["scenario"], ", ".join(s["maps_to"]))
         for s in plan["scenarios"]]))
    section("5. Test data and environment", [
        "**Data**", "", *_bullets(plan["test_data"]), "",
        "**Environment**", "", *_bullets(plan["environments"]),
    ])
    section("6. Risks and assumptions", [
        *_table(["Risk", "Mitigation"], [(r["risk"], r["mitigation"]) for r in plan["risks"]]), "",
        "**Assumptions**", "", *_bullets(plan["assumptions"]),
    ])
    section("7. Entry and exit criteria", [
        "**Entry**", "", *_bullets(plan["entry_criteria"]), "",
        "**Exit**", "", *_bullets(plan["exit_criteria"]),
    ])
    section("Human review gate", [
        "- [ ] Open questions answered",
        "- [ ] Scope and priorities confirmed",
        "- [ ] Approved by: ____________",
    ])
    return "\n".join(md) + "\n"


def save(key, markdown):
    path = config.ROOT / "output" / f"{key}_Test_Plan.md"
    path.parent.mkdir(exist_ok=True)
    path.write_text(markdown, encoding="utf-8")
    return path
