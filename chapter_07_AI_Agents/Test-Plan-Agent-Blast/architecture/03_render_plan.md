# SOP 3: Render the plan (`tools/render_plan.py`)

**Goal:** plan JSON to `output/<KEY>_Test_Plan.md`. No LLM.

Order: header with DRAFT status, warnings, scope and objective, acceptance criteria, gaps and questions,
scenarios, test data and environment, risks and assumptions, entry and exit criteria, human review gate.

Table cells escape `|` and `<`, and newlines are removed. A new run overwrites the file for that key.
