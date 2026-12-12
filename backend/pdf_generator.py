from reportlab.pdfgen import canvas
import os

def generate_pdf(text):
    output_dir = os.path.join(os.path.dirname(__file__), "outputs")
    os.makedirs(output_dir, exist_ok=True)

    pdf_path = os.path.join(output_dir, "summary.pdf")

    c = canvas.Canvas(pdf_path)
    width, height = c._pagesize

    y = height - 40
    c.setFont("Helvetica", 11)

    for line in text.split("\n"):
        c.drawString(40, y, line[:110])
        y -= 14
        if y < 40:
            c.showPage()
            c.setFont("Helvetica", 11)
            y = height - 40

    c.save()
    return pdf_path
