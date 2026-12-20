from scripts.stage_artifacts import stage_all


def test_restage_preserves_sibling_outputs(tmp_path):
    receipt = tmp_path / "receipt.json"
    receipt.write_text("{}")
    stage_all(tmp_path)
    stale = tmp_path / "image-context" / "stale.txt"
    stale.touch()
    stage_all(tmp_path)
    assert receipt.read_text() == "{}"
    assert not stale.exists()
