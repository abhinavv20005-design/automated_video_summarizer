from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from pptx import Presentation
import os


# -----------------------------
# PDF EXPORT
# -----------------------------
def generate_pdf(data, output_path):
    pdf = SimpleDocTemplate(output_path, pagesize=A4)
    styles = getSampleStyleSheet()
    content = []

    content.append(Paragraph("<b>Automated Video Summary Report</b>", styles["Title"]))
    content.append(Spacer(1, 12))

    content.append(Paragraph(f"<b>Detected Language:</b> {data['language']}", styles["Normal"]))
    content.append(Spacer(1, 12))

    content.append(Paragraph("<b>Chapter-wise Summary</b>", styles["Heading2"]))
    for ch in data["chapters"]:
        content.append(Paragraph(
            f"{ch['chapter']} ({ch['start']} - {ch['end']})<br/>{ch['summary']}",
            styles["Normal"]
        ))
        content.append(Spacer(1, 8))

    content.append(Spacer(1, 12))
    content.append(Paragraph("<b>Important Keywords</b>", styles["Heading2"]))
    for kw in data["keywords"]:
        content.append(Paragraph(f"- {kw}", styles["Normal"]))

    content.append(Spacer(1, 12))
    content.append(Paragraph("<b>Timestamped Summary</b>", styles["Heading2"]))
    for ts in data["timestamped_summary"]:
        content.append(Paragraph(
            f"[{ts['start']} - {ts['end']}] {ts['summary']}",
            styles["Normal"]
        ))

    pdf.build(content)


# -----------------------------
# PPT EXPORT
# -----------------------------
def generate_ppt(data, output_path):
    prs = Presentation()

    # Title slide
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    slide.shapes.title.text = "Automated Video Summary"
    slide.placeholders[1].text = f"Language: {data['language']}"

    # Chapter slides
    for ch in data["chapters"]:
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = f"{ch['chapter']} ({ch['start']} - {ch['end']})"
        slide.placeholders[1].text = ch["summary"]

    # Keywords slide
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Important Keywords"
    slide.placeholders[1].text = "\n".join(data["keywords"])

    prs.save(output_path)