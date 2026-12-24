"""Conservative output ceilings; never shorten the user prompt or evidence."""
import re
import unicodedata

# Every role has its own short-request ceiling. These are allowances, not
# usage estimates. Greater allowances for roles that usually explain results.
SHORT_LIMIT = {
    "atlas": 3072, "sofia": 3328, "leo": 3328, "noah": 3584,
    "oliver": 3072, "kai": 3328, "mia": 3072, "eva": 3328,
    "emma": 3072, "luna": 3072, "hugo": 3584, "iris": 3072,
}
SHORT = re.compile(
    r"\b(?:mot cau|hai cau|ba cau|viet ngan gon|that ngan gon|one sentence|"
    r"two sentences|three sentences|very briefly|(?:toi da|khong qua|at most|up to) "
    r"(?:[1-9]|[1-9][0-9]|1[0-9]{2}|200) (?:tu|words?))\b"
)
WEIGHTY = re.compile(
    r"https?://|doi\.org|\bdoi\b|\[\s*(?:s\d+|ev-[0-9a-f]+)\s*\]|"
    r"\b(?:nguon|trich dan|bang chung|kiem chung|chung cu|doi chieu|phan tich|"
    r"nghien cuu|chi tiet|du lieu|thong ke|so sanh|citation|source|evidence|"
    r"verify|compare|analysis|research|detailed|dataset|statistics)\b|\x60{3}"
)

def output_budget(provider, model, role, task, mode):
    gemini = provider == "Google Gemini"
    if mode == "test":
        return (2048 if gemini else 256), "probe"
    baseline = 8192 if gemini else 4096
    # Keep default allowance when tokens may include provider-managed reasoning.
    # No change to any model's reasoning parameters.
    model = model.lower()
    if gemini or provider == "Cohere" or re.search(r"gpt-oss|thinking|reason|deepseek|nemotron|qwen|glm", model):
        return baseline, "provider_default"
    if len(task) <= 600 and role in SHORT_LIMIT and "\n" not in task:
        if task.isascii():
            folded = task.lower()
        else:
            folded = unicodedata.normalize("NFD", task.lower().replace("đ", "d"))
            folded = "".join(c for c in folded if not unicodedata.combining(c))
        if SHORT.search(folded) and not WEIGHTY.search(folded):
            return SHORT_LIMIT[role], "explicit_short"
    return baseline, "standard"


# Internal Harness policy: budget units are worst-case envelopes, not billing.
# Each durable model node reserves the same envelope by its existence in the
# three-node admission limit; neither actual usage nor unknown outcomes release it.
ASSISTED_INPUT_BYTES = 8000
ASSISTED_OUTPUT_TOKENS = 4096
ASSISTED_MODEL_LIMIT = 3


def harness_output_budget(provider, model, role, task, mode, assisted=False):
    ceiling, policy = output_budget(provider, model, role, task, mode)
    if assisted and mode == "task":
        return min(ceiling, ASSISTED_OUTPUT_TOKENS), "assisted_workflow"
    return ceiling, policy
