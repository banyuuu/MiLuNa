import time
import aiohttp
from .config import CFG, key

def request(text):
    """Alamat, header, dan isi permintaan sesuai layanan suara karakter ini."""
    if CFG["tts"] == "fish":
        body = {"text": text, "format": "pcm", "sample_rate": 24000}
        if not CFG["fish"]["model"].endswith("-free"):
            body["latency"] = "low"
        if CFG["fish"]["voice_id"]:
            body["reference_id"] = CFG["fish"]["voice_id"]
        head = {"Authorization": f"Bearer {key('FISH_API_KEY')}", "model": CFG["fish"]["model"]}
        return "https://api.fish.audio/v1/tts", head, body
    if CFG["tts"] != "cartesia":
        raise RuntimeError("Mode Groq butuh 'tts: fish' atau 'tts: cartesia' di config karakter.")
    conf = CFG["cartesia"]
    if not conf["voice_id"]:
        raise RuntimeError("Isi cartesia: voice_id di config karakter.")
    japanese = any("\u3040" <= ch <= "\u30ff" for ch in text)
    body = {"model_id": conf["model"], "transcript": text, "voice": {"id": conf["voice_id"]},
            "language": "ja" if japanese else "id",
            "output_format": {"container": "raw", "encoding": "pcm_s16le", "sample_rate": 24000}}
    head = {"Authorization": f"Bearer {key('CARTESIA_API_KEY')}", "Cartesia-Version": "2026-08-14"}
    return "https://api.cartesia.ai/tts/bytes", head, body

async def send_speech(ws, text):
    """Alirkan suara ke browser per potongan supaya cepat mulai."""
    start, name = time.time(), CFG["tts"]
    url, head, body = request(text)
    async with aiohttp.ClientSession() as h, h.post(url, json=body, headers=head) as r:
        if r.status != 200:
            raise RuntimeError(f"{name} {r.status}: {await r.text()}")
        buf, first = b"", True
        async for chunk in r.content.iter_any():
            buf += chunk
            if len(buf) >= 9600:
                if first:
                    print(f"[waktu] {name} suara pertama {time.time() - start:.1f}s")
                    first = False
                cut = len(buf) // 2 * 2
                await ws.send_bytes(buf[:cut])
                buf = buf[cut:]
        if len(buf) > 1:
            await ws.send_bytes(buf[:len(buf) // 2 * 2])
    print(f"[waktu] {name} selesai {time.time() - start:.1f}s")
