from pathlib import Path

import pytest

from membership_groups import MembershipConflict, MembershipGroupStore


def test_membership_revision_conflict_has_specific_exception(tmp_path: Path):
    store = MembershipGroupStore(tmp_path / "membership_groups.json")
    store.create_group("Regulars", group_id="regulars", expected_revision=0)

    with pytest.raises(MembershipConflict, match="membership revision conflict"):
        store.create_group("VIPs", group_id="vips", expected_revision=0)

    # A conflict must not alter the committed document.
    snapshot = store.snapshot()
    assert snapshot["revision"] == 1
    assert list(snapshot["groups"]) == ["regulars"]
