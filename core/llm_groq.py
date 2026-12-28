import asyncio, io, json, os, re, wave
from aiohttp import WSMsgType
from groq import AsyncGroq
from .config import CFG, key, system_prompt, remember, gestures, moved, movement
from .tts import speak
from .subtitle import subtitle

async def run(ws):
    client = AsyncGroq(api_key=key("GROQ_API_KEY"))
    job = None

    async def answer(pcm):
        try:
            buf = io.BytesIO()
            with wave.open(buf, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(pcm)
            stt = await client.audio.transcriptions.create(
                file=("a.wav", buf.getvalue()), model=CFG["groq"]["stt"], language="id")
            if not stt.text.strip():
                return
            rule = f"\nAwali jawaban dengan satu tag [nama] dari: {', '.join(gestures())}. Tanpa emoji."
            res = await client.chat.completions.create(model=CFG["groq"]["model"], messages=[
                {"role": "system", "content": system_prompt() + "\n" + movement() + rule},
                {"role": "user", "content": stt.text}])
            text = res.choices[0].message.content or ""
            tag = re.match(r"\s*\[([^\]]+)\]", text)
            if tag:
                await ws.send_json({"gesture": tag[1]})
            text = re.sub(r"\[[^\]]*\]", "", text).strip()
            if text:
                shown, audio = await asyncio.gather(subtitle(text), speak(text))
                await ws.send_json({"text": shown})
                await ws.send_bytes(audio)
                remember(stt.text, text)
        except Exception as e:
            await ws.send_json({"error": str(e)})

    async for m in ws:
        if m.type == WSMsgType.TEXT and m.json().get("anim"):
            moved(m.json()["anim"])
        if m.type == WSMsgType.TEXT and "translate" in m.json():
            CFG["translate"] = bool(m.json()["translate"])
        barge = m.type == WSMsgType.TEXT and json.loads(m.data).get("barge")
        if job and (barge or m.type == WSMsgType.BINARY):
            job.cancel()
        if m.type == WSMsgType.BINARY:
            job = asyncio.create_task(answer(m.data))
    if job:
        job.cancel()
