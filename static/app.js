const chatEl = document.getElementById("chat");
const fileEl = document.getElementById("file");
const parseBtn = document.getElementById("parse");
const downloadBtn = document.getElementById("download");
const statusEl = document.getElementById("status");
const previewCard = document.getElementById("preview-card");
const previewBody = document.querySelector("#preview tbody");
const countEl = document.getElementById("count");

let lastRows = [];

function setStatus(text, isError) {
  statusEl.textContent = text;
  statusEl.classList.toggle("error", !!isError);
}

fileEl.addEventListener("change", () => {
  const file = fileEl.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => { chatEl.value = reader.result; setStatus("File loaded: " + file.name); };
  reader.readAsText(file);
});

document.getElementById("load-sample").addEventListener("click", async () => {
  const res = await fetch("/sample");
  chatEl.value = await res.text();
  setStatus("Sample chat loaded — press Parse.");
});

parseBtn.addEventListener("click", async () => {
  const text = chatEl.value.trim();
  if (!text) { setStatus("Paste some chat text first.", true); return; }
  setStatus("Parsing…");
  const res = await fetch("/api/parse", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
  });
  const data = await res.json();
  if (!res.ok) { setStatus(data.error || "Parse failed.", true); return; }
  lastRows = data.rows;
  countEl.textContent = data.count;
  previewBody.innerHTML = "";
  for (const row of data.rows) {
    const tr = document.createElement("tr");
    for (const key of ["date", "time", "vendor", "category", "item", "quantity", "location", "status", "contact"]) {
      const td = document.createElement("td");
      td.textContent = row[key] || "";
      tr.appendChild(td);
    }
    previewBody.appendChild(tr);
  }
  previewCard.hidden = false;
  downloadBtn.disabled = data.count === 0;
  setStatus(data.count + " rows parsed.");
});

downloadBtn.addEventListener("click", async () => {
  const text = chatEl.value.trim();
  if (!text) return;
  const res = await fetch("/api/download", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
  });
  if (!res.ok) { setStatus("Download failed.", true); return; }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "logistics-sheet.xlsx";
  a.click();
  URL.revokeObjectURL(url);
  setStatus("Downloaded logistics-sheet.xlsx");
});
