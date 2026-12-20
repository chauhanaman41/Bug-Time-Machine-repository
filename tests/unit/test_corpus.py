import pytest

from btm.corpus import differential_flags, select_public_cases


def test_public_cases_are_bounded_and_unique():
    assert select_public_cases([b"a", b"ab", b"a"]) == [1, 0]
    with pytest.raises(ValueError):
        select_public_cases([bytes(4097)])


def test_abstain_when_peers_disagree_or_target_missing():
    assert differential_flags("ynn?", ("yyny", "ynny")) == (0, None, 0, None)
    assert differential_flags("n", ("y", "y", "n")) == (1,)
    with pytest.raises(ValueError):
        differential_flags("y", ("", "y"))


def test_disagreement_first_and_no_replacement():
    from btm.corpus import public_case_batches

    peers = ("y" * 281, "y" * 280 + "n", "y" * 281)
    batches = public_case_batches(peers, seed=45)
    assert list(map(len, batches)) == [95, 95, 91]
    assert batches[0][0] == 280
    assert sorted(i for batch in batches for i in batch) == list(range(281))
    assert batches == public_case_batches(peers, seed=45)
    assert batches != public_case_batches(peers, seed=46)
    for bad in [("n",), ("n", "yy"), ("y", "x")]:
        with pytest.raises(ValueError):
            public_case_batches(bad, seed=1)


def test_exception_alerts_stay_separate_from_peer_disagreements():
    from btm.corpus import public_case_alerts

    assert public_case_alerts("yi?n", ("nnnn", "nnny")) == ({0}, {1, 2})
    with pytest.raises(ValueError):
        public_case_alerts("!", ("y", "y"))
