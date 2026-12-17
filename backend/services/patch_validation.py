# FIXES: ai_remediation.py (line 198)
#   `patched_code` returned by the LLM was accepted with no type/size check,
#   no syntax validation, and no re-scan to confirm the finding was actually
#   fixed. A malformed or unsafe model response could be presented as a patch.
#
# WIRE-IN:
#   After receiving the LLM's response, call PatchValidator.validate() before
#   ever returning/storing/presenting patched_code to the user. If validation
#   fails, return an explicit "patch rejected" result rather than falling back
#   to presenting unvalidated output.

from __future__ import annotations

import ast
from dataclasses import dataclass, field


@dataclass
class PatchValidationResult:
    accepted: bool
    reasons: list[str] = field(default_factory=list)


class PatchValidator:
    def __init__(self, analyzer_rerun_fn=None, max_size_ratio: float = 3.0):
        """
        analyzer_rerun_fn: callable(code: str, rule_id: str) -> bool
            Should return True if the specific finding's rule STILL triggers
            on the patched code (i.e. False means "finding appears fixed").
            Wire this to your existing analyzer/orchestrator's single-rule
            entry point.
        max_size_ratio: reject patches wildly larger than the original, as a
            cheap guard against runaway/garbage model output.
        """
        self.analyzer_rerun_fn = analyzer_rerun_fn
        self.max_size_ratio = max_size_ratio

    def validate(
        self,
        original_code: str,
        patched_code: object,
        rule_id: str,
        language: str = "python",
    ) -> PatchValidationResult:
        reasons = []

        # 1. Type check — the model might return something that isn't even a string
        #    (e.g. a dict if it ignored formatting instructions).
        if not isinstance(patched_code, str) or not patched_code.strip():
            return PatchValidationResult(False, ["patched_code is not a non-empty string"])

        # 2. Size sanity check
        if len(original_code) > 0:
            ratio = len(patched_code) / max(len(original_code), 1)
            if ratio > self.max_size_ratio:
                reasons.append(f"patched_code is {ratio:.1f}x original size (limit {self.max_size_ratio}x)")

        # 3. Syntax validation (language-specific; Python shown, extend per-language)
        if language == "python":
            try:
                ast.parse(patched_code)
            except SyntaxError as e:
                reasons.append(f"patched_code is not valid Python: {e}")

        # 4. Re-scan to confirm the specific finding is actually resolved
        if self.analyzer_rerun_fn is not None:
            try:
                still_triggers = self.analyzer_rerun_fn(patched_code, rule_id)
                if still_triggers:
                    reasons.append(f"rule '{rule_id}' still triggers on patched code")
            except Exception as e:
                reasons.append(f"could not re-run analyzer to confirm fix: {e}")

        return PatchValidationResult(accepted=(len(reasons) == 0), reasons=reasons)


if __name__ == "__main__":
    validator = PatchValidator(analyzer_rerun_fn=lambda code, rule_id: False)

    # Malformed syntax should be rejected
    result = validator.validate("x = 1", "def broken(:", "CWE-000")
    assert not result.accepted
    print("Rejected malformed syntax as expected:", result.reasons)

    # Valid patch should pass
    result = validator.validate("x = 1", "x = 2", "CWE-000")
    assert result.accepted
    print("OK: patch_validation.py self-test passed")
