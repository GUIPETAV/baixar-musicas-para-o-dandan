# 🎵 Baixar músicas para o Dandan

Programa local e simples: abre uma página no navegador, você cola o link do YouTube e o MP3 é salvo numa pasta do computador.

Página com instruções: https://guipetav.github.io/baixar-musicas-para-o-dandan/

## Requisitos
- Python 3.9 ou mais novo
- ffmpeg (`winget install ffmpeg`, `brew install ffmpeg` ou `sudo apt install ffmpeg`)

## Uso
```bash
pip install -r requirements.txt
python app.py
```
O navegador abre em http://localhost:8765. As músicas ficam em `Música/Músicas do Dandan`.

## Segurança
O servidor escuta só em `127.0.0.1`, aceita apenas links do YouTube e recusa pedidos vindos de outros sites ou computadores.

## Aviso
Use apenas para músicas que você tem direito de baixar (suas, de licença livre ou autorizadas). Os termos do YouTube e os direitos autorais restringem o download de conteúdo de terceiros.
