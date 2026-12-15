"""Assembly IDs always belong to one occupied, unscored strip of material."""
import pytest

from app.fabrication import layout
from app.labels import GLYPHS
from app.model import manifest, normalize
from app.placement_guide import shape_groups


def design(layers, scale=6350):
    return normalize(dict(name="Layer key", width_cells=12, depth_cells=12, thickness_um=1,
                          tile_size_um=scale, layers=layers))


def pieces(job):
    return {p["id"]: p for sheet in job["sheets"] for p in sheet["placements"]}


@pytest.mark.parametrize("scale", [6350, 6351, 12700, 25400])
def test_every_label_lies_inside_its_part_and_clear_of_scores(scale):
    ring = [[x, y] for y in range(6) for x in range(6) if x in (0, 5) or y in (0, 5)]
    above = [[0, y] for y in range(1, 6)]
    doc = design({"0": ring + [[2, 2]], "1": above, "304799": [[10, 11]]}, scale)
    job = layout(doc, 1, scores=[[0, 0, 2, "h"], [0, 4, 0, "v"]])
    stock = pieces(job)
    assert job["assembly_labels"] and job["label_count"] == 4
    # Only a one-inch cell fits the full horizontal ID in this thin covered strip.
    assert stock["L0-P1"]["label"]["vertical"] == (scale != 25400)
    assert stock["L0-P1"]["label"]["covered"]
    assert not stock["L0-P2"]["label"]["covered"]
    for pid, p in stock.items():
        label = p["label"]
        assert label["text"] == pid == "-".join(label["rows"])
        assert label["height_um"] >= 1000
        assert len(label["paths"]) == sum(len(GLYPHS[key]) for row in label["rows"] for key in row)
        points = [pt for line in label["paths"] for pt in line]
        xs, ys = zip(*points)
        # Check the entire enclosing rectangle, including between vertices.
        for x in range(min(xs)-500, max(xs)+501, 100):
            for y in range(min(ys)-500, max(ys)+501, 100):
                xy = [(u-p[k])//scale+origin for u, k, origin in zip(
                    [x, y], ["x_um", "y_um"], p["origin_cells"])]
                assert xy in doc["layers"][str(p["layer"])]
        for (x, y), (a, b) in p["scores"]:
            assert (max(xs)+500 <= x or min(xs)-500 >= a or
                    max(ys)+500 <= y or min(ys)-500 >= b)


def test_counts_include_translated_parts_but_distinguish_score_positions():
    doc = design({"2": [[1, 0], [2, 0], [5, 2], [6, 2]], "3": [[2, 4], [3, 4]],
                  "7": [[2, 4], [3, 4]], "8": [[8, 4], [8, 5]]})
    scores = [[7, 3, 4, "v"]]
    job = layout(doc, 2, scores=scores)
    groups = shape_groups(manifest(doc, 2), job)
    assert [[p["id"] for p, _, _ in g] for g in groups] == [
        ["L2-P1", "L2-P2", "L3-P1"], ["L7-P1"], ["L8-P1"]]
    plain = layout(doc, 2, scores=scores, labels=False)
    assert not plain["assembly_labels"] and plain["label_count"] == 0
    assert job["sheets"] == plain["sheets"]
    assert job["source_sha256"] == plain["source_sha256"]


@pytest.mark.parametrize("bad", [None, 0, 1, "true", {}, []])
def test_only_boolean_label_choices(bad):
    with pytest.raises(ValueError, match="assembly"):
        layout(design({}), 1, labels=bad)
