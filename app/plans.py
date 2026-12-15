"""Deterministic vector cut sheets and explicitly indexed assembly plans."""
from io import BytesIO
import math
import textwrap

from reportlab.pdfgen import canvas
from reportlab.pdfbase.pdfmetrics import stringWidth

from .model import manifest
from .pieces import contours

CUT_COLOR = (.12, .28, .23)


def level_ranges(levels):
    """Inclusive ranges keep even long stacks readable without omitting a level."""
    runs = []
    for z in levels:
        if runs and z == runs[-1][1]+1:
            runs[-1][1] = z
        else:
            runs.append([z, z])
    return ', '.join(str(a) if a == b else f'{a}-{b}' for a, b in runs)


def outline(c, rings, transform, clip=None):
    """Stroke only material boundaries. Poster joins must never become cut lines."""
    path=c.beginPath()
    for ring in rings:
        points=[transform(x,y) for x,y in ring]
        if clip is None:
            path.moveTo(*points[0])
            for p in points[1:]: path.lineTo(*p)
            path.close()
        else:
            x0,y0,x1,y1=clip
            for a,b in zip(points,points[1:]+points[:1]):
                ax,ay=a; bx,by=b
                if ax==bx and x0<=ax<=x1:
                    lo,hi=max(min(ay,by),y0),min(max(ay,by),y1)
                    if hi>lo: path.moveTo(ax,lo); path.lineTo(ax,hi)
                elif ay==by and y0<=ay<=y1:
                    lo,hi=max(min(ax,bx),x0),min(max(ax,bx),x1)
                    if hi>lo: path.moveTo(lo,ay); path.lineTo(hi,ay)
    c.setStrokeColorRGB(*CUT_COLOR)
    c.setLineWidth(.7)
    c.drawPath(path,stroke=1,fill=0)


def plans(doc, revision, *, laser=None):
    out = BytesIO()
    c = canvas.Canvas(out, pagesize=(612, 792), invariant=1, pageCompression=1)
    c.setTitle(f"{doc['name']} - revision {revision}")
    m = manifest(doc, revision)
    page = 0

    def bookmark(title):
        if laser is not None:
            key = f'page-{page+1}'
            c.bookmarkPage(key)
            c.addOutlineEntry(title, key)

    def header(kind, subtitle):
        nonlocal page
        page += 1
        c.setFillColorRGB(.15, .23, .21)
        c.setFont('Helvetica-Bold', 19)
        c.drawString(36, 753, 'CARDBOARD STUDIO')
        c.setFont('Helvetica-Bold', 12)
        c.drawString(36, 727, kind)
        c.setFont('Helvetica', 10)
        # A long project name wraps instead of colliding with page margins.
        for i, line in enumerate(textwrap.wrap(doc['name'], 80)):
            c.drawString(36, 708 - 12*i, line)
        c.setFont('Helvetica', 9)
        c.drawString(36, 674, f'Revision {revision} | {subtitle}')
        c.setStrokeColorRGB(.72, .74, .70)
        c.line(36, 661, 576, 661)
        c.setFont('Helvetica', 8)
        c.drawString(36, 24, f'Cardboard Studio | r{revision} | page {page}')
        c.drawRightString(576, 24, f"Grid {doc['tile_size_um']/1000:g} mm | cardboard {doc['thickness_um']/1000:g} mm")
        c.setFillColorRGB(.1, .1, .1)
        c.setStrokeColorRGB(.1, .1, .1)

    bookmark('Print check')
    header('PRINT CHECK', f"{m['total_pieces']} physical pieces | {m['total_cut_templates']} unique layer templates | {m['total_tiles']} builder cells")
    c.setFont('Helvetica-Bold',16);c.drawString(36,625,'Print at 100% / Actual Size')
    c.setFont('Helvetica',11)
    for i,line in enumerate([
        'Choose US Letter paper (8.5 x 11 inches). Disable Fit to Page.',
        'Cut-sheet drawing area: 8 x 10 inches, with margins for ordinary printers.',
        'Fabrication pages have compact labels; this page carries the print check.',
        'Measure this square: each side must be exactly 1 inch / 25.4 mm.',
        'If the square is wrong, fix the printer scale before cutting cardboard.',
    ]): c.drawString(36,594-i*24,line)
    c.setStrokeColorRGB(.1,.1,.1);c.setLineWidth(.7);c.rect(54,350,72,72)
    c.setFont('Helvetica-Bold',11);c.drawString(144,386,'1-inch calibration square (72 pt)')
    c.setFont('Helvetica',10)
    for i,line in enumerate([
        'Each connected outline is ONE cardboard piece. Do not cut builder grid lines.',
        'Cut the solid exterior and hole paths. Assembly diagrams are NOT TO SCALE.',
        'Identical layers share one template. Print the copy count shown on that sheet.',
        'Oversized designs use numbered 8 x 10-inch paper sections at full scale.',
        'For poster sections, align the matching corner guides and tape the paper first.',
        'Do not divide the physical cardboard piece at a paper join.',
    ]): c.drawString(36,290-i*24,line)
    if not m['total_tiles']: c.drawString(36,136,'EMPTY design: there are no cardboard pieces to cut.')
    c.showPage()

    if laser is not None:
        from .placement_guide import guide
        guide(c, header, bookmark, m, laser)

    side = doc['tile_size_um'] / 25400 * 72
    inventory=m['pieces']
    # One sheet pattern contains every piece on a layer in its original position.
    # Identical layers share the pattern, not their physical cardboard. Large
    # patterns use registered sections; every section gets the same copy count.
    jobs=[]
    for template in m['cut_templates']:
        x0,y0,x1,y1=template['bounds_cells']
        width,height=(x1-x0)*side,(y1-y0)*side
        cols,rows=math.ceil(width/576),math.ceil(height/720)
        for row in range(rows):
            for col in range(cols): jobs.append((template,col,row,cols,rows))
    bookmark('Cut templates')
    for sheet,job in enumerate(jobs or [None],1):
        if job:
            template,col,row,cols,rows=job
            x0,y0,x1,y1=template['bounds_cells']
            poster=cols*rows>1
            page += 1
            c.setFillColorRGB(.15,.23,.21);c.setFont('Helvetica-Bold',8)
            dimensions=f"{(x1-x0)*doc['tile_size_um']/1000:g} x {(y1-y0)*doc['tile_size_um']/1000:g} mm"
            title=f"CUT SHEET | Template {template['id']} | r{revision} | ACTUAL SIZE | {dimensions}"
            name=doc['name']
            while name and stringWidth(title+' | '+name,'Helvetica-Bold',8)>576:
                name=name[:-1]
            c.drawString(18,778,title+(' | '+name if name else ''))
            levels='Levels (Z): '+level_ranges(template['layers'])
            if stringWidth(levels,'Helvetica',8)>576:
                levels=f"Levels (Z): see Template {template['id']} assembly index ({template['copies']} levels)"
            c.setFont('Helvetica',8);c.drawString(18,766,levels)
            transform=lambda x,y:(18+(x-x0)*side-col*576,756-(y-y0)*side+row*720)
            for piece in inventory:
                if piece['layer']==template['representative_layer']:
                    outline(c,piece['contours'],transform,(18,36,594,756) if poster else None)
            c.setFillColorRGB(.1,.1,.1);c.setFont('Helvetica-Bold',8)
            copies=template['copies']; count=template['pieces_per_copy']
            note=f"Print {copies} {'copy' if copies==1 else 'copies'} | {count} {'piece' if count==1 else 'pieces'} per copy | Print at 100%, no fit-to-page | page {page}"
            c.drawString(18,22,note)
            if poster:
                c.setStrokeColorRGB(.55,.59,.56);c.setLineWidth(.35);c.setDash(2,2)
                for points in [((18,751),(18,756),(23,756)),((589,756),(594,756),(594,751)),
                               ((18,41),(18,36),(23,36)),((589,36),(594,36),(594,41))]:
                    guide=c.beginPath();guide.moveTo(*points[0]);guide.lineTo(*points[1]);guide.lineTo(*points[2]);c.drawPath(guide)
                c.setDash()
                note=f'POSTER: column {col+1}/{cols}, row {row+1}/{rows} (top to bottom) | 8 x 10 in sections | Print each section {copies} times'
                c.setFont('Helvetica',7);c.drawString(18,10,note)
        else:
            header('CUT SHEET','0 cut pieces | ACTUAL SIZE')
            c.setFont('Helvetica-Bold',14);c.drawString(36,610,'EMPTY - no pieces to cut')
        c.showPage()

    bookmark('Assembly order')
    header('ASSEMBLY OVERVIEW', f"{m['total_pieces']} cut pieces | {m['total_tiles']} builder cells | NOT TO SCALE")
    lines = [
        f"Footprint: {m['footprint_width_um']/1000:g} x {m['footprint_depth_um']/1000:g} mm",
        f"Occupied height: {m['bounding_height_um']/1000:g} mm; limit 304.8 mm",
        'Z is the layer index, starting at 0. Air gaps preserve their full physical height.',
        'Each edge-connected shape on a layer is one continuous cardboard piece.',
        'Grid cells are drawing units only. Cut the exterior and holes, not internal grid edges.',
        'Corner contact does not join pieces. Do not fill empty intermediate layers.',
        'Unsupported placements need human-provided fixtures, supports or connections.',
        'This tool does not guarantee physical stability. No supports are added to the model.',
        'No kerf, thickness compensation or printer shrinkage adjustment is applied.',
        'Assembly diagrams: NOT TO SCALE. Fabrication outlines: actual size.',
        'Identical layers share a cut template; print its stated number of copies.',
        f"Source SHA-256: {m['source_sha256'][:32]}",
        f"                 {m['source_sha256'][32:]}",
    ]
    if not doc['layers']:
        lines.append('EMPTY design - no assembly steps.')
    prev = -1
    for z, cells in doc['layers'].items():
        z = int(z)
        if z > prev+1:
            lines.append(f'AIR GAP: layers {prev+1} through {z-1} are empty ({(z-prev-1)*doc["thickness_um"]/1000:g} mm).')
        count=m['by_layer_pieces'][str(z)]
        lines.append(f'Layer {z}: {count} cut {"piece" if count==1 else "pieces"} ({len(cells)} builder cells); bottom {z*doc["thickness_um"]/1000:g} mm.')
        prev = z
    y = 637
    for line in lines:
        if y < 65:
            c.showPage()
            header('ASSEMBLY OVERVIEW', 'Layer inventory continued | NOT TO SCALE')
            y = 637
        c.setFont('Helvetica', 10)
        c.drawString(36, y, line)
        y -= 22
    c.showPage()
    for template in m['cut_templates']:
        indices=template['layers']
        pattern=doc['layers'][str(template['representative_layer'])]
        # Paginate the explicit Z index list for even synthetic ultra-thin layers.
        index_lines = textwrap.wrap(', '.join(map(str, indices)), 88)
        for start in range(0, len(index_lines), 4):
            header('ASSEMBLY', f"Template {template['id']} | {template['pieces_per_copy']} {'piece' if template['pieces_per_copy']==1 else 'pieces'} per layer | repeat quantity {len(indices)} | NOT TO SCALE")
            c.setFont('Helvetica-Bold', 10)
            c.drawString(36, 638, 'Layer indices (Z):')
            for i, line in enumerate(index_lines[start:start+4]):
                c.drawString(36, 622-14*i, line)
            scale = min(480/doc['width_cells'], 440/doc['depth_cells'])
            ox, oy = 54, 100
            c.setStrokeColorRGB(.8, .8, .77)
            c.setLineWidth(.3)
            for x in range(doc['width_cells']+1):
                c.line(ox+x*scale, oy, ox+x*scale, oy+doc['depth_cells']*scale)
            for y in range(doc['depth_cells']+1):
                c.line(ox, oy+y*scale, ox+doc['width_cells']*scale, oy+y*scale)
            c.setStrokeColorRGB(.2, .2, .18)
            c.setFillColorRGB(.78, .63, .41)
            rings=contours(pattern)
            transform=lambda x,y:(ox+x*scale,oy+(doc['depth_cells']-y)*scale)
            filled=c.beginPath()
            for ring in rings:
                filled.moveTo(*transform(*ring[0]))
                for p in ring[1:]: filled.lineTo(*transform(*p))
                filled.close()
            c.drawPath(filled,fill=1,stroke=0,fillMode=0)
            outline(c,rings,transform)
            c.setFillColorRGB(.1, .1, .1)
            c.setFont('Helvetica', 9)
            c.drawString(54, 76, 'Front / row 0 is at the top. X increases right; Y increases down.')
            c.drawString(54, 59, 'Maintain specified layer heights, including all empty gaps.')
            c.showPage()
    c.save()
    return out.getvalue()
