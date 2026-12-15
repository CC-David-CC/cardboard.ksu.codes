"""The private laser adapter and the original print job share occupancy."""
from itertools import combinations

import pytest

from app import fabrication as fab
from app.examples import EXAMPLES
from app.model import normalize, digest
from app.pieces import pieces


def sample():
    return normalize(dict(name='Two islands', width_cells=4, depth_cells=4, tile_size_um=25400,
                          thickness_um=3000, layers={'0': [[0, 0], [0, 1], [1, 0], [2, 1]],
                                                     '100': [[3, 3]]}))


@pytest.mark.parametrize('bed', list(fab.BEDS))
@pytest.mark.parametrize('doc', [s['document'] for s in EXAMPLES] + [sample()])
def test_one_placement_per_physical_piece(bed, doc):
    job = fab.layout(doc, 6, bed, [])
    stock = {p['id']: p for p in pieces(doc)}
    assert job['source_sha256'] == digest(doc)
    assert job['source_revision'] == 6
    assert job['piece_count'] == len(stock)
    assert job['score_count'] == 0
    for sheet in job['sheets']:
        for p in sheet['placements']:
            source = stock.pop(p['id'])
            assert p['layer'] == source['layer']
            assert not p['scores']
            assert p['x_um'] >= 3175 and p['y_um'] >= 3175
            assert p['x_um'] + p['width_um'] <= sheet['width_um'] - 3175
            assert p['y_um'] + p['height_um'] <= sheet['height_um'] - 3175
            scale = doc['tile_size_um']
            a, b = p['origin_cells']
            assert p['cuts'] == [[[p['x_um'] + (x-a)*scale, p['y_um'] + (y-b)*scale]
                                   for x, y in ring] for ring in source['contours']]
        for a, b in combinations(sheet['placements'], 2):
            assert (a['x_um'] + a['width_um'] + 3175 <= b['x_um'] or
                    b['x_um'] + b['width_um'] + 3175 <= a['x_um'] or
                    a['y_um'] + a['height_um'] + 3175 <= b['y_um'] or
                    b['y_um'] + b['height_um'] + 3175 <= a['y_um'])
    assert not stock


def test_scores_are_explicit_and_local_to_job():
    doc = sample()
    job = fab.layout(doc, 1, scores=[[0, 1, 0, 'v'], [0, 0, 1, 'h']])
    assert job['score_count'] == 2
    assert job['sheets'][0]['placements'][0]['scores'] == [
        [[3175, 28575], [28575, 28575]], [[28575, 3175], [28575, 28575]]]
    assert fab.layout(doc, 1)['score_count'] == 0
    assert doc == sample()


@pytest.mark.parametrize('bad', [[[0, 1, 0, 'v']]*2, [[1, 1, 0, 'v']], [[0, 0, 0, 'h']],
                                 [[True, 1, 0, 'h']], [[0, 1, 1, 'h']], [['x']], {}])
def test_invalid_score(bad):
    with pytest.raises(ValueError):
        fab.layout(sample(), 5, scores=bad)


def test_empty_and_refuse_out_of_sheet():
    assert fab.layout(dict(sample(), layers={}), 1)['sheets'] == []
    with pytest.raises(ValueError):
        fab.layout(sample(), 1, 'custom')
    with pytest.raises(ValueError, match='margin'):
        fab.layout(dict(sample(), tile_size_um=1000000), 1)


def test_accepted_projects_fit_the_editor():
    def study(levels, cells):
        return normalize(dict(sample(), thickness_um=1, depth_cells=48, width_cells=48,
                              tile_size_um=6350, layers={str(n): cells for n in range(levels)}))

    # Sparse stacks consume occupied levels only.
    fab.check_editable(study(4096, [[0, 0]]))
    with pytest.raises(ValueError, match='too large'):
        fab.check_editable(study(4097, [[0, 0]]))
    # 4,096 × 4 disconnected cells fits. A fifth disconnected cell does not.
    separate = [[0, 0], [1, 1], [2, 2], [3, 3]]
    fab.check_editable(study(4096, separate))
    with pytest.raises(ValueError, match='separate pieces'):
        fab.check_editable(study(4096, separate + [[4, 4]]))
    full = [[x, y] for x in range(40) for y in range(25)]
    fab.check_editable(study(250, full))
    with pytest.raises(ValueError, match='too large'):
        fab.check_editable(study(251, full))
