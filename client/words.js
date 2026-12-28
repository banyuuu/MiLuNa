// Teks MIKA melayang: kata muncul satu per satu, menumpuk per kalimat.
const box = document.getElementById("words");
let timers = [];
let fadeTimer = 0;
let currentLine = null;
const MAX_LINES = 3;
const MAX_SPANS_PER_LINE = 40;

export function clearWords() {
  timers.forEach(clearTimeout);
  clearTimeout(fadeTimer);
  timers = [];
  box.classList.remove("fade");
  box.replaceChildren();
  currentLine = null;
}

/** Dipanggil client saat respons baru dari MIKA dimulai → kata berikutnya masuk <p> baru. */
export function endLine() {
  currentLine = null;
}

export function showWords(text, duration) {
  clearWords();
  const list = text.split(/\s+/).filter(Boolean);
  const line = document.createElement("p");
  box.append(line);
  currentLine = line;
  const step = ((duration || list.length * 0.3) * 850) / Math.max(list.length, 1);
  list.forEach((word, i) => {
    const span = document.createElement("span");
    span.textContent = word;
    span.style.setProperty("--tilt", `${(Math.random() - 0.5) * 6}deg`);
    span.style.animationDelay = `${i * step}ms, ${i * 120}ms`;
    line.append(span);
  });
  holdWords(duration || list.length * 0.4);
}

/** Teks tetap tampil selama suara diputar, lalu minimal 12 detik lagi. */
export function holdWords(duration) {
  clearTimeout(fadeTimer);
  box.classList.remove("fade");
  const count = box.querySelectorAll("span").length;
  fadeTimer = setTimeout(() => {
    box.classList.add("fade");
    timers.push(setTimeout(clearWords, 1500));
  }, (duration + Math.max(12, count * 0.7)) * 1000);
}

// Satu kata muncul tiap dipanggil, seirama dengan suara.
// Kata dari respons yang sama masuk ke <p> yang sama.
// Respons baru = <p> baru; baris lama digeser keluar kalau > MAX_LINES.
export function addWord(word) {
  clearTimeout(fadeTimer);
  box.classList.remove("fade");

  if (!currentLine || !box.contains(currentLine)) {
    currentLine = document.createElement("p");
    box.appendChild(currentLine);
    // Geser keluar baris lama kalau sudah lebih dari MAX_LINES
    const visible = [...box.children].filter(c => !c.classList.contains("leaving"));
    while (visible.length > MAX_LINES) {
      const old = visible.shift();
      old.classList.add("leaving");
      setTimeout(() => old.remove(), 600);
    }
  }

  const span = document.createElement("span");
  span.textContent = word;
  span.style.setProperty("--tilt", `${(Math.random() - 0.5) * 6}deg`);
  currentLine.append(span);

  // Batasi panjang satu baris supaya tidak overflow tinggi
  const spans = currentLine.querySelectorAll("span");
  if (spans.length > MAX_SPANS_PER_LINE) spans[0].remove();

  box.scrollTop = box.scrollHeight;
}
