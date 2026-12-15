//! Encode one authorized, arranged sheet. Neither paths nor filenames come
//! from a network client. All coordinates stay in micrometres until here.
use kurbo::BezPath;
use serde::Deserialize;
use std::io::{self, Read, Write};
use vectorcraft_color::{Color, Paint};
use vectorcraft_doc::{Appearance, AppearanceItem, Document, Node};
use vectorcraft_eps::{AiEditingOptions, ai_private_data};
use vectorcraft_geom::PathData;
use vectorcraft_pdf::{PdfOptions, export_with_report};

const MARGIN: u32 = 3175;
const POINTS_PER_UM: f64 = 72.0 / 25400.0;
const EPOCH: i64 = 1767225600; // No workstation clock in the file.

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Sheet {
    width_um: u32,
    height_um: u32,
    placements: Vec<Piece>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Piece {
    id: String,
    cuts: Vec<Vec<[u32; 2]>>,
    scores: Vec<Vec<[u32; 2]>>,
}

fn pt(value: u32) -> f64 {
    f64::from(value) * POINTS_PER_UM
}

// VectorCraft rounds PostScript operands to four decimal places. That is
// insufficient for a 1 µm hairline (0.002834645669... points). Retain its AI
// program, version metadata and PDF serializer. Change only the width operand
// on the path stroke lines in this restricted, text-free drawing dialect.
fn hairlines(private: &mut vectorcraft_pdf::PrivateData) -> Result<(), String> {
    use ruzstd::encoding::{CompressionLevel, compress_to_vec};
    const MARKER: &[u8] = b"%AI24_ZStandard_Data";
    let encoded = private
        .data
        .strip_prefix(MARKER)
        .ok_or("Unsupported AI encoding")?;
    let mut program = String::new();
    ruzstd::decoding::StreamingDecoder::new(encoded)
        .map_err(|e| e.to_string())?
        .read_to_string(&mut program)
        .map_err(|e| e.to_string())?;
    let precise = program.replace("\r\n0.0028 w ", &format!("\r\n{POINTS_PER_UM:.15} w "));
    private.data = MARKER.to_vec();
    private.data.extend(compress_to_vec(
        precise.as_bytes(),
        CompressionLevel::Fastest,
    ));
    Ok(())
}

fn encode(sheet: Sheet) -> Result<Vec<u8>, String> {
    let (width, height) = (sheet.width_um, sheet.height_um);
    if !matches!((width, height), (914400, 609600) | (1219200, 914400))
        || sheet.placements.is_empty()
    {
        return Err("Expected a KSU sheet with pieces".into());
    }
    let mut doc = Document::new(pt(width), pt(height));
    doc.layers.clear();
    let cut = doc.add_layer(Some("Laser Cut"));
    let score = doc.add_layer(Some("Laser Score"));
    let mut paths = 0;
    for piece in sheet.placements {
        if piece.cuts.is_empty() {
            return Err("Missing piece outline".into());
        }
        for (layer, closed, color, lines) in [
            (cut, true, Color::rgb(1.0, 0.0, 0.0), piece.cuts),
            (score, false, Color::rgb(1.0, 1.0, 0.0), piece.scores),
        ] {
            for (i, points) in lines.iter().enumerate() {
                if (closed && points.len() < 4) || (!closed && points.len() != 2) {
                    return Err("Invalid path".into());
                }
                let mut bez = BezPath::new();
                for (j, &[x, y]) in points.iter().enumerate() {
                    if !(MARGIN..=width - MARGIN).contains(&x)
                        || !(MARGIN..=height - MARGIN).contains(&y)
                    {
                        return Err("Outside the sheet margin".into());
                    }
                    if j == 0 {
                        bez.move_to((pt(x), pt(y)));
                    } else {
                        bez.line_to((pt(x), pt(y)));
                    }
                }
                if closed {
                    bez.close_path();
                }
                let path = PathData::from_bezpath(&bez);
                let mut node = Node::path(
                    doc.alloc_id(),
                    path,
                    Appearance::basic(Paint::None, Paint::solid(color), pt(1)),
                );
                // An object name identifies its piece without marking the sheet.
                node.name = Some(format!("{} {}", piece.id, i + 1));
                doc.insert(Some(layer), usize::MAX, node)
                    .map_err(|e| e.to_string())?;
                paths += 1;
            }
        }
    }
    let editing = AiEditingOptions {
        title: "Cardboard Studio".to_owned(),
        created: Some(EPOCH),
    };
    let (mut private, lost) = ai_private_data(&doc, &editing)?;
    if !lost.is_empty() {
        return Err(format!("Incomplete editing data: {lost:?}"));
    }
    hairlines(&mut private)?;
    // Refuse an export if the editing copy has been silently flattened.
    let (check, _) = vectorcraft_eps::ai_alone(&private.data)?;
    if check.layers.len() != 2
        || check
            .layers
            .iter()
            .map(|l| l.children().map_or(0, Vec::len))
            .sum::<usize>()
            != paths
    {
        return Err("Edited path count changed".into());
    }
    for layer in &check.layers {
        for node in layer.children().ok_or("Missing layer")? {
            match node.appearance.items.as_slice() {
                [AppearanceItem::Stroke(stroke)] if (stroke.width - POINTS_PER_UM).abs() < 1e-9 => {
                }
                _ => return Err("Stroke changed in Illustrator editing data".into()),
            }
        }
    }
    let pdf = export_with_report(
        &doc,
        &PdfOptions {
            title: Some(editing.title),
            private_data: Some(private),
            created: Some(EPOCH),
            modified: Some(EPOCH),
            ..PdfOptions::default()
        },
    )
    .map_err(|e| e.to_string())?;
    if !pdf.warnings.is_empty() {
        return Err(format!("Incomplete print data: {:?}", pdf.warnings));
    }
    Ok(pdf.bytes)
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut input = Vec::new();
    io::stdin()
        .take(32 * 1024 * 1024 + 1)
        .read_to_end(&mut input)?;
    if input.len() > 32 * 1024 * 1024 {
        return Err("Sheet exceeds 32 MiB".into());
    }
    let bytes = encode(serde_json::from_slice(&input)?)?;
    io::stdout().write_all(&bytes)?;
    Ok(())
}
