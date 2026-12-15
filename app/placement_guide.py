"""Illustrated, searchable placement list and matching sheet maps for WebOS."""
from reportlab.pdfbase.pdfmetrics import stringWidth

INK = (0, 0, 0)
GREEN = (.12, .30, .25)
MUTED = (.28, .36, .33)
FAINT = (.93, .95, .92)
RED = (1, 0, 0)
YELLOW = (1, 1, 0)


def shape_groups(manifest, job):
    """Only translated copies with identical holes AND score positions match."""
    sheets = {part['id']: (sheet['number'], part)
              for sheet in job['sheets'] for part in sheet['placements']}
    templates = {pid: template['id'] for template in manifest['cut_templates']
                 for pid in template['physical_piece_ids']}
    groups = {}
    for piece in manifest['pieces']:
        pid = piece['id']
        number, p = sheets[pid]
        def local(line):
            return tuple((x-p['x_um'], y-p['y_um']) for x, y in line)
        key = tuple(map(local, p['cuts'])), tuple(sorted(map(local, p['scores'])))
        groups.setdefault(key, []).append((p, templates[pid], number))
    return list(groups.values())


def artwork(c, part, scale, left, top, *, show_id):
    """Map upper-left sheet coordinates to PDF points. Never draw on cut templates."""
    def lines(paths, ink, weight, close=False):
        if not paths:
            return
        pen = c.beginPath()
        for line in paths:
            for i, (x, y) in enumerate(line):
                (pen.lineTo if i else pen.moveTo)(left+x*scale, top-y*scale)
            if close:
                pen.close()
        c.setStrokeColorRGB(*ink)
        c.setLineWidth(weight)
        c.drawPath(pen, stroke=1, fill=0)

    c.saveState()
    c.setLineJoin(1)
    weight = .55 if show_id else .9
    lines(part['cuts'], RED, weight, True)
    # A fine ochre backing keeps yellow readable on white paper.
    lines(part['scores'], (.60, .49, .13), weight*2.6)
    lines(part['scores'], YELLOW, weight*1.8)
    if show_id:
        lines(part['label']['paths'], INK, min(.30, scale*part['label']['height_um']/13))
    c.restoreState()


def guide(c, header, bookmark, manifest, job):
    groups = shape_groups(manifest, job)
    if not groups:
        return

    def text(x, y, value, size=10, *, bold=False, ink=INK, width=None):
        face = 'Helvetica-Bold' if bold else 'Helvetica'
        if width:
            size = min(size, width / max(.01, stringWidth(value, face, 1)))
        c.setFont(face, size)
        c.setFillColorRGB(*ink)
        c.drawString(x, y, value)

    def rule(y):
        c.setStrokeColorRGB(.78, .83, .80)
        c.setLineWidth(.55)
        c.line(36, y, 576, y)

    def band(y):
        c.setFillColorRGB(*FAINT)
        c.roundRect(36, y-20, 540, 23, 4, stroke=0, fill=1)

    def counted(n, noun):
        return f"{n} {noun}" + ("s" if n != 1 else "")

    def page():
        shapes = counted(len(groups), 'shape')
        pieces = counted(job['piece_count'], 'physical piece')
        header('ASSEMBLY  /  WHERE EACH PIECE GOES', f"{shapes}  |  {pieces}  |  NOT TO SCALE")
        text(36, 637, 'Each row is one copy. Match its ID to the sheet maps after this list.', 11, bold=True, ink=GREEN)
        text(36, 619, 'L3-P2 means layer 3, piece 2. Grid X, Y locates the upper-left corner of the piece bounds.', 10)
        text(36, 603, 'Start at (0, 0) in the upper left. Count right for X and down for Y. Stack from layer 0 upward.', 10)
        return 581

    bookmark('Placement list')
    y = page()
    for i, group in enumerate(groups, 1):
        total = len(group)
        start = 0
        while start < total:
            if y < 138:
                c.showPage()
                y = page()
            part = group[0][0]
            stop = min(total, start + int((y-104)//16))
            band(y)
            ident = f"Shape {i:02}" + ("  (continued)" if start else "")
            text(44, y-12, ident, 10, bold=True, ink=GREEN)
            qty = f"{total} {'copy' if total == 1 else 'copies'} total"
            text(165, y-12, qty, 10, bold=True, ink=GREEN)
            w, h = part['width_um'], part['height_um']
            text(283, y-12, f'{w/25400:.3f} x {h/25400:.3f} in', 9, ink=MUTED)
            text(443, y-12, counted(len(part['scores']), 'score line') if part['scores'] else 'No scores', 9, ink=MUTED)
            scale = min(94/w, 42/h)
            artwork(c, part, scale, 95-(part['x_um']+w/2)*scale,
                    y-50+(part['y_um']+h/2)*scale, show_id=False)
            columns = (165, 265, 333, 425, 518)
            for x, title in zip(columns, ('Piece ID', 'Layer', 'Grid X, Y', 'Template', 'Sheet')):
                text(x, y-36, title, 8.5, ink=MUTED, bold=True)
            row_y = y-53
            for p, template, sheet in group[start:stop]:
                x, v = p['origin_cells']
                data = (p['id'], str(p['layer']), f'{x}, {v}', template, str(sheet))
                for xx, value in zip(columns, data):
                    text(xx, row_y, value, 10, bold=xx == columns[0], width=92)
                row_y -= 16
            y = min(row_y+3, y-81)
            rule(y)
            y -= 12
            start = stop
    c.showPage()

    bookmark('Sheet maps')
    for sheet in job['sheets']:
        n = sheet['number']
        header(f"ASSEMBLY  /  SHEET MAP  {n} of {len(job['sheets'])}",
               f"{counted(len(sheet['placements']), 'piece')}  |  {job['bed']} inches  |  NOT TO SCALE")
        text(36, 633, 'Match the black IDs to the placement list. Keep the sheet in this orientation.', 11, bold=True, ink=GREEN)
        text(36, 612, 'Red outlines are cuts. Yellow lines are scores. Zoom in to read small labels.', 10)
        text(36, 593, 'AI includes black marks. Confirm the label layer with the lab before use.' if job['assembly_labels']
             else 'Labels appear in this PDF only. The AI sheet has no black marks.', 10)
        w, h = sheet['width_um'], sheet['height_um']
        scale = 540 / w
        c.setFillColorRGB(1, .995, .975)
        c.setStrokeColorRGB(.76, .80, .76)
        c.setLineWidth(.6)
        c.rect(36, 562-scale*h, 540, scale*h, stroke=1, fill=1)
        for part in sheet['placements']:
            artwork(c, part, scale, 36, 562, show_id=True)
        text(36, 120, 'Layer numbers start at 0. Piece numbers start at 1 on each layer.', 10, ink=MUTED)
        text(36, 102, 'A narrow piece may show the layer above the piece number. Both lines belong to one ID.', 10, ink=MUTED)
        text(36, 73, 'Use the separate actual-size templates for hand cutting.', 10, bold=True, ink=GREEN)
        c.showPage()
