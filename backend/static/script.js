// Theme toggle
const themeToggle = document.getElementById("themeToggle");

if (localStorage.getItem("theme") === "light") {
  document.body.classList.add("light");
  themeToggle.textContent = "☀️";
}

themeToggle.onclick = () => {
  document.body.classList.toggle("light");
  const isLight = document.body.classList.contains("light");
  localStorage.setItem("theme", isLight ? "light" : "dark");
  themeToggle.textContent = isLight ? "☀️" : "🌙";
};

// Elements
const videoInput = document.getElementById("videoInput");
const startBtn = document.getElementById("startBtn");
const level = document.getElementById("level");
const language = document.getElementById("language");

const progressBox = document.getElementById("progressBox");
const progressBar = document.getElementById("progressBar");
const statusText = document.getElementById("statusText");

const results = document.getElementById("results");
const videoLink = document.getElementById("videoLink");
const pdfLink = document.getElementById("pdfLink");
const pptLink = document.getElementById("pptLink");

// Upload + progress
startBtn.onclick = () => {
  if (!videoInput.files.length) {
    alert("Please select a video file");
    return;
  }

  const data = new FormData();
  data.append("video", videoInput.files[0]);
  data.append("level", level.value);
  data.append("summary_language", language.value);

  progressBox.style.display = "block";
  results.style.display = "none";
  progressBar.style.width = "0%";
  statusText.innerText = "Uploading…";

  fetch("/upload", { method: "POST", body: data })
    .then(res => res.json())
    .then(res => poll(res.job_id));
};

function poll(jobId) {
  fetch(`/progress/${jobId}`)
    .then(res => res.json())
    .then(data => {
      progressBar.style.width = (data.progress || 0) + "%";
      statusText.innerText = `Processing… ${data.progress || 0}%`;

      if (data.status === "done") {
        videoLink.href = data.video;
        pdfLink.href = data.pdf;
        pptLink.href = data.ppt;
        results.style.display = "block";
        statusText.innerText = "Completed";
      } else {
        setTimeout(() => poll(jobId), 1500);
      }
    });
}