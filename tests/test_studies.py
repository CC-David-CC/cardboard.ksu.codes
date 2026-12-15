"""The ten private starter copies share only immutable authored geometry."""
import pytest

from app.fabrication import layout
from app.model import digest, normalize
from app.pieces import components
from app.studies import architecture

CASES = [
    ('Vernacular', 'cottage', 17, 5, 1188, 3008),
    ('Classical', 'hall', 16, 5, 1836, 3806),
    ('Mediterranean', 'court', 14, 4, 1247, 3265),
    ('Modernist', 'pavilion', 11, 6, 1060, 3957),
    ('Brutalist', 'gallery', 18, 5, 1306, 3610),
]


def test_library_has_five_distinct_pairs_and_templates_are_independent():
    studies = list(architecture())
    assert len(studies) == len({s['id'] for s in studies}) == len({s['document']['name'] for s in studies}) == 10
    assert len({digest(s['document']) for s in studies}) == 10
    saved = studies[1]['document']['layers']['5'].copy()
    studies[0]['document']['layers']['0'].clear()
    assert studies[1]['document']['layers']['5'] == saved
    assert next(architecture())['document']['layers']['0'] == saved


@pytest.mark.parametrize('style,key,height,grade,cells,combined', CASES)
def test_building_is_unchanged_on_its_site(style, key, height, grade, cells, combined):
    plain, site = (s for s in architecture() if s['style'] == style)
    assert (plain['id'], site['id']) == (key + '-building', key + '-site')
    assert (plain['site_layers'], site['site_layers']) == (0, grade)
    building, terrain = plain['document']['layers'], site['document']['layers']
    assert sum(map(len, building.values())) == cells
    assert sum(map(len, terrain.values())) == combined
    assert len(building) == height and len(terrain) == height + grade
    assert all(building[str(z)] == terrain[str(z+grade)] for z in range(height))
    for z in range(1, grade):
        assert set(map(tuple, terrain[str(z)])) < set(map(tuple, terrain[str(z-1)]))
    for s in (plain, site):
        doc = s['document']
        assert doc == normalize(doc)
        assert doc['tile_size_um'] == 6350 and doc['thickness_um'] == 4500
        assert doc['width_cells'] == doc['depth_cells'] == 24
        # Each new connected plate has at least one square touching a plate below.
        # This checks geometric contact only. The general editor also permits air gaps.
        below = None
        for cells in doc['layers'].values():
            if below is not None:
                assert all(below.intersection(piece) for piece in components(cells))
            below = set(map(tuple, cells))
        for stock in ('24x36', '36x48'):
            job = layout(doc, 1, stock)
            assert len(job['sheets']) == 1 and job['score_count'] == 0
            assert len(job['sheets'][0]['placements']) == job['piece_count']


def test_readable_entrances_windows_open_courts_and_ravine():
    sheets = {s['id']: s['document']['layers'] for s in architecture()}
    house = sheets['cottage-building']
    assert [11, 17] not in house['1'] and [11, 17] in house['7']
    assert [16, 8] in house['3'] and [16, 8] not in house['4'] and [16, 8] in house['8']
    assert len(components(sheets['hall-building']['4'])) == 5
    assert all([11, 11] not in layer for z, layer in sheets['court-building'].items() if int(z))
    assert [19, 12] not in sheets['pavilion-building']['5']
    assert len(components(sheets['gallery-site']['4'])) == 2
    assert [13, 11] not in sheets['gallery-site']['4'] and [13, 11] in sheets['gallery-site']['5']

