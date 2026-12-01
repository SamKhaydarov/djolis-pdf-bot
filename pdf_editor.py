import re
from datetime import datetime
import fitz

DATE_PATTERN = re.compile(r"\b\d{2}\.\d{2}\.\d{4}\b")
INVOICE_FONT = "tibo"  # Times-Bold
DATE_FONT = "tiro"     # Times-Roman


def int_color_to_rgb(color_int: int) -> tuple[float, float, float]:
    """PyMuPDF span['color'] (0xRRGGBB) ni (0..1, 0..1, 0..1) RGB ga o'tkazadi."""
    r = ((color_int >> 16) & 255) / 255.0
    g = ((color_int >> 8) & 255) / 255.0
    b = (color_int & 255) / 255.0
    return (r, g, b)


def find_span_style(page: fitz.Page, target_rect: fitz.Rect) -> tuple[float, tuple[float, float, float]]:
    """Berilgan rect ga mos keluvchi matnning shrift o'lchami va rangini topadi."""
    data = page.get_text("dict")
    best_size = max(8.0, target_rect.height * 0.85)
    best_color = (0.0, 0.0, 0.0)
    best_area = 0.0

    for block in data.get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                span_rect = fitz.Rect(span["bbox"])
                inter = span_rect & target_rect
                if not inter.is_empty and inter.get_area() > best_area:
                    best_area = inter.get_area()
                    best_size = float(span.get("size", best_size))
                    best_color = int_color_to_rgb(int(span.get("color", 0)))

    return best_size, best_color


def edit_invoice_pdf(input_pdf: str, output_pdf: str) -> int:
    """
    PDF ni tahrirlaydi va nechta element o'zgartirilganini qaytaradi:
    - "CONSIGNMENT FORM" -> sahifa markazida "INVOICE" (Times-Bold)
    - Sana (DD.MM.YYYY) -> o'ngga tekislangan bugungi sana (Times-Roman)
    """
    doc = fitz.open(input_pdf)
    today_str = datetime.now().strftime("%d.%m.%Y")
    total_changes = 0

    for page in doc:
        page_width = page.rect.width
        items: list[tuple[fitz.Rect, str, float, tuple[float, float, float], str, str]] = []

        # 1. "CONSIGNMENT FORM" -> "INVOICE" (Times-Bold, sahifa o'rtasiga)
        for rect in page.search_for("CONSIGNMENT FORM"):
            font_size, color = find_span_style(page, rect)
            items.append((rect, "INVOICE", font_size, color, INVOICE_FONT, "center"))

        # 2. Sana (DD.MM.YYYY) -> bugungi sana (Times-Roman, o'ng tomonga tekislab)
        page_text = page.get_text("text")
        for match in DATE_PATTERN.finditer(page_text):
            date_str = match.group(0)
            for rect in page.search_for(date_str):
                font_size, color = find_span_style(page, rect)
                items.append((rect, today_str, font_size, color, DATE_FONT, "right"))

        # 3. Eski matnlarni oq fon qo'ymasdan o'chirish
        for rect, _, _, _, _, _ in items:
            page.add_redact_annot(rect, fill=None)

        if items:
            page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE)

        # 4. Yangi matnlarni joylashtirish
        for rect, new_text, font_size, color, fontname, mode in items:
            baseline_y = rect.y1 - rect.height * 0.20
            text_w = fitz.get_text_length(new_text, fontname=fontname, fontsize=font_size)

            if mode == "center":
                x_pos = (page_width - text_w) / 2.0
            elif mode == "right":
                x_pos = min(rect.x0, rect.x1 - text_w)
            else:
                x_pos = rect.x0

            page.insert_text(
                fitz.Point(x_pos, baseline_y),
                new_text,
                fontsize=font_size,
                fontname=fontname,
                color=color,
            )

        total_changes += len(items)

    doc.save(output_pdf, garbage=4, deflate=True)
    doc.close()
    return total_changes