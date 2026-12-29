import asyncio
from aiohttp import WSMsgType
from google import genai
from google.genai import types
from .config import CFG, key, system_prompt, gestures, moved, movement
from . import memory
from .tts import send_speech
from .subtitle import subtitle, needs_translation

KATA = {"clapping": ("hebat", "selamat", "keren"), "blush": ("malu", "sayang", "makasih"), "angry": ("kesal", "sebel", "dasar"),
        "thinking": ("hmm", "mungkin"), "suprise": ("hah", "eh?", "serius?"), "pride": ("tentu saja", "jelas dong")}

def pick_gesture(text, available):
    low = text.lower()
    return next((n for n, words in KATA.items() if n in available and any(w in low for w in words)), None)

async def run(ws):
    fish = CFG["tts"] == "fish"
    tool = {"function_declarations": [{"name": "gesture", "description": "Gerakkan avatar sesuai emosi. Panggil sesekali.",
        "parameters": {"type": "OBJECT", "properties": {"name": {"type": "STRING", "enum": gestures()}}, "required": ["name"]}}]}
    tool["function_declarations"].append({"name": "cek_gerakan", "description": "Panggil kalau user menyinggung gerakan tubuhmu."})
    # gestur tidak lewat tool: balasan tool bikin model mengulang kalimatnya
    tool["function_declarations"].pop(0)
    tool["function_declarations"].extend(memory.TOOLS)
    cfg = types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO], system_instruction=system_prompt(), tools=[tool],
        speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=CFG["gemini"]["voice"]))),
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig())
    client = genai.Client(api_key=key("GEMINI_API_KEY"),
                          http_options={"api_version": "v1beta"})  # Live API tidak ada di v1
    async with client.aio.live.connect(model=CFG["gemini"]["model"], config=cfg) as s:
        said = asyncio.Queue()
        typed: list[str] = []

        async def mic():
            async for m in ws:
                if m.type == WSMsgType.TEXT:
                    d = m.json()
                    if "translate" in d:
                        CFG["translate"] = bool(d["translate"])
                    if d.get("chat"):
                        typed.append(d["chat"])
                        await s.send_realtime_input(text=d["chat"])
                    if d.get("anim"):
                        moved(d["anim"])
                if m.type == WSMsgType.BINARY:
                    await s.send_realtime_input(audio=types.Blob(data=m.data, mime_type="audio/pcm;rate=16000"))

        async def voice():  # cuma dipakai kalau tts: fish
            while True:
                await send_speech(ws, await said.get())

        jobs: set[asyncio.Task[None]] = set()

        async def translated(text: str):
            # late: suaranya mungkin sudah selesai saat terjemahan datang
            await ws.send_json({"text": await subtitle(text), "late": not fish})

        async def reply():
            user = bot = ""
            while True:
                async for r in s.receive():
                    if r.tool_call:
                        for f in r.tool_call.function_calls or []:
                            args = f.args or {}
                            if f.name == "gesture":
                                await ws.send_json({"gesture": args.get("name")})
                            await s.send_tool_response(function_responses=types.FunctionResponse(
                                id=f.id, name=f.name, response={"ok": True} if f.name == "gesture"
                                else memory.run_tool(f.name, args) if f.name in memory.NAMES else {"info": movement()}))
                    c = r.server_content
                    if not c:
                        continue
                    if c.input_transcription:
                        user += c.input_transcription.text or ""
                    if c.output_transcription:
                        t = c.output_transcription.text or ""
                        bot += t
                        if not needs_translation(bot):
                            await ws.send_json({"text": bot})
                    if c.interrupted:
                        for job in jobs:
                            job.cancel()
                        while not said.empty():
                            said.get_nowait()
                        await ws.send_json({"stop": True})
                    if not fish:
                        for p in (c.model_turn.parts if c.model_turn else []) or []:
                            if p.inline_data:
                                await ws.send_bytes(p.inline_data.data)
                    if c.turn_complete or c.interrupted:
                        if fish and bot and not c.interrupted:
                            said.put_nowait(bot)
                        if needs_translation(bot) and not c.interrupted:
                            job = asyncio.create_task(translated(bot))  # jangan menahan audio
                            jobs.add(job)
                            job.add_done_callback(jobs.discard)
                        name = pick_gesture(bot, gestures())
                        if name and not c.interrupted:
                            await ws.send_json({"gesture": name})
                        memory.remember(user or " ".join(typed), bot)
                        typed.clear()
                        user = bot = ""

        tasks = [asyncio.create_task(f()) for f in (mic, reply, voice)]
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for t in done:
                t.result()
        finally:
            for t in [*tasks, *jobs]:
                t.cancel()
