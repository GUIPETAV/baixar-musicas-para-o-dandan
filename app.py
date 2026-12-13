#!/usr/bin/env python3
"""
Baixar músicas para o Dandan
Abre uma página simples no navegador: cola o link do YouTube e o MP3 é salvo na pasta
"Músicas do Dandan" (dentro da pasta Música do seu usuário).

Requisitos:  pip install -r requirements.txt   e   ffmpeg instalado.
Uso:         python app.py

O servidor só aceita conexões do próprio computador (127.0.0.1).
Use apenas para músicas que você tem direito de baixar (suas, de licença livre ou autorizadas).
"""

import json
import shutil
import sys
import threading
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

try:
    import yt_dlp
except ImportError:
    sys.exit("Falta instalar o yt-dlp. Rode: pip install -r requirements.txt")

HOST, PORTA = "127.0.0.1", 8765
PASTA = Path.home() / "Music" / "Músicas do Dandan"
HOSTS_YOUTUBE = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be"}
ORIGENS_OK = {f"http://127.0.0.1:{PORTA}", f"http://localhost:{PORTA}"}

tarefas = {}
trava = threading.Lock()

PAGINA = """<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Baixar músicas para o Dandan</title>
<style>
  body{font-family:system-ui,sans-serif;background:#fff7e6;color:#2b2b2b;margin:0;display:grid;place-items:center;min-height:100vh}
  main{width:min(560px,92vw);background:#fff;border-radius:20px;padding:2rem;box-shadow:0 6px 24px #0002}
  h1{margin:0 0 .3rem;font-size:1.7rem} p{color:#666;margin:.2rem 0 1.2rem}
  input{width:100%;padding:1rem;font-size:1.1rem;border:2px solid #ddd;border-radius:12px;box-sizing:border-box}
  button{margin-top:.8rem;width:100%;padding:1rem;font-size:1.2rem;font-weight:700;border:0;border-radius:12px;background:#ff8a00;color:#fff;cursor:pointer}
  button:disabled{opacity:.6;cursor:wait}
  ul{list-style:none;padding:0;margin:1.5rem 0 0;display:grid;gap:.6rem}
  li{background:#f6f6f6;border-radius:10px;padding:.7rem .9rem;word-break:break-word}
  .ok{background:#e4f7e4}.erro{background:#fde6e6}
  small{color:#888}
</style></head><body><main>
<h1>🎵 Músicas para o Dandan</h1>
<p>Cole o link do vídeo e clique em baixar.</p>
<input id="url" placeholder="https://www.youtube.com/watch?v=..." autocomplete="off">
<button id="btn">Baixar MP3</button>
<ul id="lista"></ul>
<p><small>As músicas ficam na pasta: <b id="pasta"></b></small></p>
</main>
<script>
const $ = id => document.getElementById(id);
fetch('/pasta').then(r => r.json()).then(d => $('pasta').textContent = d.pasta);

async function baixar() {
  const url = $('url').value.trim();
  if (!url) return;
  $('btn').disabled = true;
  const li = document.createElement('li');
  li.textContent = 'Começando...';
  $('lista').prepend(li);
  try {
    const r = await fetch('/baixar', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({url})});
    const d = await r.json();
    if (!r.ok) { li.className = 'erro'; li.textContent = d.erro; return; }
    $('url').value = '';
    acompanhar(d.id, li);
  } catch (e) {
    li.className = 'erro'; li.textContent = 'Não consegui falar com o programa.';
  } finally { $('btn').disabled = false; }
}

function acompanhar(id, li) {
  const t = setInterval(async () => {
    const s = await (await fetch('/status/' + id)).json();
    if (s.estado === 'baixando') li.textContent = 'Baixando... ' + s.percentual + '%';
    else if (s.estado === 'convertendo') li.textContent = 'Convertendo para MP3...';
    else if (s.estado === 'pronto') { clearInterval(t); li.className = 'ok'; li.textContent = '✅ ' + s.titulo; }
    else if (s.estado === 'erro') { clearInterval(t); li.className = 'erro'; li.textContent = '❌ ' + s.erro; }
  }, 1000);
}

$('btn').addEventListener('click', baixar);
$('url').addEventListener('keydown', e => { if (e.key === 'Enter') baixar(); });
</script></body></html>
"""


def link_valido(url: str) -> bool:
    try:
        p = urlparse(url)
    except ValueError:
        return False
    return p.scheme in ("http", "https") and (p.hostname or "") in HOSTS_YOUTUBE


def baixar_mp3(id_tarefa: str, url: str) -> None:
    estado = tarefas[id_tarefa]

    def progresso(d):
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            if total:
                estado["percentual"] = int(d.get("downloaded_bytes", 0) * 100 / total)
        elif d["status"] == "finished":
            estado["estado"] = "convertendo"

    opcoes = {
        "format": "bestaudio/best",
        "outtmpl": str(PASTA / "%(title)s.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "progress_hooks": [progresso],
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }],
    }
    try:
        with yt_dlp.YoutubeDL(opcoes) as ydl:
            info = ydl.extract_info(url, download=True)
        estado.update(estado="pronto", titulo=info.get("title", "Música baixada"))
    except Exception as e:  # yt-dlp levanta vários tipos de erro
        estado.update(estado="erro", erro=str(e).replace("ERROR: ", "")[:200])


class Handler(BaseHTTPRequestHandler):
    def _responder(self, codigo, corpo, tipo="application/json; charset=utf-8"):
        dados = corpo.encode("utf-8") if isinstance(corpo, str) else corpo
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(dados)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(dados)

    def _json(self, codigo, obj):
        self._responder(codigo, json.dumps(obj, ensure_ascii=False))

    def _host_ok(self) -> bool:
        # Evita que outros sites (ou outros computadores) usem o programa.
        host_ok = self.headers.get("Host", "") in {f"127.0.0.1:{PORTA}", f"localhost:{PORTA}"}
        origem = self.headers.get("Origin")
        return host_ok and (origem is None or origem in ORIGENS_OK)

    def do_GET(self):
        if not self._host_ok():
            return self._json(403, {"erro": "Acesso negado."})
        if self.path == "/":
            return self._responder(200, PAGINA, "text/html; charset=utf-8")
        if self.path == "/pasta":
            return self._json(200, {"pasta": str(PASTA)})
        if self.path.startswith("/status/"):
            with trava:
                estado = tarefas.get(self.path.split("/", 2)[2])
            if estado is None:
                return self._json(404, {"erro": "Tarefa não encontrada."})
            return self._json(200, estado)
        self._json(404, {"erro": "Não encontrado."})

    def do_POST(self):
        if not self._host_ok():
            return self._json(403, {"erro": "Acesso negado."})
        if self.path != "/baixar":
            return self._json(404, {"erro": "Não encontrado."})
        try:
            tamanho = min(int(self.headers.get("Content-Length", 0)), 4096)
            url = json.loads(self.rfile.read(tamanho)).get("url", "").strip()
        except (ValueError, AttributeError):
            return self._json(400, {"erro": "Pedido inválido."})
        if not link_valido(url):
            return self._json(400, {"erro": "Esse link não parece ser do YouTube."})
        id_tarefa = uuid.uuid4().hex
        with trava:
            tarefas[id_tarefa] = {"estado": "baixando", "percentual": 0}
        threading.Thread(target=baixar_mp3, args=(id_tarefa, url), daemon=True).start()
        self._json(200, {"id": id_tarefa})

    def log_message(self, *args):
        pass  # sem ruído no terminal


def main() -> None:
    if not shutil.which("ffmpeg"):
        print("AVISO: ffmpeg não encontrado. Sem ele não dá para converter para MP3 (veja o README).")
    PASTA.mkdir(parents=True, exist_ok=True)
    servidor = ThreadingHTTPServer((HOST, PORTA), Handler)
    endereco = f"http://localhost:{PORTA}"
    print(f"Pronto! Abra {endereco} no navegador. (Ctrl+C para fechar)")
    print(f"Músicas salvas em: {PASTA}")
    threading.Timer(0.8, lambda: webbrowser.open(endereco)).start()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nAté logo!")


if __name__ == "__main__":
    main()
