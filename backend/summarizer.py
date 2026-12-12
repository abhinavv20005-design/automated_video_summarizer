import whisper
import ffmpeg
import os
from transformers import pipeline
from sklearn.cluster import KMeans
from sentence_transformers import SentenceTransformer
from keybert import KeyBERT


# -----------------------------
# Helper: seconds → MM:SS
# -----------------------------
def format_time(seconds):
    mins = int(seconds // 60)
    secs = int(seconds % 60)
    return f"{mins:02d}:{secs:02d}"


# -----------------------------
# Extract audio
# -----------------------------
def extract_audio(video_path):
    audio_path = "audio.wav"
    (
        ffmpeg
        .input(video_path)
        .output(audio_path, ac=1, ar=16000)
        .run(overwrite_output=True)
    )
    return audio_path


# -----------------------------
# Multilingual Speech → Text
# -----------------------------
def speech_to_text(audio_path, translate=False):
    model = whisper.load_model("base")

    result = model.transcribe(
        audio_path,
        task="translate" if translate else "transcribe"
    )

    segments = []
    transcript = ""

    for seg in result["segments"]:
        segments.append({
            "start": seg["start"],
            "end": seg["end"],
            "text": seg["text"]
        })
        transcript += seg["text"] + " "

    return transcript.strip(), segments, result.get("language", "unknown")


# -----------------------------
# Timestamped summary
# -----------------------------
def summarize_with_timestamps(segments):
    summarizer = pipeline("summarization", model="facebook/bart-large-cnn")
    results = []

    for seg in segments:
        if len(seg["text"]) < 40:
            continue

        summary = summarizer(
            seg["text"],
            max_length=60,
            min_length=20,
            do_sample=False
        )[0]["summary_text"]

        results.append({
            "start": format_time(seg["start"]),
            "end": format_time(seg["end"]),
            "summary": summary
        })

    return results


# -----------------------------
# Chapter-wise summary (1A)
# -----------------------------
def chapter_wise_summary(segments, num_chapters=3):
    texts = [s["text"] for s in segments if len(s["text"]) > 40]
    times = [(s["start"], s["end"]) for s in segments if len(s["text"]) > 40]

    if len(texts) < num_chapters:
        return []

    embedder = SentenceTransformer("all-MiniLM-L6-v2")
    embeddings = embedder.encode(texts)

    kmeans = KMeans(n_clusters=num_chapters, random_state=42)
    labels = kmeans.fit_predict(embeddings)

    chapters = {}
    for i, label in enumerate(labels):
        if label not in chapters:
            chapters[label] = {
                "texts": [],
                "start": times[i][0],
                "end": times[i][1]
            }
        chapters[label]["texts"].append(texts[i])
        chapters[label]["end"] = times[i][1]

    summarizer = pipeline("summarization", model="facebook/bart-large-cnn")
    chapter_output = []

    for idx, ch in chapters.items():
        combined = " ".join(ch["texts"][:5])
        summary = summarizer(
            combined,
            max_length=120,
            min_length=40,
            do_sample=False
        )[0]["summary_text"]

        chapter_output.append({
            "chapter": f"Chapter {idx + 1}",
            "start": format_time(ch["start"]),
            "end": format_time(ch["end"]),
            "summary": summary
        })

    return chapter_output


# -----------------------------
# Keyword extraction (2B)
# -----------------------------
def extract_keywords(text, top_n=10):
    kw_model = KeyBERT()
    keywords = kw_model.extract_keywords(
        text,
        keyphrase_ngram_range=(1, 2),
        stop_words="english",
        top_n=top_n
    )
    return [kw[0] for kw in keywords]


# -----------------------------
# Highlight video
# -----------------------------
def create_highlight(video_path, timestamped_summary):
    clips = []

    for i, item in enumerate(timestamped_summary[:6]):
        sm, ss = map(int, item["start"].split(":"))
        em, es = map(int, item["end"].split(":"))

        start = sm * 60 + ss
        end = em * 60 + es

        clip = f"clip_{i}.mp4"
        (
            ffmpeg
            .input(video_path, ss=start, to=end)
            .output(clip, c="copy")
            .run(overwrite_output=True)
        )
        clips.append(clip)

    with open("clips.txt", "w") as f:
        for clip in clips:
            f.write(f"file '{clip}'\n")

    output = os.path.join("uploads", "highlight.mp4")
    (
        ffmpeg
        .input("clips.txt", format="concat", safe=0)
        .output(output, c="copy")
        .run(overwrite_output=True)
    )

    for c in clips:
        os.remove(c)
    os.remove("clips.txt")

    return "highlight.mp4"


# -----------------------------
# MAIN PIPELINE
# -----------------------------
def process_video(video_path):
    audio = extract_audio(video_path)

    transcript, segments, language = speech_to_text(audio)

    timestamped_summary = summarize_with_timestamps(segments)
    chapters = chapter_wise_summary(segments)
    keywords = extract_keywords(transcript)
    highlight = create_highlight(video_path, timestamped_summary)

    os.remove(audio)

    return transcript, timestamped_summary, chapters, keywords, highlight, language