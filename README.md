# Font Studio — premium Telegram font bot

A Telegram bot that rewrites any text in 42 Unicode font styles, with one
persistent keyboard for every section and an owner-only admin panel.
All bot copy is English.

## Features

- **Style Studio** — send any text and get all 42 styles, four per page, each in a tap-to-copy block. Prev / Next paging, **Spotlight** for a random style in full size, **Save page** to favorites, **Export .txt** with every style in one file.
- **Font Library** (`/styles`) — browse every style with a sample.
- **Text Tools** — premium frames, name cards, style fusion, invisible text, glitch, flip, spaced letters, small caps, hacker text, Morse code, character counter and random style.
- **Name Card** (`/card`) — a designed card built from your profile name and username, in three layouts.
- **Favorites** — saved styles with "Style again" and delete, paginated.
- **History** — the last ten texts, one tap to style again.
- **Settings** — automatic styling on/off, keep history on/off, delete my data.
- **Support** — users send a ticket; the owner is notified and replies from the panel.
- **Admin panel** (owner `5610858626`) — live stats and top styles, broadcast (text or media, with a confirm step and delivered/failed count), find user by ID or @username, ban/unban, support inbox with reply and close.
- Rate limiting, per-user saved state across restarts, command menu registered on start-up.

The design language is typographic: geometric glyphs and heavy rules rather than
emoji, so every screen reads as one product.

All main buttons live in one reply keyboard under the chat:
`✦ Style Studio · ❖ Text Tools / ◈ Favorites · ◷ History / ⚙ Settings · ✉ Support / ❋ Help (+ ⚜ Admin for the owner)`.

## Run it

```bash
pip install -r requirements.txt
export BOT_TOKEN=...      # from @BotFather
python3 -m fontbot
```

A `.env` file in the project root with `BOT_TOKEN=...` also works.

Optional variables: `ADMIN_IDS` (comma-separated, default `5610858626`),
`DB_PATH` (default `data/fontbot.sqlite3`), `MAX_INPUT` (280),
`PER_PAGE` (4), `RATE_LIMIT` (texts per minute per user, 24).

Data is stored in SQLite at `DB_PATH`.

## Tests

```bash
python3 -m pytest -q
```

The suite drives the bot through a fake Bot API over the real HTTP wire format
and checks the database after each flow, including a restart.
