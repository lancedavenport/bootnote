# bootnote

A light locally hosted notes app built on [Quill.js](https://quilljs.com/).

## Setup

### Docker Compose

```bash
docker compose up -d
```

### Docker

```bash
docker build -t bootnote .
docker run -p 8000:8000 -v bootnote-data:/data -e DB_PATH=/data/notes.db bootnote
```

### Manual

```bash
pip install -r requirements.txt
uvicorn app:app --host 0.0.0.0 --port 8000
```

Open `http://localhost:8000`. The first visit will prompt you to create an account.

The port is configurable via the `PORT` environment variable (default `8000`).

## Authentication

bootnote uses cookie-based sessions with bcrypt password hashing.

- **First user** — the first visit to a fresh instance redirects to account creation. This works regardless of settings.
- **Registration** — controlled by the `ALLOW_REGISTRATION` env var (default `false`). Set to `true` to let others create accounts.
- **Account management** — change username, change password, or delete account from the Settings page.
- **Sessions** — 30-day httponly cookies, strict samesite.

## Encryption

Notes can be encrypted at rest using Fernet (AES-128-CBC). Set the `ENCRYPTION_KEY` environment variable to any passphrase:

```bash
ENCRYPTION_KEY=my-secret-passphrase docker compose up -d
```

- Key is derived via PBKDF2 (100k iterations).
- If no key is set, notes are stored in plaintext (app works fine either way).
- Adding an encryption key will encrypt any unencrypted notes on their next save.

## How it works

Every note gets a unique ID, independent of its title:

```
title: "Untitled Note"
id:    "ml21z6o8guudfgttq"
```

Each note is served at `/note/{id}` — a link always resolves to its note until deleted for easy sharing / bookmarking.

Notes are stored in SQLite, ordered by last save time. The root URL (`/`) redirects to the most recent note for quick access.

> **Tip:** Pair with a bookmarking service like [Linkwarden](https://linkwarden.app/) via the RSS feed at `/rss.xml`.

## The editor

Quill's bubble theme provides a clean, minimal editing experience — the same editor used by Zoom and Figma. Code blocks get automatic language detection via highlight.js.

## Features

- **Rich text** — bold, italic, headers, code blocks, links, images, colors
- **Code blocks** — auto-detected language highlighting, paste-as-code shortcut
- **Auto-save** — debounced saves with conflict detection across tabs and devices
- **Import / Export** — Markdown, JSON, plain text. Drag-and-drop import on the dashboard
- **Batch operations** — select multiple notes to copy links, export, or delete
- **Keyboard shortcuts** — fully remappable from settings
- **Dark mode** — auto (system), light, or dark
- **Mobile support** — responsive layout with separate mobile font size setting
- **RSS feed** — available at `/rss.xml`
- **Multi-user auth** — bcrypt passwords, cookie sessions
- **Encryption at rest** — optional Fernet encryption for all note content
- **No cloud** — everything stays on your machine

## Keyboard shortcuts

All shortcuts are remappable in Settings.

| Action | Default |
|---|---|
| Save | `Cmd/Ctrl + S` |
| Paste as code block | `Cmd/Ctrl + Shift + P` |
| Toggle formatting toolbar | `Cmd/Ctrl + Shift + O` |
| Clear formatting | `Cmd/Ctrl + Shift + K` |
| Toggle spellcheck | `Cmd/Ctrl + Shift + 0` |
| Close toolbar | `Escape` |

## Project structure

```
app/
  __init__.py       — App factory, middleware
  auth.py           — Users, sessions, auth routes, account API
  crypto.py         — Fernet encryption at rest
  db.py             — SQLite connection, migrations
  formats.py        — Import/export (txt, json, md)
  models.py         — Note model, repository, RSS
  routes.py         — Page and API routes
  settings.py       — Per-user settings

templates/
  base.html         — Shared layout
  login.html        — Login / register
  note.html         — Editor page
  dashboard.html    — All notes listing
  settings.html     — Settings + account management
  404.html
  components/       — Reusable partials

static/
  css/              — main.css, note.css
  js/               — editor, settings-manager, toolbar, select
  favicon/
```

Quill and highlight.js are loaded from CDN (jsdelivr / cdnjs).

> **Want things fully offline?** Run `bash download-deps.sh` to download vendor files locally, then update the CDN links in `templates/note.html` to point to `/static/vendor/` instead.

## Configuration

| Variable | Default | Description |
|---|---|---|
| `PORT` | `8000` | Server port |
| `DB_PATH` | `data/notes.db` | SQLite database path |
| `ENCRYPTION_KEY` | *(empty)* | Passphrase for at-rest encryption |
| `ALLOW_REGISTRATION` | `false` | Allow new account creation |

All app settings (theme, font size, shortcuts, etc.) are managed through the Settings page and sync across devices via the server.

## License

MIT
