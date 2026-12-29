"""Memori per karakter: data/<nama>/memory.json (riwayat) dan long-term-memory.md."""
import json, re, shutil
from .config import CFG, ROOT, characters, use

def folder():
    d = ROOT / "data" / CFG["id"]
    d.mkdir(parents=True, exist_ok=True)
    # pindahkan file versi lama sekali saja
    old = [(ROOT / "data" / f"{CFG['id']}.json", d / "memory.json")]
    if CFG["id"] == "mika":
        old.append((ROOT / "data/long_term_memory.md", d / "long-term-memory.md"))
    for a, b in old:
        if a.exists() and not b.exists():
            shutil.move(a, b)
    return d

def history():
    f = folder() / "memory.json"
    return json.loads(f.read_text()) if f.exists() else []

def dedupe(text):
    """Buang kalimat yang diulang, supaya model tidak belajar mengulang."""
    seen = dict.fromkeys(s.strip() for s in re.split(r"(?<=[.!?…])\s*", text) if s.strip())
    return " ".join(seen)

def remember(user, bot):
    bot = dedupe(bot)
    if user or bot:
        h = history() + [{"user": user, "bot": bot}]
        turns = CFG["memory"]["max_turns"]
        (folder() / "memory.json").write_text(json.dumps(h[-turns:], ensure_ascii=False, indent=1))

def long_term():
    f = folder() / "long-term-memory.md"
    f.touch()
    return f.read_text()

def _text(desc):
    return {"type": "string", "description": desc}

TOOLS = [
    {"name": "ingat", "description": "Simpan fakta awet tentang user ke ingatan jangka panjang: saat diminta mengingat, atau user menyebut hal penting (nama, kesukaan, rencana).",
     "parameters": {"type": "object", "properties": {"fakta": _text("satu kalimat")}, "required": ["fakta"]}},
    {"name": "ubah_ingatan", "description": "Ganti atau hapus isi ingatan jangka panjang. Panggil baca_ingatan dulu.",
     "parameters": {"type": "object", "properties": {"lama": _text("teks persis yang ada"), "baru": _text("penggantinya, kosong = hapus")}, "required": ["lama", "baru"]}},
    {"name": "baca_ingatan", "description": "Baca ingatan jangka panjang versi terbaru (user bisa mengeditnya kapan saja).",
     "parameters": {"type": "object", "properties": {}}},
]
NAMES = {t["name"] for t in TOOLS}

def run_tool(name, args):
    text = long_term()
    f = folder() / "long-term-memory.md"
    if name == "ingat" and args.get("fakta"):
        f.write_text(text.rstrip("\n") + ("\n" if text else "") + f"- {args['fakta']}\n")
    elif name == "ubah_ingatan":
        lama = args.get("lama", "")
        if not lama or lama not in text:
            return {"ok": False, "isi": text}
        f.write_text(text.replace(lama, args.get("baru", ""), 1))
    elif name != "baca_ingatan":
        return {"ok": False}
    if name != "baca_ingatan":
        print(f"[{CFG['id']}] ingatan diperbarui: {name} {args}")
    return {"ok": True, "isi": long_term()}

def prompt():
    past = "\n".join(f"User: {t['user']}\nKamu: {dedupe(t['bot'])}" for t in history())
    out = ("\nKamu bisa menyimpan dan mengubah ingatan jangka panjang lewat tool. Jangan bilang sudah diingat tanpa memanggil tool. "
           "Setelah memakai tool, jangan ulangi kalimat yang sudah kamu ucapkan. Jangan simpan password atau API key.\nIngatan jangka panjangmu:\n" + (long_term().strip() or "(masih kosong)"))
    return out + ("\nObrolan sebelumnya:\n" + past if past else "")

def setup():
    """Siapkan folder dan file memori semua karakter saat server start."""
    for cid in characters():
        use(cid)
        long_term()  # folder() di dalamnya sekalian memindahkan file lama
        f = folder() / "memory.json"
        if not f.exists():
            f.write_text("[]")
