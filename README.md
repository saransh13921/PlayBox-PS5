# PlayBox - game console launcher for Windows 11

One app: games, apps, media, Steam, a full browser, music, notes, camera, voice assistant and a hardware dashboard.
Python 3.10+ with PySide6 (Chromium). Unofficial fan-made project, not affiliated with Sony, Valve or any brand shown.

## Run
Easiest: `python PlayBox.py` (single file; installs PySide6, psutil, pycaw the first time).
From the zip: double-click `run.bat`. Build an EXE: double-click `build_exe.bat` -> `dist\PlayBox\PlayBox.exe`.
Your data: `%APPDATA%\PlayBox` (database, artwork, browser logins), photos: `Pictures\PlayBox`.

## Keys
W A S D / arrows = move, Enter/Space = select, Esc = back, F11 = fullscreen. Controller: D-pad/stick, cross = select, circle = back.
In the browser: F9 or "PlayBox" button = back to PlayBox, Ctrl+T/W/L/F/D, F5, Ctrl +/-.

## Adding games - what is playable (the app tells you before saving)
| File | Result |
|---|---|
| .exe .bat .cmd .lnk | Launched on your PC. PlayBox minimises and returns when the game exits (.exe/.bat/.cmd) and counts play time. |
| .html / .htm | Plays inside PlayBox (full browser engine). |
| https:// address | Web game plays inside PlayBox (needs internet). |
| Steam .url shortcut, or Steam App ID | Launched through Steam. |
| .nes .sfc .smc .gb .gbc .gba .nds .n64 .z64 .md .sms .gg .a26 .pce .cue .pbp .chd | Built-in emulator (EmulatorJS). Needs internet the first time to download the emulator core; use ROMs you legally own. Not tested by the author on real ROMs. |
| .iso .cso .wbfs .rvz .3ds ... | Not playable alone: "Choose the emulator program" (e.g. PPSSPP for PSP). PlayBox then starts that emulator with the file. |
| anything else (.apk, .zip, ...) | Refused with a clear message. Never faked. |

## Steam Play - step by step
1. Install Steam, log in once, install your games in Steam.
2. Open the **Steam** tab. PlayBox reads Steam's own library files and shows every installed game with its cover. They also appear in the Games tab. Press **Play**: PlayBox starts the game through Steam (Steam must be running or will start).
3. Games not installed, or not found: Steam tab > **Add Steam game**. Type the **App ID** and a name. The App ID is the number in the store link, e.g. store.steampowered.com/app/730 -> 730 (SteamDB button helps).
4. Or add a **Steam shortcut file**: in Steam right-click a game > Manage > Add desktop shortcut, then pick that .url file.
5. Steam in a different folder? Settings > Steam folder > Save.
6. PlayBox cannot track when a Steam game ends (Steam owns the process); press Esc on the launch screen to hide it.

## The 10 new features
1. Steam Play (auto-detects installed games) 2. Full browser engine with tabs, bookmarks, history, find, zoom, downloads, fullscreen video
3. Apps run inside PlayBox with saved logins (YouTube, Instagram, Facebook, WhatsApp Web, Chrome/Google, Play Store site, ChatGPT, Claude, Gemini, Blackbox)
4. Music player for your own audio files (playlist, shuffle, repeat, seek, volume, pauses while games run)
5. Notes app (create, edit, search, find/replace, font size, export .txt)
6. Profile with 50 built-in pictures or your own photo
7. Settings with a Save button, backup and restore of your whole library
8. Smart add-game dialog that checks playability first, plus play-time tracking and favourites
9. Voice assistant with 100+ offline commands (typed, or Windows speech; Hindi/Hinglish words work in typed commands)
10. Camera with automatic live preview, photos saved to disk, gallery; real Windows hardware dashboard (CPU, GPU %, RAM, disk, Bluetooth battery when Windows reports it)

## Built-in games (15, each a different game)
Classic: Neon Snake, Brick Breaker, Flappy Orb, Block Dodge, Neon Pong.
New: **Drift Circuit** (top-down racing laps), **Turbo Highway** (3D chase, nitro, coins, lives), **Pixel Jumper** (platformer),
**Dungeon Quest** (top-down adventure: key, door, slimes, sword), **Maze Escape** (dark maze with a flashlight), **Star Defender** (shooter),
**Sky Hop** (endless bouncer), **Memory Match** (puzzle), **Block Stack** (falling blocks) and **Zombie Arena** (twin-stick survival).
Every game has its own drawn icon, a tagline, an intro card that lists its controls, a pause screen (P / Options) and sound effects.
Controls work with keyboard (W A S D / arrows / Space), mouse, a gamepad (D-pad/stick, cross, R2/L2, Options = pause) and on-screen buttons on touch screens.
15 free web games (10 are 3D: Krunker, Shell Shockers, Smash Karts, Bloxd.io, Venge.io, Voxiom.io, Minecraft Classic, EV.IO, War Brokers, Kirka.io) open from their official sites.
Any 3D game you own (.exe or Steam) can be added.

## Icons
Built-in games have original drawn icons. For apps, browser shortcuts and web games PlayBox downloads each site's real icon once (needs internet) and caches it
in `%APPDATA%\PlayBox\icons`; until then a drawn fallback icon is shown. You can also upload your own logo for any app (... button).

## Honest limits
* Embedded websites use the PySide6 Chromium, which has no H.264 video codec: some Instagram/Facebook videos may not play. The browser has a "Chrome" button to open the page in your normal browser.
* Some sites (Google sign-in, WhatsApp) may refuse embedded browsers; if so use the Chrome button.
* GPU temperature (Radeon iGPU) and often CPU temperature are not exposed by Windows: shown as "Not available". Controller battery from XInput is a level (Low/Medium/Full), not a percentage; Bluetooth earbud battery only if Windows exposes it; charging state is never available.
* Hindi speech needs a Hindi recogniser installed in Windows. Microphone permission: Windows Settings > Privacy > Microphone (button in Settings).
* Games needing administrator rights: start PlayBox as administrator. Anti-cheat/DRM compatibility depends on the game.
* Test status: the interface and the Python logic (database, file detection, Steam parsing, ROM server) were tested in a Linux sandbox with a stub backend.
  The Windows-only parts (PySide6 window, browser, launching, Steam launch, GPU counters, Bluetooth, speech, camera permission) could not be run there - please test and report problems.
