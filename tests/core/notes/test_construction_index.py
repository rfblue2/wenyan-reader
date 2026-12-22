import pytest

from wenyan.core.notes.construction_index import could_apply
from wenyan_models.artifacts.segment import GrammarNoteItem


@pytest.mark.parametrize(
    ("key", "applies"),
    [
        ("凡-general-rule", True),
        ("凡此-sums-up-list", False),
        ("implied-if", True),
        ("destination-without-於", True),
        ("因X應Y-made-up", True),
    ],
)
def test_could_apply_needs_every_character_before_the_hyphen(key: str, applies: bool) -> None:
    assert could_apply(key, "凡火攻，必因五火之變而應之") is applies


def test_note_without_constructions_serializes_as_before() -> None:
    note = GrammarNoteItem(id="n", anchorTokenIds=("t",), body="b")
    assert note.model_dump_json(by_alias=True) == '{"id":"n","anchorTokenIds":["t"],"body":"b"}'
