from groq import AsyncGroq
from .config import CFG, key

LANG = {"id": "bahasa Indonesia santai", "en": "casual English"}

def is_japanese(text):
    return any("\u3040" <= ch <= "\u30ff" for ch in text)

def needs_translation(text):
    return CFG.get("translate", True) and is_japanese(text)

async def subtitle(text):
    """Teks untuk layar: jawaban Jepang diterjemahkan, sisanya apa adanya."""
    if not needs_translation(text):
        return text
    target = LANG.get(CFG.get("subtitle", "id"), LANG["id"])
    try:
        async with AsyncGroq(api_key=key("GROQ_API_KEY"), timeout=8) as client:
            res = await client.chat.completions.create(model=CFG["groq"]["model"], messages=[
                {"role": "system", "content": f"Terjemahkan ke {target}. Balas hanya terjemahannya."},
                {"role": "user", "content": text}])
        return (res.choices[0].message.content or "").strip() or text
    except Exception as e:
        print("Terjemahan gagal:", e)
        return text
