import aiohttp, edge_tts
from .config import CFG, key

def audio_format():
    return "pcm" if CFG["tts"] == "fish" or CFG["llm"] == "gemini" else "mp3"

async def speak(text):
    if CFG["tts"] == "fish":
        body = {"text": text, "format": "pcm", "sample_rate": 24000, "latency": "low"}
        if CFG["fish"]["voice_id"]:
            body["reference_id"] = CFG["fish"]["voice_id"]
        head = {"Authorization": f"Bearer {key("FISH_API_KEY")}", "model": CFG["fish"]["model"]}
        async with aiohttp.ClientSession() as h:
            async with h.post("https://api.fish.audio/v1/tts", json=body, headers=head) as r:
                if r.status != 200:
                    raise RuntimeError(f"Fish {r.status}: {await r.text()}")
                return await r.read()
    tts = edge_tts.Communicate(text, CFG["edge"]["voice"])
    return b"".join([c.get("data", b"") async for c in tts.stream() if c["type"] == "audio"])
