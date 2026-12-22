"""Offline comparison only. Fixtures are not research sources or provider usage."""
import argparse
import json

from _web_root import add_web_root

add_web_root()

from harness_citations import INSTRUCTIONS, drafting_context
from harness_context import MODEL_TASK_PREAMBLE, project_native_draft
from harness_contract import encoded

def fixture(repeat, count, memory_count):
    goal = "Nghiên cứu ví dụ và viết bản nháp dựa trên trích đoạn."
    sources = [{
        "evidence_id": f"web-{i:024x}-0", "id": f"{i:064x}", "body_sha256": "a"*64,
        "url": f"https://example.org/{i}", "title": f"Nguồn kiểm thử {i}",
        "excerpt": "Mô tả dữ liệu mô phỏng. " * repeat + f"Cuối trích đoạn: {i},25%; DOI 10.1038/nphys1170.",
        "verification": "retrieved_not_fact_verified",
    } for i in range(count)]
    return {
        "project": {"id": "a"*36, "revision": 1, "topic": "Bản thử nghiệm có dữ liệu tiếng Việt", "source_ids": ["S1"]},
        "goal": goal, "instruction": goal, "agent_id": "mia",
        "selected_memory": [{
            "memory_id": f"{i:036x}", "scope": "project", "version": 1, "provenance": "user",
            "title": "Giới hạn", "content": "Giữ phương pháp và đơn vị nguyên văn.",
        } for i in range(memory_count)],
        "dependencies": [{"task_id": "native_search", "result_sha256": "c"*64, "result": {
            "native_search": {"schema": "office.harness-native.v1",
                              "packet": {"schema": "office.web-evidence.v1", "sources": sources}}
        }}],
    }


def measure(name, ctx, tokenizer):
    baseline, labels = drafting_context(ctx, {"native_search"})
    candidate, new_labels, counts = project_native_draft(ctx, {"native_search"})
    assert labels == new_labels
    assert [row for group in baseline["dependencies"] for row in group["indexed_excerpts"]] == candidate["evidence"]
    prompts = [MODEL_TASK_PREAMBLE + INSTRUCTIONS + encoded(value) for value in (baseline, candidate)]
    return {
        "case": name, **counts,
        "task_message_utf8_bytes": [len(prompt.encode()) for prompt in prompts],
        "task_message_token_estimate_o200k": [len(tokenizer.encode(prompt)) for prompt in prompts] if tokenizer else None,
        "model_calls": 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--estimate-tokens", action="store_true", help="optional tiktoken o200k estimate, not Gemini billing")
    args = parser.parse_args()
    tokenizer = None
    if args.estimate_tokens:
        import tiktoken
        tokenizer = tiktoken.get_encoding("o200k_base")
    for name, ctx in (("short", fixture(1, 1, 0)), ("long", fixture(36, 2, 0)),
                      ("duplicate_memory", fixture(5, 2, 5))):
        print(json.dumps(measure(name, ctx, tokenizer), ensure_ascii=False))


if __name__ == "__main__":
    main()
