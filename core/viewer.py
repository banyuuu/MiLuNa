from aiohttp import web
from .config import CFG, ROOT, LAST, animations, characters, use
from . import llm_gemini, llm_groq, memory

async def ws_handler(req):
    if req.headers.get("Origin") not in ("http://localhost:8000", "http://127.0.0.1:8000"):
        raise web.HTTPForbidden()
    use(req.query.get("char"))
    LAST.clear()
    ws = web.WebSocketResponse(max_msg_size=8_000_000)
    await ws.prepare(req)
    try:
        await (llm_gemini if CFG["llm"] == "gemini" else llm_groq).run(ws)
    except Exception as e:
        print("Error:", e)
        if not ws.closed:
            await ws.send_json({"error": str(e)})
    await ws.close()
    return ws

def card():
    return {k: CFG[k] for k in ("id", "name", "tagline", "icon", "colors")}

async def listing(_):
    out = []
    for cid in characters():
        use(cid)
        out.append(card())
    return web.json_response(out)

async def info(req):
    use(req.query.get("char"))
    bg = CFG["background"]
    if (ROOT / bg).is_file():
        bg = f'url(bg/{CFG["id"]}) center / cover'
    return web.json_response({**card(), "llm": CFG["llm"], "background": bg,
                              "grid": CFG["grid"], "vrm_path": CFG["vrm_model"], "animations": animations()})

async def log(req):
    use(req.query.get("char"))
    return web.json_response(memory.history())

async def asset(req):
    use(req.match_info["cid"])
    return web.FileResponse(ROOT / CFG["vrm_model" if req.path.startswith("/vrm") else "background"])

async def anim(req):
    use(req.match_info["cid"])
    kind, name = req.match_info["kind"], req.match_info["file"]
    if kind not in ("idle", "talk", "action") or not name.endswith(".vrma"):
        raise web.HTTPNotFound()
    return web.FileResponse(ROOT / "characters" / CFG["id"] / "animations" / kind / name)

async def index(_):
    return web.FileResponse(ROOT / "client/index.html")

async def fresh(_, res):
    res.headers["Cache-Control"] = "no-cache"

def start():
    app = web.Application()
    app.on_response_prepare.append(fresh)
    app.add_routes([web.get("/", index), web.get("/ws", ws_handler), web.get("/api/info", info), web.get("/api/log", log),
                    web.get("/api/characters", listing), web.get("/vrm/{cid}", asset),
                    web.get("/bg/{cid}", asset), web.get("/anim/{cid}/{kind}/{file}", anim), web.static("/", ROOT / "client")])
    web.run_app(app, host="127.0.0.1", port=8000)
