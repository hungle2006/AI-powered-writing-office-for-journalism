# Bounded editorial tool advice

`OFFICE_HARNESS_TOOL_ADVICE_ENABLED=1` plus the existing assisted Harness flag
allows an exact, explicitly approved Free Only Atlas call in a dedicated
single-node workflow. The model receives only the user-approved goal and the
current deterministic menu of available tool names. This is not an autonomous
execution mode. The proposal planner is read-only and model-free; creating the
plan does not send a request, and reviewing checkpoints does not replay it.

The output is accepted only if it is a strict, bounded JSON object with fields
`v` (integer 1) and `tool` (one exact title from the allowed enum, or null).
Malformed output, extra fields, duplicate keys, unknown tools, lost receipts,
or tools outside the original **and** current allowlist yield no suggestion.
No parameters, URLs, arguments, generated code, dataset values, private
evidence, or commands are taken from the model output. No fallback or automatic
retry is enabled. The stored outcome remains plain untrusted text, while the
observation exposes a safe structured suggestion and an input requirement.
A subsequent tool effect must be entered and approved in its own ordinary plan
with its ordinary exact approval checks; no append or dependent step can be
created inside the dedicated advice workflow.

Regression tests use the real SQLite-backed Worker claim/reservation path,
an isolated simulated provider, and observed zero Native/Scientific Tool
invocations. These are not Production acceptance; the flag defaults to off.

In Harness, choose **Atlas · AI tư vấn chọn công cụ (Free Only)**, save the
dedicated plan, and preview before confirming model execution. Use
**Đánh giá các checkpoint đã lưu** to read the validated result. For an allowed
suggestion, **Chuẩn bị kế hoạch riêng** opens the existing planner with only
the tool selected. Public/project query, numeric values, and approval fields
stay blank; clicking that button does not write anything or call a tool.
