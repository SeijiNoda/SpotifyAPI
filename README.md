# Spotify AutoPlaylist CLI

> Script em Python que consulta a [Spotify Web API](https://developer.spotify.com/documentation/web-api) via [Spotipy](https://spotipy.readthedocs.io/) para gerar ou atualizar automaticamente uma playlist personalizada combinando suas faixas mais ouvidas recentemente (`short_term`) e suas músicas salvas recentemente na biblioteca.

## Como funciona

O fluxo em [`generate_playlist.py`](./generate_playlist.py) foi refatorado para rodar direto via linha de comando ou agendador (como o **Windows Task Scheduler**), eliminando servidor web local, automação de fechamento de janela e scripts `.bat` encadeados:

1. **Autenticação e cache de token:** utiliza `SpotifyOAuth` do [Spotipy](https://spotipy.readthedocs.io/#module-spotipy.oauth2) com `cache_path=".cache"` e renovação automática via `refresh_token`. Na primeira execução (ou quando o token expirar), o navegador abre para autorizar os escopos; nas execuções seguintes, o script roda em segundo plano sem intervenção manual.
2. **Coleta e deduplicação de faixas:** busca as músicas salvas ([`current_user_saved_tracks`](https://developer.spotify.com/documentation/web-api/reference/get-users-saved-tracks)) e as faixas em alta no curto prazo ([`current_user_top_tracks`](https://developer.spotify.com/documentation/web-api/reference/get-users-top-artists-and-tracks) com `time_range="short_term"`), deduplicando por URI e paginando corretamente os resultados.
3. **Criação ou sincronização da playlist:** procura por `"<Display Name>'s AutoPlaylist"` entre as playlists do usuário ([`current_user_playlists`](https://developer.spotify.com/documentation/web-api/reference/get-a-list-of-current-users-playlists)). Se já existir, substitui e adiciona as faixas em lotes (respeitando o limite de 100 itens por requisição) e atualiza a descrição com o timestamp da execução; se não existir, cria a playlist e popula os itens.

## Estrutura do projeto

* [`generate_playlist.py`](./generate_playlist.py) — script principal em CLI responsável pela autenticação OAuth, paginação/deduplicação de faixas e criação/atualização da playlist.
* [`.env.example`](./.env.example) — modelo de variáveis de ambiente com credenciais do app no Spotify e parâmetros de execução (copiado para `.env`).
* `.cache` — cache local do token OAuth gerado pelo [Spotipy](https://spotipy.readthedocs.io/) (ignorado no Git via [`.gitignore`](./.gitignore)).
* [`.gitignore`](./.gitignore) — ignora `.env`, `.cache`, artefatos de compilação e configurações do editor.

## Configuração

### 1. Spotify Developer Dashboard

1. Acesse o [Spotify Developer Dashboard](https://developer.spotify.com/dashboard) e abra seu aplicativo.
2. Em **Settings**, adicione o URI de redirecionamento exatamente como configurado no `.env`, por exemplo:
   ```text
   [http://127.0.0.1:8888/callback](http://127.0.0.1:8888/callback)
   ```
3. Salve as alterações.

### 2. Variáveis de ambiente (`.env`)

Crie um arquivo `.env` a partir de [`.env.example`](./.env.example) com suas credenciais e preferências:

```env
SPOTIPY_CLIENT_ID="seu_client_id_aqui"
SPOTIPY_CLIENT_SECRET="seu_client_secret_aqui"
SPOTIPY_REDIRECT_URI="[http://127.0.0.1:8888/callback](http://127.0.0.1:8888/callback)"
TOP_TRACKS_TARGET="15"
SAVED_TRACKS_LIMIT="15"
PLAYLIST_PUBLIC="true"
```

## Execução e agendamento

### Execução manual

Rode uma vez no terminal dentro da pasta do projeto para concluir o login inicial e gerar o `.cache`:

```bash
python generate_playlist.py
```

### Agendamento no Windows Task Scheduler

* **Program/script:** caminho completo do executável `python.exe` (ou do seu ambiente virtual).
* **Add arguments:** [`generate_playlist.py`](./generate_playlist.py)
* **Start in:** caminho completo da pasta do projeto (para que `.env` e `.cache` sejam encontrados corretamente).
* **General:** configure para a versão do Windows desejada (ex.: `Windows 10`) e, se rodar na sua sessão interativa, use **Run only when user is logged on**.

## Built with

* [Python 3](https://www.python.org/) — linguagem base do projeto
  * [Spotipy](https://spotipy.readthedocs.io/) — cliente da Spotify Web API e gerenciamento _OAuth_ com cache de token
  * [python-dotenv](https://pypi.org/project/python-dotenv/) — carregamento de variáveis de ambiente a partir de `.env` e [`.env.example`](./.env.example)
* [Spotify for Developers](https://developer.spotify.com/) — endpoints da [Spotify Web API](https://developer.spotify.com/documentation/web-api) para perfil, biblioteca salva, top tracks e playlists