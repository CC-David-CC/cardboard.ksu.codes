"""KSU laser sheets. All topology and packing decisions are integer operations."""
from collections import defaultdict
import json
from pathlib import Path
import subprocess

from .model import digest
from .pieces import components, pieces

INCH = 25400
MARGIN = GAP = INCH // 8
MAX_PIECES = 16384
BEDS = {'24x36': (36 * INCH, 24 * INCH), '36x48': (48 * INCH, 36 * INCH)}
ENCODER = Path(__file__).resolve().parent.parent / 'cardboard-ai'


def check_capacity(doc):
    # Keep accepted drafts reopenable by the grid. Never truncate geometry.
    if len(doc['layers']) > 4096 or sum(map(len, doc['layers'].values())) > 250000:
        raise ValueError('This job is too large to render. Split the model into smaller projects.')


def check_editable(doc):
    """Validate the editor's work budget before accepting a project save."""
    check_capacity(doc)
    if sum(map(len, doc['layers'].values())) <= MAX_PIECES:
        return  # Every component needs at least one occupied cell.
    # Count disconnected sets without constructing cut contours. Repeated
    # layers have identical components and each consumes its own quantity.
    counts, total = {}, 0
    for cells in doc['layers'].values():
        pattern = tuple(map(tuple, cells))
        if pattern not in counts:
            counts[pattern] = len(components(cells))
        total += counts[pattern]
        if total > MAX_PIECES:
            raise ValueError('Too many separate pieces. Split the model into smaller projects.')


def score_edges(doc, requested):
    """Only a specifically selected shared cell edge may be scored."""
    if not isinstance(requested, list) or len(requested) > 4096:
        raise ValueError('Select up to 4096 individual score lines.')
    by_layer = defaultdict(list)
    seen = set()
    for mark in requested:
        if (not isinstance(mark, list) or len(mark) != 4 or
                any(type(n) is not int for n in mark[:3]) or mark[3] not in ('h', 'v')
                or tuple(mark) in seen):
            raise ValueError('Invalid or repeated score line.')
        z, x, y, direction = mark
        seen.add(tuple(mark))
        by_layer[z].append((x, y, direction))
    result = defaultdict(list)
    for z, marks in sorted(by_layer.items()):
        cells = doc['layers'].get(str(z), [])
        owner = {cell: f'L{z}-P{i}' for i, group in enumerate(components(cells), 1) for cell in group}
        for x, y, direction in sorted(marks):
            other = (x - 1, y) if direction == 'v' else (x, y - 1)
            if (x, y) not in owner or owner[x, y] != owner.get(other):
                raise ValueError('Choose an interior grid edge between two cells of the same piece.')
            end = (x, y + 1) if direction == 'v' else (x + 1, y)
            result[owner[x, y]].append([(x, y), end])
    return result


def layout(doc, revision, bed='24x36', scores=None):
    check_capacity(doc)
    if not isinstance(bed, str) or bed not in BEDS:
        raise ValueError('Choose a KSU sheet size.')
    width, height = BEDS[bed]
    scale = doc['tile_size_um']
    marks = score_edges(doc, [] if scores is None else scores)
    stock = pieces(doc)
    if len(stock) > MAX_PIECES:
        raise ValueError('Too many separate pieces. Split the model into smaller projects.')
    sheets, rows = [], []

    def order(piece):
        x0, y0, x1, y1 = piece['bounds_cells']
        return y0 - y1, x0 - x1

    # First-fit decreasing height with conservative bounding rectangles.
    # Preserve orientation so drawings and assembly references stay aligned.
    for p in sorted(stock, key=order):
        x0, y0, x1, y1 = p['bounds_cells']
        w, h = (x1 - x0) * scale, (y1 - y0) * scale
        if w + 2 * MARGIN > width or h + 2 * MARGIN > height:
            raise ValueError(f'{p["id"]} exceeds the sheet margin. Choose larger stock.')
        for row in rows:
            if row['x'] + w <= width - MARGIN and row['height'] >= h:
                break
        else:
            y = rows[-1]['y'] + rows[-1]['height'] + GAP if rows else MARGIN
            if not sheets or y + h > height - MARGIN:
                sheets.append(dict(number=len(sheets) + 1, width_um=width, height_um=height, placements=[]))
                y = MARGIN
            row = dict(sheet=sheets[-1], x=MARGIN, y=y, height=h)
            rows.append(row)
        dx, dy = row['x'] - x0 * scale, row['y'] - y0 * scale

        def place(lines):
            return [[[dx + x * scale, dy + y * scale] for x, y in line] for line in lines]

        row['sheet']['placements'].append(dict(
            id=p['id'], layer=p['layer'], origin_cells=[x0, y0],
            x_um=row['x'], y_um=row['y'], width_um=w, height_um=h,
            cuts=place(p['contours']), scores=place(marks[p['id']])))
        row['x'] += w + GAP
    return dict(profile='KSU Digital Fabrication Lab', bed=bed, margin_um=MARGIN, gap_um=GAP,
                stroke_um=1, tile_size_um=scale, source_name=doc['name'], source_revision=revision, source_sha256=digest(doc),
                piece_count=len(stock), score_count=sum(map(len, marks.values())), sheets=sheets)


def illustrator(sheet, *, encoder=ENCODER):
    # Keep the private job off disk. A user cannot supply a path or a program.
    job = {k: sheet[k] for k in ('width_um', 'height_um')}
    job['placements'] = [{k: p[k] for k in ('id', 'cuts', 'scores')} for p in sheet['placements']]
    try:
        result = subprocess.run([str(encoder)], input=json.dumps(job, separators=(',', ':')).encode(),
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, check=True)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError('Illustrator export could not finish. No partial sheet was issued.') from exc
    if not result.stdout.startswith(b'%PDF-') or b'/AIPrivateData' not in result.stdout:
        raise ValueError('Missing editable Illustrator data.')
    return result.stdout


def add_sheets(content, job):
    content['laser/layout.json'] = json.dumps(job, indent=2).encode()
    total = len(content['laser/layout.json'])
    for sheet in job['sheets']:
        data = illustrator(sheet)
        total += len(data)
        if total > 120 * 1024 * 1024:
            raise ValueError('The complete kit is too large. Download each sheet separately.')
        content[f'laser/sheet-{sheet["number"]:02}.ai'] = data
    content['README.txt'] += (
        f'\nKSU Digital Fabrication Lab | {job["bed"]} inches | {len(job["sheets"])} sheets\n'
        f'{job["piece_count"]} physical pieces, {job["score_count"]} explicitly selected score lines.\n'
        'Each .ai is one landscape sheet at 1:1. Cut each sheet once. '
        'Repeated layers are already laid out in full. Sheet coordinates in layout.json '
        'are micrometres from the upper left. Piece IDs use the zero-based design level.\n'
        'Laser Cut: RGB red. Laser Score: RGB yellow. No fill. 0.001 mm strokes. '
        '1/8 inch clear margin. No automatic folds. Scores apply to this export only.\n'
        'Measure the scale and review the current lab template and settings with lab staff before use.\n'
    ).encode()
