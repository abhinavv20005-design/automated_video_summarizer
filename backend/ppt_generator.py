from pptx import Presentation
import os

def generate_ppt(text):
    output_dir = os.path.join(os.path.dirname(__file__), "outputs")
    os.makedirs(output_dir, exist_ok=True)

    ppt_path = os.path.join(output_dir, "summary.pptx")

    prs = Presentation()

    title_slide = prs.slides.add_slide(prs.slide_layouts[0])
    title_slide.shapes.title.text = "Automated Video Summary"
    title_slide.placeholders[1].text = "Generated using AI"

    lines = text.split("\n")

    for i in range(0, len(lines), 6):
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = f"Summary Part {i//6 + 1}"
        slide.placeholders[1].text = "\n".join(lines[i:i+6])

    prs.save(ppt_path)
    return ppt_path
