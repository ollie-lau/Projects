import json
import textwrap
from pathlib import Path


ROOT = Path(__file__).resolve().parent
HIKES_PATH = ROOT / "data" / "hikes.json"
TXT_OUTPUT = ROOT / "hike-route-prompts.txt"
PDF_OUTPUT = ROOT / "hike-route-prompts.pdf"

PAGE_WIDTH = 595
PAGE_HEIGHT = 842
LEFT_MARGIN = 45
TOP_MARGIN = 58
BOTTOM_MARGIN = 45
FONT_SIZE = 10
LINE_HEIGHT = 12
MAX_CHARS = 88


PROMPT_INTRO = (
    "Find the best route geometry you can for this Australian multi-day hike. "
    "Prioritise official park or trail sources first. If an official GPX, KML, "
    "GeoJSON, map guide, camp sequence, daily stage plan, route description, huts, "
    "beaches, passes, camps, or trailheads exist, use them. If exact downloadable "
    "geometry does not exist, reconstruct the route from the most authoritative "
    "sources you can find.\n\n"
    "Use this process:\n"
    "1. Identify the exact named start location and exact named finish location for the walk.\n"
    "2. Find the exact start and finish coordinates from official or highly authoritative sources whenever possible.\n"
    "3. Find intermediate waypoint-style coordinates or named locations along the walk in hiking order.\n"
    "4. Build the route by connecting those real points along the actual walking corridor.\n"
    "5. Prefer exact route anchors and official waypoint locations over broad visual approximation.\n\n"
    "Before returning the answer, do an internal quality check:\n"
    "- confirm the route truly starts at the named start location\n"
    "- confirm the route truly ends at the named finish location\n"
    "- confirm the line follows the intended coast, ridge, valley, or track corridor rather than a broad shortcut\n"
    "- if the route still looks like a rough corridor, refine it before answering\n\n"
    "Return JSON only in exactly this shape:\n\n"
    "{\n"
    '  "id": "same hike id",\n'
    '  "verified_start": "name of exact start place used",\n'
    '  "verified_finish": "name of exact finish place used",\n'
    '  "route_quality": "short description like Official GPX-derived or Estimated from official itinerary",\n'
    '  "route_source": "main source url",\n'
    '  "supporting_sources": ["url1", "url2"],\n'
    '  "route_notes": "1-2 sentence explanation of how the route was built",\n'
    '  "route": [[lat, lng], [lat, lng], [lat, lng]]\n'
    "}\n\n"
    "Rules:\n"
    "- The id must exactly match the hike id.\n"
    "- The route must be in hiking order from start to finish.\n"
    "- Aim for about one point every 500 m.\n"
    "- Start by locking the exact start and finish points before shaping the middle of the route.\n"
    "- The first route coordinate must be the verified start point, you need to get this point exactly on or you will have fucked up the entire route and i would be very disappointed and have to go back in a prompt you.\n"
    "- The last route coordinate must also be exactly on point or ill also kill you.\n"
    "- The route must pass through real named intermediate locations in the correct order whenever those are known.\n"
    "- In route_notes, explicitly state the exact named start used and the exact named finish used.\n"
    "- In route_notes, explicitly state the key intermediate named locations used to shape the route.\n"
    "- Prefer many smaller shape-following segments over a few broad diagonal segments.\n"
    "- Do not smooth over major bends, headlands, beaches, ridgelines, or obvious turns in the route.\n"
    "- Do not guess a broad corridor if the exact endpoints are known.\n"
    "- Use official waypoint-style coordinates if they exist.\n"
    "- Keep the route aligned to the actual walking corridor.\n"
    "- If exact endpoints are known but the returned first or last coordinate does not match them closely, revise the route before answering.\n"
    "- Do not return markdown.\n"
    "- Do not wrap the JSON in backticks.\n\n"
    "Here is the hike:\n"
)

HIKE_SPECIFIC_NOTES = {
    "light-to-light-walk": (
        "Extra accuracy notes for this hike:\n"
        "- The route should hug the visible coastline very closely rather than drifting inland.\n"
        "- Avoid broad smoothing through the middle of the walk; keep the line following the coastal corridor.\n"
        "- Do not create a loop or hook around the Green Cape end.\n"
        "- The southern end should finish cleanly at Green Cape without doubling back.\n"
        "- If you must estimate, prefer matching the visible coast shape over drawing a simplified arc.\n\n"
    ),
    "murramarang-south-coast-walk": (
        "Extra accuracy notes for this hike:\n"
        "- The start at Pretty Beach should be exact.\n"
        "- The finish at Maloneys Beach should be exact.\n"
        "- The route should stay on the visible coastal corridor rather than cutting inland.\n"
        "- Try to match the red reference line closely through Pebbly Beach, Depot Beach, South Durras, Oaky Beach, North Head, and Maloneys Beach.\n"
        "- Prefer following the beach and headland shape over drawing a simplified diagonal line.\n"
        "- If you must estimate, keep most intermediate points close to the visible coast alignment.\n\n"
    ),
    "tomaree-coastal-walk": (
        "Extra accuracy notes for this hike:\n"
        "- The start at Tomaree Head should be exact.\n"
        "- The finish at Birubi Point should be exact.\n"
        "- The route should stay on the visible coastal corridor rather than cutting across town or inland.\n"
        "- Try to match the coastal sequence through Zenith Beach, Box Beach, Fingal Beach, One Mile Beach, and Birubi Point.\n"
        "- Prefer following the beach and headland shape over drawing a simplified shortcut arc.\n"
        "- If exact start or finish points are known, the first and last coordinates must match them very closely.\n\n"
    )
}

PROMPT_OUTRO = "\n\ncan you insert it in my code for me on one line.\n"


def wrap_text_block(text):
    wrapped = []
    for paragraph in text.splitlines():
        if not paragraph:
            wrapped.append("")
            continue
        if paragraph.startswith("{") or paragraph.startswith("}") or paragraph.startswith("  ") or paragraph.startswith("- "):
            if len(paragraph) <= MAX_CHARS:
                wrapped.append(paragraph)
            else:
                indent = "  " if paragraph.startswith("  ") else ""
                wrapped.extend(
                    textwrap.wrap(
                        paragraph,
                        width=MAX_CHARS,
                        subsequent_indent=indent,
                        break_long_words=False,
                        break_on_hyphens=False,
                    )
                )
            continue
        wrapped.extend(
            textwrap.wrap(
                paragraph,
                width=MAX_CHARS,
                break_long_words=False,
                break_on_hyphens=False,
            )
        )
    return wrapped


def build_sections(hikes):
    sections = []
    for index, hike in enumerate(hikes, start=1):
        hike_json = json.dumps(hike, indent=2, ensure_ascii=True)
        extra_notes = HIKE_SPECIFIC_NOTES.get(hike["id"], "")
        body = f"Hike {index}: {hike['name']}\n\n{PROMPT_INTRO}{extra_notes}{hike_json}{PROMPT_OUTRO}"
        sections.append(body)
    return sections


def write_text_packet(sections):
    divider = "\n\n" + ("=" * 100) + "\n\n"
    TXT_OUTPUT.write_text(divider.join(sections), encoding="utf-8")


def pdf_escape(value):
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def paginate_lines(sections):
    all_lines = []
    for index, section in enumerate(sections):
        all_lines.extend(wrap_text_block(section))
        if index < len(sections) - 1:
            all_lines.extend(["", "-" * 88, ""])

    max_lines_per_page = int((PAGE_HEIGHT - TOP_MARGIN - BOTTOM_MARGIN) / LINE_HEIGHT)
    pages = []
    for start in range(0, len(all_lines), max_lines_per_page):
        pages.append(all_lines[start:start + max_lines_per_page])
    return pages


def build_pdf_stream(lines):
    stream_lines = [
        "BT",
        f"/F1 {FONT_SIZE} Tf",
        f"{LEFT_MARGIN} {PAGE_HEIGHT - TOP_MARGIN} Td",
        f"{LINE_HEIGHT} TL",
    ]
    first = True
    for line in lines:
        escaped = pdf_escape(line)
        if first:
            stream_lines.append(f"({escaped}) Tj")
            first = False
        else:
            stream_lines.append(f"T* ({escaped}) Tj")
    stream_lines.append("ET")
    return "\n".join(stream_lines).encode("latin-1", errors="replace")


def write_pdf_packet(sections):
    pages = paginate_lines(sections)

    objects = []
    object_numbers = {}

    def add_object(name, content):
        object_numbers[name] = len(objects) + 1
        objects.append(content)

    add_object("catalog", "<< /Type /Catalog /Pages 2 0 R >>")
    add_object("pages", None)
    add_object("font", "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    page_refs = []
    for page_index, page_lines in enumerate(pages, start=1):
        stream = build_pdf_stream(page_lines)
        content_name = f"content_{page_index}"
        page_name = f"page_{page_index}"
        add_object(content_name, f"<< /Length {len(stream)} >>\nstream\n".encode("latin-1") + stream + b"\nendstream")
        content_ref = object_numbers[content_name]
        add_object(
            page_name,
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_WIDTH} {PAGE_HEIGHT}] "
                f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_ref} 0 R >>"
            ),
        )
        page_refs.append(f"{object_numbers[page_name]} 0 R")

    objects[1] = f"<< /Type /Pages /Count {len(page_refs)} /Kids [{' '.join(page_refs)}] >>"

    pdf = bytearray()
    pdf.extend(b"%PDF-1.4\n")
    offsets = [0]
    for number, content in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{number} 0 obj\n".encode("latin-1"))
        if isinstance(content, bytes):
            pdf.extend(content)
            pdf.extend(b"\n")
        else:
            pdf.extend(content.encode("latin-1"))
            pdf.extend(b"\n")
        pdf.extend(b"endobj\n")

    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode("latin-1"))
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("latin-1"))
    pdf.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root {object_numbers['catalog']} 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("latin-1")
    )
    PDF_OUTPUT.write_bytes(pdf)


def main():
    hikes = json.loads(HIKES_PATH.read_text(encoding="utf-8"))
    sections = build_sections(hikes)
    write_text_packet(sections)
    write_pdf_packet(sections)
    print(f"Wrote {TXT_OUTPUT}")
    print(f"Wrote {PDF_OUTPUT}")


if __name__ == "__main__":
    main()
