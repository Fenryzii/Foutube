import os
import platform
import re
import shutil
import threading
import time
import urllib.request
import zipfile
from collections import defaultdict
from html import escape

import uvicorn
import yt_dlp
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse

app = FastAPI()

BASE = os.getenv("BASE_URL", "http://localhost:8000").rstrip("/")
CACHE = "cache"
IDADE_MAX = 6 * 3600  # apaga arquivos com mais de 6h
ALTURA = int(os.getenv("ALTURA", 720))
FORMATO = f"bv*[vcodec^=avc1][height<={ALTURA}]+ba[ext=m4a]/18"
ID_RE = re.compile(r"^[\w-]{11}$")

DENO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "deno", "deno")
COOKIE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cookies.txt")
# garante que o yt-dlp encontre o deno (runtime JS obrigatório p/ YouTube)
os.environ["PATH"] = os.path.dirname(DENO) + os.pathsep + os.environ.get("PATH", "")

os.makedirs(CACHE, exist_ok=True)
meta = {}
locks = defaultdict(threading.Lock)


def limpar():
    agora = time.time()
    for nome in os.listdir(CACHE):
        p = os.path.join(CACHE, nome)
        if agora - os.path.getmtime(p) > IDADE_MAX:
            try:
                os.remove(p)
            except OSError:
                pass


def instalar_deno() -> bool:
    """Baixa o runtime JS (Deno) que o yt-dlp exige para extrair vídeos do YouTube."""
    if os.path.exists(DENO):
        return True
    try:
        mapa = {"x86_64": "x86_64", "AMD64": "x86_64", "aarch64": "aarch64", "arm64": "aarch64"}
        arq = mapa.get(platform.machine())
        if not arq:
            return False
        url = f"https://github.com/denoland/deno/releases/latest/download/deno-{arq}-unknown-linux-gnu.zip"
        os.makedirs(os.path.dirname(DENO), exist_ok=True)
        tmp = f"{DENO}.zip"
        with urllib.request.urlopen(url, timeout=300) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f)
        with zipfile.ZipFile(tmp) as z:
            z.extractall(os.path.dirname(DENO))
        os.chmod(DENO, 0o755)
        os.remove(tmp)
        return True
    except Exception:
        return False


def cookie_ok() -> bool:
    """True se vale tentar o cookies.txt; False se sabemos que o YouTube já o
    rejeitou e o arquivo não foi trocado desde então."""
    if not os.path.exists(COOKIE):
        return False
    marker = os.path.join(CACHE, "cookie_ruim")
    if not os.path.exists(marker):
        return True
    try:
        with open(marker) as f:
            return os.path.getmtime(COOKIE) > float(f.read().strip())
    except (OSError, ValueError):
        return True


def marcar_cookie_ruim():
    """Registra que o YouTube invalidou o cookie atual, para não repetir a tentativa."""
    try:
        with open(os.path.join(CACHE, "cookie_ruim"), "w") as f:
            f.write(str(os.path.getmtime(COOKIE)))
    except OSError:
        pass


def baixar(vid: str, path: str, usar_cookie: bool) -> dict:
    opts = {
        "format": FORMATO,
        "merge_output_format": "mp4",
        "outtmpl": path,
        "quiet": True,
        "noplaylist": True,
        "http_chunk_size": 10485760,
        "postprocessor_args": {"merger": ["-movflags", "+faststart"]},
        "match_filter": yt_dlp.utils.match_filter_func("duration < 600"),
        "js_runtimes": {"node": {}},  # node resolve o n-challenge; deno falha (addOnDisposeCallback)
        "remote_components": ["ejs:github"],  # usa scripts EJS novos quando os embutidos falham
    }
    if usar_cookie:
        opts["cookiefile"] = COOKIE  # cookies.txt na raiz, formato Netscape
    else:
        # sem conta: cliente do app Android (o único que passa no bot-check
        # sem login de IP de datacenter) + web_embedded como reserva
        opts["extractor_args"] = {"youtube": {"player_client": ["android", "web_embedded"]}}
    with yt_dlp.YoutubeDL(opts) as y:
        return y.extract_info(f"https://youtu.be/{vid}", download=True) or {}


def extrair(vid: str) -> dict:
    path = f"{CACHE}/{vid}.mp4"
    with locks[vid]:  # evita baixar o mesmo vídeo duas vezes ao mesmo tempo
        if vid in meta and os.path.exists(path):
            return meta[vid]

        limpar()
        instalar_deno()  # garante o runtime JS (Deno) para o yt-dlp
        try:
            info = baixar(vid, path, cookie_ok())
        except Exception as e:
            msg = str(e)
            if cookie_ok() and ("Sign in to confirm" in msg or "cookies are no longer valid" in msg):
                # cookie rejeitado pelo YouTube -> marca e tenta sem conta
                marcar_cookie_ruim()
                info = baixar(vid, path, False)
            else:
                raise

        if not os.path.exists(path):
            raise RuntimeError("vídeo longo demais ou download falhou")

        meta[vid] = {
            "title": info.get("title", "YouTube"),
            "thumb": info.get("thumbnail", ""),
            "w": info.get("width") or 1280,
            "h": info.get("height") or 720,
        }
        return meta[vid]


def checar(vid: str):
    if not ID_RE.match(vid):
        raise HTTPException(404, "id inválido")


@app.get("/watch", response_class=HTMLResponse)
def watch(v: str):
    checar(v)
    try:
        d = extrair(v)
    except Exception as e:
        raise HTTPException(502, f"falha ao extrair: {e}")

    video = f"{BASE}/v/{v}.mp4"
    return f"""<!DOCTYPE html><html><head>
<meta charset="utf-8">
<meta property="og:site_name" content="YouTube">
<meta property="og:url" content="https://youtu.be/{v}">
<meta property="og:title" content="{escape(d['title'])}">
<meta property="og:type" content="video.other">
<meta property="og:image" content="{escape(d['thumb'])}">
<meta property="og:video" content="{video}">
<meta property="og:video:url" content="{video}">
<meta property="og:video:secure_url" content="{video}">
<meta property="og:video:type" content="video/mp4">
<meta property="og:video:width" content="{d['w']}">
<meta property="og:video:height" content="{d['h']}">
<meta name="twitter:card" content="player">
<meta name="twitter:title" content="{escape(d['title'])}">
<meta name="twitter:image" content="{escape(d['thumb'])}">
<meta name="twitter:player" content="{video}">
<meta name="twitter:player:width" content="{d['w']}">
<meta name="twitter:player:height" content="{d['h']}">
<meta name="twitter:player:stream" content="{video}">
<meta name="twitter:player:stream:content_type" content="video/mp4">
<meta name="theme-color" content="#FF0000">
</head><body></body></html>"""


@app.api_route("/v/{vid}.mp4", methods=["GET", "HEAD"])
def arquivo(vid: str):
    checar(vid)
    path = f"{CACHE}/{vid}.mp4"
    if not os.path.exists(path):
        try:
            extrair(vid)
        except Exception as e:
            raise HTTPException(502, f"falha: {e}")
    return FileResponse(path, media_type="video/mp4")

@app.get("/teste", response_class=HTMLResponse)
def teste(v: str):
    checar(v)
    d = extrair(v)
    return f"""<!DOCTYPE html><html><head>
<meta charset="utf-8">
<meta property="og:site_name" content="YouTube">
<meta property="og:title" content="{escape(d['title'])}">
<meta property="og:image" content="https://i.ytimg.com/vi/{v}/hqdefault.jpg">
</head><body></body></html>"""

@app.get("/{vid}", response_class=HTMLResponse)
def curto(vid: str):  # estilo youtu.be/ID
    return watch(vid)


if __name__ == "__main__":
    limpar()
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8000)))
