import os
import sys

import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "code"))
DATA = os.path.join(HERE, "..", "data")
needs_data = pytest.mark.skipif(not os.path.exists(os.path.join(DATA, "labels.jsonl.gz")), reason="snapshot absent")


@needs_data
@pytest.mark.parametrize("which", ["dev", "test"])
def test_two_implementations_agree_on_eligible_count(which):
    import eligible_count
    import recompute
    from load import load
    groups, index, _ = load(DATA, (which,))
    first = eligible_count.count(groups, index)["eligible: reference carries a boxed-warning section"]
    assert first == recompute.eligible(DATA, which) > 0
