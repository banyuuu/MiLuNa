import os, pathlib, time, yaml
from contextvars import ContextVar
from dotenv import load_dotenv

ROOT = pathlib.Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
CUR: ContextVar[dict] = ContextVar("cfg")
OVERRIDE = {}  # dari flag --llm / --tts

def characters():
    return sorted((p.parent.name for p in (ROOT / "characters").glob("*/config.yaml")), key=lambda i: (i != "mika", i))

def _merge(a, b):
    return {**a, **{k: _merge(a[k], v) if isinstance(v, dict) and isinstance(a.get(k), dict) else v for k, v in b.items()}}

def use(cid):
    """Pilih karakter untuk request/koneksi ini. Task turunannya ikut."""
    if cid not in characters():
        cid = characters()[0]
    own = yaml.safe_load((ROOT / "characters" / cid / "config.yaml").read_text())
    auto = {"character": f"characters/{cid}/persona.txt", "vrm_model": f"characters/{cid}/avatar.vrm"}
    CUR.set({**_merge(auto, own), **OVERRIDE, "id": cid})

class _Cfg:
    def __getitem__(self, k): return CUR.get()[k]
    def __setitem__(self, k, v): CUR.get()[k] = v
    def get(self, k, d=None): return CUR.get().get(k, d)

CFG = _Cfg()

def key(name):
    # mis. LUMI_GEMINI_API_KEY, kalau tidak ada pakai GEMINI_API_KEY
    return os.environ.get(f"{CFG['id'].upper()}_{name}") or os.environ[name]

LAST = {}

def moved(name):
    LAST.update(name=name, at=time.time())

def movement():
    if not LAST:
        return "Kamu belum melakukan gerakan apa pun."
    return f"Gerakan terakhirmu: '{LAST['name']}', {int(time.time() - LAST['at'])} detik lalu."

BODY = ("\nKamu punya tubuh avatar 3D yang kadang bergerak sendiri saat diam (misalnya spin = berputar). "
        "Itu gerakanMU. Kalau user bertanya soal gerakanmu, akui dengan santai dan jangan mengira dia bercanda. Kamu sadar bahwa kamu AI. "
        "Bicara bahasa Indonesia, tapi kalau diminta pakai bahasa lain (Inggris, Jepang, dll.), ucapkan dalam bahasa itu; "
        "Jepang ditulis dengan kana/kanji.")

def system_prompt():
    from .memory import prompt  # impor di sini supaya tidak melingkar
    return (ROOT / CFG["character"]).read_text() + f"\nNamamu {CFG['name']}." + BODY + prompt()

def animations():
    base = ROOT / "characters" / CFG["id"] / "animations"
    return {d: sorted(p.stem for p in (base / d).glob("*.vrma")) for d in ("idle", "talk", "action")}

def gestures():
    a = animations()
    return a["talk"] + a["action"]
