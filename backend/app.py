import os
import uuid
import time
import threading
import whisper
import nltk
import numpy as np
import torch
from collections import Counter
from queue import Queue

from flask import Flask, request, jsonify, send_from_directory, render_template
from fpdf import FPDF
from pptx import Presentation

from sentence_transformers import SentenceTransformer
from nltk.tokenize import sent_tokenize
from sklearn.cluster import AgglomerativeClustering

# OPTIONAL TRANSLATION (ONLY IF USER CHOOSES)
try:
    from transformers import MarianMTModel, MarianTokenizer
    TRANSLATION_ENABLED = True
except:
    TRANSLATION_ENABLED = False

nltk.download("punkt")

# ---------------- APP SETUP ----------------
app = Flask(__name__)

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOADS = os.path.join(BASE_DIR, "uploads")
OUTPUTS = os.path.join(BASE_DIR, "outputs")

os.makedirs(UPLOADS, exist_ok=True)
os.makedirs(OUTPUTS, exist_ok=True)

# ---------------- GPU SETUP ----------------
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
print("🔥 Using device:", DEVICE)

# ---------------- LOAD MODELS ----------------
whisper_model = whisper.load_model("small", device=DEVICE)
embedder = SentenceTransformer("all-MiniLM-L6-v2", device=DEVICE)

if TRANSLATION_ENABLED:
    translator_name = "Helsinki-NLP/opus-mt-mul-en"
    translator_tokenizer = MarianTokenizer.from_pretrained(translator_name)
    translator_model = MarianMTModel.from_pretrained(translator_name).to(DEVICE)

# ---------------- JOB STORE + QUEUE ----------------
jobs = {}
job_queue = Queue()

avg_processing_time = 0
completed_jobs = 0

# ---------------- HELPERS ----------------
def clean_text(text):
    return text.encode("latin-1", "ignore").decode("latin-1")

def translate_to_english(text):
    if not TRANSLATION_ENABLED:
        return text
    tokens = translator_tokenizer(
        text, return_tensors="pt", truncation=True, max_length=512
    ).to(DEVICE)
    translated = translator_model.generate(**tokens)
    return translator_tokenizer.decode(translated[0], skip_special_tokens=True)

def adaptive_window(duration, level):
    return {"short":120, "medium":60, "detailed":45}.get(level, 60)

def chunk_segments(segments, window):
    chunks, current = [], []
    start = segments[0]["start"]

    for seg in segments:
        if seg["start"] - start <= window:
            current.append(seg)
        else:
            if current and (current[-1]["end"] - current[0]["start"]) >= 8:
                chunks.append(current)
            current = [seg]
            start = seg["start"]

    if current:
        chunks.append(current)
    return chunks

def semantic_summarize_and_title(text, level):
    sentences = sent_tokenize(text)
    if len(sentences) <= 2:
        return sentences, " ".join(sentences[0].split()[:4]).title()

    embeddings = embedder.encode(sentences, batch_size=32, show_progress_bar=False)
    n_clusters = min({"short":2, "medium":3, "detailed":4}[level], len(sentences))

    clustering = AgglomerativeClustering(
        n_clusters=n_clusters,
        metric="cosine",
        linkage="average"
    )

    labels = clustering.fit_predict(embeddings)

    summary, title_terms = [], []
    for label in set(labels):
        idx = np.where(labels == label)[0]
        centroid = embeddings[idx].mean(axis=0)
        best = idx[np.argmax(np.dot(embeddings[idx], centroid))]
        summary.append(sentences[best])
        title_terms.extend(sentences[best].split())

    words = [w.lower() for w in title_terms if w.isalpha() and len(w) > 4]
    title = " ".join([w.capitalize() for w,_ in Counter(words).most_common(3)])
    return summary, title or "Topic Overview"

# ---------------- EXAM FORMATTER ----------------
def exam_oriented_format(sentences):
    blocks = {"definition": [], "key": [], "advantages": [], "applications": []}

    for s in sentences:
        l = s.lower()
        if any(w in l for w in ["is", "defined as", "refers to"]):
            blocks["definition"].append(s)
        elif any(w in l for w in ["advantage", "benefit", "efficient", "improve"]):
            blocks["advantages"].append(s)
        elif any(w in l for w in ["used", "application", "example", "such as"]):
            blocks["applications"].append(s)
        else:
            blocks["key"].append(s)

    out = ""
    if blocks["definition"]:
        out += "Definition:\n- " + "\n- ".join(blocks["definition"][:2]) + "\n\n"
    if blocks["key"]:
        out += "Key Points:\n- " + "\n- ".join(blocks["key"][:5]) + "\n\n"
    if blocks["advantages"]:
        out += "Advantages:\n- " + "\n- ".join(blocks["advantages"][:4]) + "\n\n"
    if blocks["applications"]:
        out += "Applications:\n- " + "\n- ".join(blocks["applications"][:4])

    return out.strip()

# ---------------- VIDEO PROCESSOR ----------------
def process_video(job_id, video_path, level, summary_language):
    global avg_processing_time, completed_jobs
    start_time = time.time()

    try:
        jobs[job_id]["status"] = "processing"
        jobs[job_id]["progress"] = 10

        result = whisper_model.transcribe(
            video_path,
            task="transcribe",
            fp16=(DEVICE == "cuda"),
            verbose=False
        )

        segments = result["segments"]
        duration = segments[-1]["end"]

        jobs[job_id]["progress"] = 30
        chunks = chunk_segments(segments, adaptive_window(duration, level))
        summaries = []

        for chunk in chunks:
            text = " ".join(s["text"] for s in chunk)
            sents, title = semantic_summarize_and_title(text, level)
            exam_text = exam_oriented_format(sents)

            if summary_language == "english":
                content = translate_to_english(exam_text)
            elif summary_language == "both":
                content = f"ORIGINAL:\n{exam_text}\n\nENGLISH:\n{translate_to_english(exam_text)}"
            else:
                content = exam_text

            summaries.append({"title": title, "content": content})

        jobs[job_id]["progress"] = 70

        # -------- PDF --------
        pdf_path = os.path.join(OUTPUTS, f"{job_id}.pdf")
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Arial", size=12)
        pdf.multi_cell(0, 10, "VIDEO SUMMARY\n\n")

        for s in summaries:
            pdf.set_font("Arial", "B", 12)
            pdf.multi_cell(0, 10, clean_text(s["title"]))
            pdf.set_font("Arial", size=11)
            pdf.multi_cell(0, 8, clean_text(s["content"]))

        pdf.output(pdf_path)

        # -------- PPT (NO OVERFLOW) --------
        ppt_path = os.path.join(OUTPUTS, f"{job_id}.pptx")
        prs = Presentation()

        MAX_BULLETS, MAX_WORDS = 4, 14

        def bullets(text):
            out = []
            for line in text.split("\n"):
                if line.startswith("-"):
                    out.append(" ".join(line[1:].split()[:MAX_WORDS]))
            return out

        for sec in summaries:
            bl = bullets(sec["content"])
            for i in range(0, len(bl), MAX_BULLETS):
                slide = prs.slides.add_slide(prs.slide_layouts[1])
                slide.shapes.title.text = sec["title"]
                tf = slide.placeholders[1].text_frame
                tf.clear()
                for b in bl[i:i+MAX_BULLETS]:
                    p = tf.add_paragraph()
                    p.text = b
                    p.level = 0

        prs.save(ppt_path)

        jobs[job_id].update({
            "status": "done",
            "progress": 100,
            "pdf": f"/download/{os.path.basename(pdf_path)}",
            "ppt": f"/download/{os.path.basename(ppt_path)}"
        })

        # -------- UPDATE AVG TIME --------
        duration = time.time() - start_time
        completed_jobs += 1
        avg_processing_time = (
            duration if completed_jobs == 1
            else ((avg_processing_time * (completed_jobs - 1)) + duration) / completed_jobs
        )

    except Exception as e:
        jobs[job_id] = {"status": "error", "message": str(e)}

# ---------------- QUEUE WORKER ----------------
def queue_worker():
    while True:
        job_id, video_path, level, summary_language = job_queue.get()
        process_video(job_id, video_path, level, summary_language)
        job_queue.task_done()

threading.Thread(target=queue_worker, daemon=True).start()

# ---------------- ROUTES ----------------
@app.route("/")
def dashboard():
    return render_template("dashboard.html")

@app.route("/upload", methods=["POST"])
def upload():
    video = request.files["video"]
    level = request.form.get("level", "medium")
    summary_language = request.form.get("summary_language", "same")

    job_id = str(uuid.uuid4())
    path = os.path.join(UPLOADS, f"{job_id}_{video.filename}")
    video.save(path)

    jobs[job_id] = {"status": "queued", "progress": 0}
    job_queue.put((job_id, path, level, summary_language))

    return jsonify({"job_id": job_id})

@app.route("/progress/<job_id>")
def progress(job_id):
    data = jobs.get(job_id, {"status": "unknown"})

    if data.get("status") == "queued":
        queue_list = list(job_queue.queue)
        for idx, item in enumerate(queue_list):
            if item[0] == job_id:
                data["queue_position"] = idx
                if avg_processing_time > 0:
                    data["estimated_wait_seconds"] = int(avg_processing_time * idx)
                break

    return jsonify(data)

@app.route("/download/<filename>")
def download(filename):
    return send_from_directory(OUTPUTS, filename, as_attachment=True)

# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(debug=True)