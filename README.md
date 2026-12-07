# 📹 meu-koutube

Proxy/downloader de vídeos do YouTube construído com **FastAPI** + **yt-dlp**.
Dado o ID de um vídeo, o app gera uma página com meta tags Open Graph/Twitter
apontando para o MP4 baixado — assim players de embed (Discord, WhatsApp,
Telegram, etc.) conseguem reproduzir o vídeo sem precisar de login.

## ✨ Funcionalidades

- 🔗 Embed de vídeo pelo ID, estilo `youtu.be/ID` — funciona em qualquer
  plataforma que respeite Open Graph (`og:video`)
- ⬇️ Download em MP4 (H.264 + AAC, até 720p por padrão) com `yt-dlp`
- 🍪 Suporte opcional a cookies de conta (evita bloqueios/bot-check)
- 🛡️ Fallback automático **sem login** (cliente "android") quando o cookie
  é rejeitado pelo YouTube
- ⚡ Cache local com limpeza automática de arquivos com mais de 6h
- 🚦 Runtime JavaScript (Deno) baixado automaticamente na primeira execução

## 🧱 Stack

| Componente | Papel |
|---|---|
| [FastAPI](https://fastapi.tiangolo.com/) | Servidor HTTP (ASGI) |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | Extração e download dos vídeos |
| [Deno](https://deno.com/) | Runtime JS exigido pelo yt-dlp para decifrar o YouTube |

## 🚀 Rodando localmente

```bash
# 1. Crie e ative um ambiente virtual (opcional, mas recomendado)
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# 2. Instale as dependências
pip install -r requirements.txt

# 3. Rode o servidor
python app.py
```

O servidor sobe em `http://localhost:8000`. O Deno é baixado sozinho na
primeira requisição (não precisa instalar nada manualmente).

## ⚙️ Configuração (variáveis de ambiente)

| Variável | Padrão | Descrição |
|---|---|---|
| `BASE_URL` | `http://localhost:8000` | URL pública do app (usada nas URLs dos vídeos) |
| `ALTURA` | `720` | Altura máxima (em px) do vídeo baixado |
| `PORT` | `8000` | Porta do servidor |

## 🍪 Cookies (opcional)

Sem `cookies.txt`, o app baixa **sem login** (cliente "android" — o único que
passa no bot-check de IP de datacenter). Se o YouTube começar a pedir login,
gere um arquivo de cookies da sua conta e coloque na raiz do projeto:

```bash
yt-dlp --cookies-from-browser chrome --cookies cookies.txt
```

> ⚠️ **Nunca suba seu `cookies.txt` para o GitHub!** Ele contém seus dados de
> sessão. O repositório já inclui um `.gitignore` que o exclui e um modelo
> `cookies.example.txt` mostrando o formato esperado.

## 🔗 Endpoints

| Rota | Descrição |
|---|---|
| `GET /watch?v=ID` | Página de embed com meta tags Open Graph/Twitter |
| `GET /ID` | Atalho estilo `youtu.be/ID` (mesma página do `/watch`) |
| `GET /v/ID.mp4` | Arquivo MP4 baixado (streaming) |
| `GET /teste?v=ID` | Página de teste com apenas título e thumbnail |

Exemplo:

```text
https://seu-app.example/watch?v=dQw4w9WgXcQ
```

## ☁️ Deploy (Shard Cloud)

1. Suba o código para um repositório GitHub (o `.gitignore` já protege seus
   dados pessoais).
2. No painel da Shard Cloud, crie um app **Python** com entrypoint `app.py`.
3. Defina `BASE_URL` com a URL pública do seu app.
4. (Opcional) Faça upload do seu `cookies.txt` pelo gerenciador de arquivos —
   ele não precisa estar no repositório.

## 📁 Estrutura

```
├── app.py               # Código principal (FastAPI + yt-dlp)
├── requirements.txt     # Dependências Python
├── .gitignore           # Protege dados pessoais e arquivos de runtime
├── cookies.example.txt  # Modelo do formato de cookies (sem dados reais)
└── cookies.txt          # ⚠️ GERADO LOCALMENTE — nunca versionar
```

## 📄 Licença

Este projeto é open source e pode ser usado livremente para estudo.