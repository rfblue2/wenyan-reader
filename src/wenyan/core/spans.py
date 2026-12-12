from collections.abc import Sequence

from wenyan_models.artifacts.segment import TokenItem
from wenyan_models.domain.spans import TextSpan
from wenyan_models.domain.validation import CheckResult, ValidationReport
from wenyan_models.text.tokenization import is_punctuation_char


def validate_spans(text_length: int, spans: Sequence[TextSpan]) -> ValidationReport:
    """Check that `spans` tile `[0, text_length)` exactly: no gaps, overlaps, or empty spans."""
    if not spans:
        return ValidationReport.from_checks([CheckResult(code="empty", message="no spans provided")])
    ordered = sorted(spans, key=lambda span: span.start)
    checks: list[CheckResult] = []
    if ordered[0].start != 0:
        checks.append(CheckResult(code="start", message="spans must start at 0"))
    if ordered[-1].end != text_length:
        checks.append(CheckResult(code="end", message="spans must end at text length"))
    for index, span in enumerate(ordered):
        if span.start < 0 or span.end > text_length or span.start >= span.end:
            checks.append(CheckResult(code="bounds", message="invalid span bounds"))
        if index > 0 and span.start != ordered[index - 1].end:
            checks.append(CheckResult(code="gap", message="spans must be contiguous"))
    return ValidationReport.from_checks(checks)


def validate_tokens(text: str, tokens: Sequence[TokenItem]) -> ValidationReport:
    """Check token offsets: `surface == text[start:end]`, in order, non-overlapping, covering every
    non-punctuation character of `text`."""
    checks: list[CheckResult] = []
    covered = [False] * len(text)
    previous_end = 0
    for token in tokens:
        if not 0 <= token.start < token.end <= len(text):
            checks.append(CheckResult(code="token-bounds", message=f"token {token.id} has invalid offsets"))
            continue
        if text[token.start : token.end] != token.surface:
            checks.append(CheckResult(code="token-surface", message=f"token {token.id} surface does not match text"))
        if token.start < previous_end:
            checks.append(CheckResult(code="token-order", message=f"token {token.id} overlaps or is out of order"))
        previous_end = max(previous_end, token.end)
        covered[token.start : token.end] = [True] * (token.end - token.start)
    missing = [character for character, hit in zip(text, covered) if not hit and not is_punctuation_char(character)]
    if missing:
        checks.append(CheckResult(code="token-coverage", message=f"characters not covered by tokens: {''.join(missing)}"))
    return ValidationReport.from_checks(checks)


def validate_segment_texts(paragraph_text: str, segment_texts: Sequence[str]) -> ValidationReport:
    """Check that segments are non-empty and concatenate to the paragraph text (edge whitespace ignored)."""
    checks: list[CheckResult] = []
    if not segment_texts:
        checks.append(CheckResult(code="empty", message="no segments proposed"))
    if any(not text for text in segment_texts):
        checks.append(CheckResult(code="empty-segment", message="segment text is empty"))
    if "".join(segment_texts) != paragraph_text.strip():
        checks.append(
            CheckResult(code="segment-reconstruction", message="segment texts do not concatenate to the paragraph")
        )
    return ValidationReport.from_checks(checks)
