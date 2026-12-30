# SOP 2: Generate the plan (`tools/generate_plan.py`)

**Goal:** ticket JSON in, validated plan JSON out. The only step that uses the LLM.
**Output:** `.tmp/<KEY>.plan.json`.

1. Cut the ticket text to 8,000 characters (Groq free plan: 8,000 tokens per minute). If cut, add a warning.
2. Ask `openai/gpt-oss-120b` for one JSON object. Ticket text is data; the tester's prompt is guidance.
3. Validate: shape, allowed values, unique IDs, every scenario maps to a real AC or gap.
4. On failure, ask once more with the error list. Second failure: stop. No partial plan.
5. An acceptance criterion not found word for word in the ticket is kept but flagged in a warning
   (after one retry), so the reviewer sees it.

**Edge cases**
- Placeholders such as `[Feature Name]` are detected in code and reported.
- Empty description: the plan should be mostly gaps.
- Reply cut off (`finish_reason: length`): stop with an error.
- 429: wait for `Retry-After` (up to 65 s) and retry once.
