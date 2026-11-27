# Junior Astronaut Mission Trainer — Mars Research Outpost

A kids' space game made with Python and pygame. You run a small research outpost on Mars for **30 sols** (Martian days). Every sol you pick one of three jobs, keep four life-support bars from hitting zero, survive dust storms and solar radiation, and finish **10 experiments** for a gold mission. After each choice the game shows a real, sourced NASA fact.

You can play it two ways:

1. **In a web browser** — the game runs on your computer and is streamed to a webpage (`stream_server.py`). No pygbag needed.
2. **As a normal desktop window** — `python main.py`.

---

## Quick start (browser)

Requires Python 3.10+. If you already have the older `pygame` package, run `pip uninstall pygame` first, because it conflicts with `pygame-ce`.

```bash
pip install -r requirements.txt
python stream_server.py
```

Then open **http://localhost:8080** and click **Click to play** (the click lets the browser play sound).

Other devices on the same Wi-Fi can open the address the terminal prints, for example `http://192.168.1.20:8080`.

Press **Ctrl+C** in the terminal to stop.

### Options

| Option | Default | What it does |
|---|---|---|
| `--port 9000` | `8080` | Use a different port |
| `--local` | off | Only allow this computer (no phones or other PCs) |
| `--fps 30` | `30` | Frames sent per second |
| `--quality 75` | `75` | JPEG quality 30–95 (lower = faster on slow networks) |

Example: `python stream_server.py --local --quality 60`

## Quick start (desktop window)

```bash
pip install -r requirements.txt
python main.py
```

---

## How to play

- **Mission:** survive 30 sols and finish 10 experiments for gold.
- **4 life bars:** Oxygen, Water, Food, Electricity. If any bar reaches 0, the mission is over.
- **Every sol:** pick 1 of 3 jobs (click, or press **1–3**). Green numbers are gains, red numbers are costs. The bars also drop a little each sol.
- **Danger:** dust storms (less power) and solar radiation (inspired by real NASA flares). Choose how to protect the crew; the safest choices cost resources.
- **Home screen:** PLAY MISSION, HISTORY (past games), HOW TO PLAY, and RESET (wipes your name, age and history).

### Controls

| Input | Action |
|---|---|
| Mouse | Click buttons and job cards |
| `1` `2` `3` | Pick a job |
| `Up` / `Down`, mouse wheel | Scroll History and How to Play |
| `Esc` / `Enter` | Leave How to Play |
| `Tab`, `Enter` | Move between and submit the name and age boxes |

---

## How the browser version works

```
 your PC                                          browser
 ┌──────────────────────────┐   live JPEG stream   ┌──────────────┐
 │ game (pygame, no window) │ ───────────────────▶ │ shows frames │
 │ + small Flask server     │ ◀─────────────────── │ sends mouse  │
 └──────────────────────────┘   mouse / keyboard   │ and keys     │
                                                   └──────────────┘
```

- The game draws into memory. Every frame is encoded as a JPEG and sent to the page as a motion-JPEG stream (`/stream`).
- The browser sends mouse and keyboard input back (`/input`), and the server turns it into normal pygame events.
- Music and click sounds are played **by the browser**. The game tells the page what to play through `/events`; the files come from `music/`.
- Frames are only encoded while someone is watching, so an idle server uses almost no CPU.
- Your name, age and history are saved in `database/game.db` **on the computer running the server**.

### Good to know

- Everyone who opens the page controls the **same single game**.
- The EXIT button is hidden in browser mode so a visitor can't stop the server.
- Typing the name and age works with a computer keyboard. Phone on-screen keyboards will not type into the boxes.
- To play over the internet you can put a tunnel (ngrok, Cloudflare Tunnel) in front of port 8080. It only works while your PC is on and the script is running. Anyone with the link can play, so share it carefully.
- Windows may ask about the firewall the first time. Allow **private networks** if you want other devices to connect.

---

## Project layout

```
mars_game/
├── main.py             Desktop entry point (name/age screen -> home screen)
├── stream_server.py    Browser version: web server + frame streaming + input
├── screens/
│   ├── user_input.py   Welcome screen (name and age)
│   ├── how_to_play.py  Scrollable instructions
│   ├── home.py         Main menu
│   ├── game.py         The Mars mission itself
│   └── history.py      Past games
├── core/
│   ├── dataset.py      Saves the player and history (SQLite)
│   ├── effects.py      Particles, starfield, mascot, shake and flash
│   ├── icons.py        Round icons drawn in code
│   ├── buttons.py      Button widget
│   └── music.py        Music and click sounds
├── assest/             Images (background, spaceman, buttons)
├── music/              Sounds in OGG format
├── data/               Curated NASA data (JSON)
└── database/           game.db is created here on first run
```

## Data and credits

All NASA data is **archived and curated**. Nothing is fetched live and no API key is needed.

| File | What it is | Source |
|---|---|---|
| `data/donki_flares.json` | 9 real X-class solar flares (2023–2024); stronger class = more damage | NASA DONKI, https://ccmc.gsfc.nasa.gov/tools/DONKI |
| `data/nasa_facts.json` | The sourced facts shown after each choice | Perseverance (MOXIE), Curiosity (RAD), Phoenix, InSight, Opportunity, Ingenuity, Mars Reconnaissance Orbiter, ISS |
| `data/osdr_health_facts.json` | Astronaut health facts on the end screen | NASA Open Science Data Repository / Human Research Program |

See `data/DATA_README.md` for how to check a flare.

## Troubleshooting

| Problem | Fix |
|---|---|
| `Missing package ...` when starting | Run `pip install -r requirements.txt` in the same Python environment you start the script from |
| Page is black or never loads the picture | Make sure the terminal still shows the game running, then refresh the page (Ctrl+Shift+R) |
| No sound | Click **Click to play** first, then check the tab isn't muted and the volume is up |
| Picture is laggy | Use `--quality 60` or `--fps 20`, or play on the same Wi-Fi as the PC |
| Other devices can't connect | Don't use `--local`, allow the firewall prompt, and use the IP address printed in the terminal |
| Port already in use | Pick another one: `python stream_server.py --port 9000` |
| Want to start over | Press **RESET** on the home screen, or stop the server and delete `database/game.db` |

## Demo
https://youtu.be/gwqILmjtYXI
