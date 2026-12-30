# Sushi Go! — Sushi Club (unofficial fan-made browser game)

A colorful, original-art implementation of the Sushi Go card-drafting mechanics. No official artwork or brand assets are included. The original game is by Phil Walker-Harding and published by Gamewright. For personal play.

## Quick start (Python 3.10+)

1. Extract the ZIP. Open a terminal in this directory.
2. Run `python3 server.py` (Windows: `py server.py`).
3. Open http://localhost:8000 in a browser.
4. Choose **Create a room**, or **Practice with bots** to play immediately.

## Multiplayer

All players must connect to the **same running server**. On the same Wi-Fi, friends can visit `http://YOUR_COMPUTER_LAN_IP:8000` (allow the port through your local firewall if needed). On different networks, deploy to a Python web-service host that supplies a public HTTPS URL; send friends that URL and the room code. A room code by itself cannot connect clients to separate servers. No public server has been deployed with this download.

The server uses the `PORT` environment variable (default 8000), listens on all interfaces, and requires no third-party Python dependencies. Start command: `python3 server.py`. Run only one process/instance because room state is in memory. A restart clears rooms. Rooms expire after 24 hours of inactivity. For public production use add rate limiting, persistent storage, monitoring and a proper HTTPS reverse proxy. There is no account system; secret session tokens authorize actions and players can refresh the same browser tab to rejoin. A disconnected player can stall a game until they return.

## Included

- 2–5 player private rooms, five-character codes, invite links, and bots.
- Server-authoritative decks, private hands, simultaneous picks, and hand passing.
- Three rounds, all original card types, maki competition, wasabi, chopsticks, pudding, end-game tiebreaks, and rematches.
- Original vector sushi art, staggered card deals, flip reveals, hover/select motion, confetti, optional synthesized sounds, mobile layout, and reduced-motion support.
- No external assets or dependencies.

## Tests

`python3 -m unittest -v` runs scoring, card conservation, complete games, and HTTP room privacy tests.

Rule reference: https://www.64ouncegames.com/pages/sushi-go
