from wenyan.core.spans import validate_segment_texts, validate_spans, validate_tokens
from wenyan_models.artifacts.segment import TokenItem
from wenyan_models.domain.enums import ValidationStatus
from wenyan_models.domain.ids import paragraph_id
from wenyan_models.domain.spans import ParagraphSpan


def test_ordered_spans_pass() -> None:
    result = validate_spans(
        6,
        [
            ParagraphSpan(id=paragraph_id("p1"), start=0, end=3),
            ParagraphSpan(id=paragraph_id("p2"), start=3, end=6),
        ],
    )
    assert result.status == ValidationStatus.PASSED


def test_gap_fails() -> None:
    result = validate_spans(
        6,
        [ParagraphSpan(id=paragraph_id("p1"), start=0, end=2), ParagraphSpan(id=paragraph_id("p2"), start=3, end=6)],
    )
    assert result.status == ValidationStatus.FAILED
    assert result.checks


def test_overlap_fails() -> None:
    result = validate_spans(
        6,
        [
            ParagraphSpan(id=paragraph_id("p1"), start=0, end=4),
            ParagraphSpan(id=paragraph_id("p2"), start=3, end=6),
        ],
    )
    assert result.status == ValidationStatus.FAILED


def _token(token_id: str, surface: str, start: int, end: int) -> TokenItem:
    return TokenItem(id=token_id, surface=surface, start=start, end=end)


def test_validate_tokens_passes_when_offsets_match_and_cover_text() -> None:
    report = validate_tokens("孫子曰：兵", [_token("a", "孫子", 0, 2), _token("b", "曰", 2, 3), _token("c", "兵", 4, 5)])
    assert report.status == ValidationStatus.PASSED


def test_validate_tokens_reports_surface_order_and_coverage() -> None:
    report = validate_tokens("孫子曰兵", [_token("a", "曰", 2, 3), _token("b", "孫", 0, 1)])
    codes = {check.code for check in report.checks}
    assert codes == {"token-order", "token-coverage"}
    report = validate_tokens("孫子", [_token("a", "子孫", 0, 2)])
    assert [check.code for check in report.checks] == ["token-surface"]


def test_validate_segment_texts() -> None:
    assert validate_segment_texts("甲乙。\n\n", ["甲", "乙。"]).status == ValidationStatus.PASSED
    codes = {check.code for check in validate_segment_texts("甲乙", ["甲", ""]).checks}
    assert codes == {"empty-segment", "segment-reconstruction"}
