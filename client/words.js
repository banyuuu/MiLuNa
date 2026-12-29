// Subtitle maksimal 2 baris; teks lama rontok per kata saat teks baru datang.
const box = document.getElementById("words");
let line = null;

function retire(p) {
  if (!p) return;
  p.classList.add("out");
  [...p.children].forEach((s, i) => { s.style.animationDelay = `${i * 45}ms`; });
  setTimeout(() => p.remove(), 500 + p.children.length * 45);
}
export function endLine() { retire(line); line = null; }
export function clearWords() { box.replaceChildren(); line = null; }

export function addWord(word) {
  line ||= box.appendChild(document.createElement("p"));
  const span = document.createElement("span");
  span.textContent = word;
  span.style.setProperty("--tilt", `${(Math.random() - 0.5) * 6}deg`);
  line.append(span, " ");
  const rows = new Set([...line.children].map(s => s.offsetTop));
  if (rows.size > 2) { span.remove(); endLine(); addWord(word); }
}
