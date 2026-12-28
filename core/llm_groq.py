import asyncio, io, json, re, wave
from typing import Any
from aiohttp import WSMsgType
from groq import AsyncGroq
from .config import CFG, key, system_prompt, gestures, moved, movement
from . import memory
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
            msgs: list[Any] = [
                {"role": "system", "content": system_prompt() + "\n" + movement() + rule},
                {"role": "user", "content": stt.text}]
            tools: Any = [{"type": "function", "function": t} for t in memory.TOOLS]
            text = ""
            for step in range(4):  # putaran terakhir tanpa tool supaya pasti menjawab
                res = await client.chat.completions.create(model=CFG["groq"]["model"], messages=msgs,
                                                           tools=tools, tool_choice="auto" if step < 3 else "none")
                reply = res.choices[0].message
                if not reply.tool_calls:
                    text = reply.content or ""
                    break
                msgs.append(reply.model_dump(include={"role", "content", "tool_calls"}))
                for call in reply.tool_calls:
                    result = memory.run_tool(call.function.name, json.loads(call.function.arguments or "{}") or {})
                    msgs.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result, ensure_ascii=False)})
            tag = re.match(r"\s*\[([^\]]+)\]", text)
            if tag:
                await ws.send_json({"gesture": tag[1]})
            text = re.sub(r"\[[^\]]*\]", "", text).strip()
            if text:
                shown, audio = await asyncio.gather(subtitle(text), speak(text))
                await ws.send_json({"text": shown})
                await ws.send_bytes(audio)
                memory.remember(stt.text, text)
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
