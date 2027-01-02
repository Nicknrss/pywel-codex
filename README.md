<div align="center">

<img src="docs/screenshots/banner.png" width="100%" alt="Pywel Codex, the complete Crimson Desert companion: the map, the home page and the phone version">

# Pywel Codex

**The complete Crimson Desert companion: it reads your save and shows only what you have left. Free.**

Interactive map, 69 puzzle guides, quest walkthroughs, items, a set builder and all 41 achievements, in 15 languages.<br>
For Windows, Mac and Linux, and in the [browser](https://pywel-codex.github.io/) for PS5, Xbox, GeForce NOW and phones.

[![Download for Windows](https://img.shields.io/badge/Windows-Download%20setup.exe-c8402f?style=for-the-badge&logo=windows)](../../releases/latest)
[![Linux / Steam Deck](https://img.shields.io/badge/Linux-tar.gz-d4a64a?style=for-the-badge&logo=linux&logoColor=white)](../../releases/latest)
[![Mac](https://img.shields.io/badge/Mac-dmg-6d6f76?style=for-the-badge&logo=apple&logoColor=white)](../../releases/latest)
[![Web version (phone, PS5, Xbox)](https://img.shields.io/badge/Web-iPhone%20%C2%B7%20Android%20%C2%B7%20PS5%20%C2%B7%20Xbox-3d6b78?style=for-the-badge&logo=googlechrome&logoColor=white)](https://pywel-codex.github.io/)

<img src="docs/screenshots/demo.gif" width="860" alt="Pywel Codex demo">

[What's new](#whats-new-in-37) · [Install](#install) · [Bring your save](#bring-your-save) · [Screens](#screens) · [Privacy](#privacy-and-safety) · [FAQ](#faq)

<sub>made by <b>Nicknrss</b></sub>

</div>

> A fan project, inspired by [Hyrule Tracker](https://github.com/jv-prado/hyrule-tracker). Not affiliated with Pearl Abyss.

## What's new in 3.7

- **Portable version for Windows.** A folder you extract anywhere, with no installer. Your settings and marks stay inside it. [How to use it](#windows-portable-no-installer).
- **48 chests of the Great Ocean expansion** were missing from the map. They are there now, and the ones you open are read from your save.
- **Gear on the map can be marked as owned**, from its card. What your save shows you holding is marked by itself.
- **The website has a new address:** [pywel-codex.github.io](https://pywel-codex.github.io/). The old one takes you there, with the progress you kept in the browser.
- **Gold and silver veins on the map.** All 22, in a layer of their own. The ones you have found are marked from your save.

Since 3.0:

- **More is read from your save.** Opened chests, sealed artifacts, Abyss Nexuses and most grottos are marked by themselves.
- **69 step-by-step guides** for the ancient ruins, mazes, sanctums and Ocean Ruins. Solutions stay hidden until you open them.
- **Community.** Send places, guides and notices from the app or the website. Each one is reviewed before it goes online.
- **Kliff, Damiane and Oongka** are each shown on the map, and you choose who to follow.
- **Did the game close by itself?** Settings shows how your last game sessions ended, with a report ready to send.
- **Game Pass, Mac and Linux** fixes, and quests checked against the game files so they point to the right place.

If Pywel Codex helps you, **leave a star** at the top of this page: it helps other players find it.

Every change is in the [releases](../../releases).

## What you can do

- **See what is left on the map**: chests, ruins, wanted criminals, quests and more in 30+ categories, with your character where you last saved.
- **Follow any quest step by step**: who to talk to, what to do, where to go and what unlocks it.
- **Plan your 100%**: story, factions, challenges, exploration and the journal, with the base game and the DLC counted apart.
- **Get all 41 achievements**: the missable ones come first, each with the steps you still need.
- **Solve every puzzle**: 69 step-by-step guides for ancient ruins, mazes, sanctums and Ocean Ruins, with the solution hidden until you open it.
- **Share what you find**: send places, guides and notices to the Community page. Each one is reviewed first.
- **Look up anything**: items, characters, places, quests and shops, by their name in any of the game's languages.
- **Build a set**: compare weapons, armor and runes, let the app pick the best pieces and see where to get each one.
- **Play with the overlay**: the tracked quest and what is near you, on top of the game.
- **Choose who to recruit**: the Honorary Greymanes, with their work skills, your Trust and where to find them.
- **Mark progress by hand**: on PS5 and Xbox, a short questionnaire sets you up and you tap what you finish.

## Three ways to use it

| | Windows / Mac / Linux app | Web version | Phone connected to the PC app |
|---|---|---|---|
| **Best for** | PC and Mac players | PS5, Xbox, GeForce NOW, or no PC nearby | A second screen while you play on PC |
| **Progress** | Read from your save | Read from a save file you choose, or marked by you; kept on the device | Comes from the PC |
| **Map, 100% guide, items, achievements** | Yes | Yes | Yes |
| **Overlay on the game** | Windows and Mac (a separate browser window on Linux) | No | No |
| **Get it** | [Download](../../releases/latest) | [Open the site](https://pywel-codex.github.io/) | *Settings → Open on your phone* |

<div align="center">
<a href="https://pywel-codex.github.io/"><img src="docs/screenshots/web-phone.png" width="760" alt="Web version on a phone: home, map and the 100% guide"></a>
<br><sub>The <a href="https://pywel-codex.github.io/">web version</a> on a phone. Nothing to install, and you can add it to your home screen.</sub>
</div>

## Install

### Windows
1. Download **`PywelCodex-Setup.exe`** from [Releases](../../releases/latest) and run it. Pick your language at the top of the window: the installer and the app use it.
2. It installs for your user only (no administrator prompt) and creates shortcuts in the Start menu and, if you want, on the desktop.
3. On first launch the app reads the game files and draws the map. This takes a few minutes with the game closed, and only happens again when the game or the app needs it.

To uninstall, use Windows *Settings → Apps*. Your saves are never touched.

### Windows, portable (no installer)
1. Download **`PywelCodex-Portable.zip`** from [Releases](../../releases/latest) and extract the whole folder anywhere you like, for example in Documents or on a USB drive. Do not put it in the game's folder or in *Program Files*.
2. Open `PywelCodex.exe` inside it.

It is the same app. It makes no shortcuts and no entry in Windows' list of apps, and keeps your settings, marks and map in the folder `data`, next to the program. Updates are installed in the same folder. To remove it, close the app and delete the folder. It starts with its own settings. To bring the marks you made by hand in the installed app, close both and copy `manual.json` from `%LOCALAPPDATA%\PywelCodex` to `data`.

### Mac
1. Download **`PywelCodex-macOS-AppleSilicon.dmg`** (M1 or newer) or **`PywelCodex-macOS-Intel.dmg`** from [Releases](../../releases/latest), open it and drag *Pywel Codex* to *Applications*.
2. The first time, macOS blocks it, because the app does not have Apple's paid signature. Open *System Settings → Privacy & Security* and click **Open Anyway**.

The app finds the save of the Steam and the App Store version by itself. If it cannot read the Mac game's own files, it takes the guide and the map from the web version. The Mac app is new in 3.0 and was tested on Macs without the game, so please [open an issue](../../issues) and say how it went.

### Linux / Steam Deck
```sh
tar xzf PywelCodex-linux-x86_64.tar.gz
cd PywelCodex && ./install.sh      # adds "Pywel Codex" to the menu
```
The app finds the game in your Steam libraries (Flatpak included) and the save inside the Proton prefix (`steamapps/compatdata/3321460`). On Linux it opens in your default browser; to quit, use **Settings → Quit Pywel Codex**. To remove it: `./install.sh --remove`.

### Updates
When it starts, the app checks GitHub for a new version and installs it on its own (on Windows and Linux), never while the game is running. You can turn this off in **Settings → Updates**.

## Bring your save

| You play on | What to do |
|---|---|
| **Steam, Epic or Game Pass on PC, or Mac** | Nothing: the app looks for your save by itself. If it does not find it, set **Settings → Save folder** to any folder that has your saves inside. |
| **GeForce NOW** | Download the save from Steam Cloud: [see below](#geforce-now). |
| **Xbox** *(experimental)* | In the app, *Settings → Bring my save from Xbox*. You sign in on Microsoft's site. |
| **PS5** *(experimental, Windows app)* | In the app, *Settings → Bring my save from PS5*: [see below](#save-from-your-ps5). |
| **No save at hand** | Answer the short questionnaire and tick things off as you go. |

### GeForce NOW
The game runs on NVIDIA's servers, so the save is not on your computer. Steam keeps a copy in its cloud:
1. Open the [Steam Cloud page of Crimson Desert](https://store.steampowered.com/account/remotestorageapp/?appid=3321460) and sign in.
2. Download the newest `save.save` (not `lobby.save`).
3. In the [web version](https://pywel-codex.github.io/) or in the app, open *Settings → Use my save file* and choose it. The app also picks it up from your Downloads folder while that window is open.

Do it again whenever you want to update your progress. In the web version the file is read on your device and is not sent anywhere. This is for the game bought on Steam; Epic has no page to download saves.

### Save from your PS5
1. Keep the PS5 on and on the same network as the PC (no guest Wi-Fi or VPN), with the game closed.
2. In the Windows app, open *Settings → Bring my save from PS5* and sign in to GarlicSaves with the code shown.
3. First time only: on the PS5, open *Settings → System → System Software → Data Transfer* and choose **Pywel Codex**. The PS5 says it can't transfer; that is expected, the pairing is done.
4. When the app asks, press the PS5's power button briefly. The saves come over, the PS5 restarts by itself and your progress shows up in the app.

This is the same method [Save Garage](https://github.com/NotHGM/save-garage) uses for another game. Pywel Codex only brings the save to the PC: it never sends one back to the console. It was tested against a simulated PS5, not yet on a real one with Crimson Desert, so please [open an issue](../../issues) and say how it went.

## Screens

<table>
<tr>
<td width="50%"><img src="docs/screenshots/home.png" alt="Home"><br><sub><b>Home</b>: your progress, latest achievements, play time and last save.</sub></td>
<td width="50%"><img src="docs/screenshots/map.png" alt="The game's map"><br><sub><b>The game's map</b>: the in-game look, with only what you have left.</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/veins.png" alt="Gold and silver veins"><br><sub><b>Gold and silver veins</b>: all 22, with the ones you have found marked.</sub></td>
<td width="50%"><img src="docs/screenshots/guides.png" alt="Puzzle guides"><br><sub><b>Puzzle guides</b>: what you need, the reward and a hidden solution.</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/quest.png" alt="Quests"><br><sub><b>Quests</b>: step by step, with finished steps checked and the next one highlighted.</sub></td>
<td width="50%"><img src="docs/screenshots/board-quests.png" alt="Board quests"><br><sub><b>Board quests</b>: what your region still has for you to pick up.</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/community.png" alt="Community"><br><sub><b>Community</b>: places and guides sent by players, each one reviewed.</sub></td>
<td width="50%"><img src="docs/screenshots/challenges.png" alt="Challenges"><br><sub><b>Challenges</b>: grouped by type, with a trophy on those that count toward an achievement.</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/greymanes.png" alt="Honorary Greymanes"><br><sub><b>Honorary Greymanes</b>: work skills and ranks, your Trust and where they are.</sub></td>
<td width="50%"><img src="docs/screenshots/save-file.png" alt="Use my save file"><br><sub><b>Your save file</b>: for GeForce NOW or a computer without the game.</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/items.png" alt="Items"><br><sub><b>Items</b>: every piece of gear, its stats and who can use it.</sub></td>
<td width="50%"><img src="docs/screenshots/set-builder.png" alt="Set builder"><br><sub><b>Set builder</b>: the best pieces for a character, with the totals.</sub></td>
</tr>
</table>

<details>
<summary><b>More screens</b></summary>

<table>
<tr>
<td width="50%"><img src="docs/screenshots/roadmap.png" alt="100% roadmap"><br><sub><b>100% roadmap</b>: how far you are in each area and an efficient order.</sub></td>
<td width="50%"><img src="docs/screenshots/factions.png" alt="Factions"><br><sub><b>Factions</b>: one card per kingdom, as in the game's journal.</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/explore.png" alt="Exploration"><br><sub><b>Exploration</b>: everything there is to find, with how much you have of each kind.</sub></td>
<td width="50%"><img src="docs/screenshots/achievements.png" alt="Achievements"><br><sub><b>Achievements</b>: missable ones first, with what is left for each.</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/search.png" alt="Search in any language"><br><sub><b>Search in any language</b>: typed in Japanese, answered in English.</sub></td>
<td width="50%"><img src="docs/screenshots/themes-and-language.png" alt="Themes and language"><br><sub><b>Themes and language</b>: eleven palettes, each in dark and light.</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/map-abyss.png" alt="The Abyss"><br><sub><b>The Abyss</b>: its own map layer, with chests, gates and islands.</sub></td>
<td width="50%"><img src="docs/screenshots/map-islands.png" alt="Great Ocean"><br><sub><b>Great Ocean</b>: the expansion's islands and ports.</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/overlay.png" alt="Overlay" width="300"><br><sub><b>Overlay</b>: a small map and what is near you, on top of the game.</sub></td>
<td width="50%"><img src="docs/screenshots/questionnaire.png" alt="PlayStation and Xbox"><br><sub><b>PlayStation and Xbox</b>: a short questionnaire builds your progress without a save.</sub></td>
</tr>
</table>

</details>

## Languages

The whole app and the site are in **15 languages**: menus, written tips, quests, items, places, characters and map names, with the game's own terms in each language:

English · Português (Brasil) · Español (España) · Español (México) · Français · Deutsch · Italiano · Polski · Русский · Türkçe · 日本語 · 한국어 · 简体中文 · 繁體中文 · العربية

Change it in **Settings → Language**. Found a phrase that sounds wrong in your language? [Open an issue](../../issues) and say how it should read. Search accepts names in all 15 languages, whichever one you use.

## Every feature in detail

<details>
<summary><b>Open the full list</b></summary>

| | |
|---|---|
| **Reads your save** | Finds your most recent save (Steam, Epic or the Xbox app on PC) and re-reads it every time the game saves. The few categories the game does not record are listed in the [FAQ](#faq). |
| **Tracked quest** | The quest you follow in the game sits at the top. When you switch quests, its guide opens on its own, with the current step highlighted and a map of where to go. |
| **The game's map** | Looks like the in-game map: pale land, blue rivers and lakes, a teal sea, grey off-limits land, and thin outlines of kingdoms, territories and sea areas. It is drawn on your PC from the game's own textures and region bitmap, in high resolution (2 world units per pixel at full zoom), with vector borders that stay sharp. The expansion's islands sit where the game draws them, each with its points. 30+ categories with the game's own icons, *All / Left / Done* filters, and your character always on top. |
| **Smooth map** | Icons are laid out once per zoom level, so they no longer flicker while you pan. Tiles for the next zoom level are fetched in the background. |
| **Board quests** | Wanted posters and every other quest of the same kind (picked up from a board or an NPC), listed whether or not you have picked them up yet, each with its state from your save: still waiting for you, in progress, or done. When your region has some you have not picked up, the map tells you and shows them. |
| **The Abyss** | The upper layer as in the game: the pale mist with the hexagon grid, the Abyss trails, the Abyss Islands and the 70 Abyss chests. The map switches on its own when you go up to the Abyss and when you come back. |
| **Chests** | Every chest the game places in the world, read from each area's level files: world and cave chests, Abyss chests and camp reward chests. |
| **Full map or by progress** | Your choice: the whole map, or only what you have visited, with the rest greyed out as in the game (read from the map fog in your save). |
| **Suggestions from the quest** | If the tracked quest is about wanted criminals, treasure, ruins, labyrinths…, the map and the overlay list the nearest ones of that category first, with a direction arrow and distance. |
| **100% guide** | Route, story, factions, challenges, exploration, the journal and every quest, all in one place. For each one, what is left and where it is. The base game's 100% and the overall 100% (with the story DLC) are shown apart. |
| **Every step explained** | Each quest says who to talk to, which item or animal is involved, where the race or minigame takes place and roughly where each step happens, read from the steps' own objectives in the game data. Quests you have not found yet say how they start, and mini-games list the tracks and places where they are played or taught. |
| **Prerequisites** | When a quest (or one of its parts) only unlocks after other quests, the guide lists them with a link and a check mark, and the quest list shows a lock until they are done. |
| **Like the game's screens** | Factions, challenges, exploration and the journal laid out like the game's journal, with the game's own pictures on every card. Factions open on one card per kingdom (Greymanes, Hernand, Demeniss, Delesyia, Pailune, Crimson Desert, the Great Ocean DLC, others); click one to see its factions, with the same step count the game shows. Point at any card to get a quick look at what is inside, and a Back button with the path you took (Guide › Factions › Pailune) takes you back to where you were, at the same scroll position. The Greymanes keep the game's own tabs (Scattered Embers, Sunrise Lands, Greymane missions and the DLC's Charting the Unknown). Endless missions, like the Pailune refugee rescue, are marked ∞ and don't count. |
| **Where to get it** | Each journal entry says where it is: the places its character or creature spawns (from the game's spawn tables), the map place it names, the quest that rewards it or the quest it appears in, with a map button and a link to that quest's guide. Every challenge part says what to do (for example *hit enemies 30 times with Meteor Kick within 3 minutes*) and where. When the game gives no exact spot, the guide says so and shows the area. |
| **All quests** | Every quest in one list, inside the guide with its side panel. Each state has its own icon (tracked, in progress, not started, locked, done), with counters you can tap to filter and the quests nearest to you first. |
| **Search** | Look up anything: an item, blueprint, mount, character, place, quest or shop, with where it is and how to get it. Type the name in any of the game's 15 languages (English, Japanese, Portuguese…) and get the result in yours. Every kind of shop (taverns, stables, saddleries, blacksmiths…) is listed with the towns that have one, nearest first. |
| **Items and set builder** | Every weapon, armor, shield, accessory, rune, mount and home decoration read from the game, with its in-game icon (DLC items included), which characters can use it (Kliff, Damiane, Oongka, read from the game's equip rules) and a side-by-side view per character: stats at each enhancement level, armor sets, best-in-slot sorting, where to get each piece (blueprint, quest reward, location) and a set builder with runes per socket. |
| **Dyes** | Every dye colour with its real shades read from the game (including black), every dye recipe, which dyer applies it, the dye houses on the map and what you have already discovered. |
| **My destinations** | Mark any point as a destination, or right-click the map to add your own named point of interest: it shows on the map and the overlay, with distance and direction. Search lists them as cards: your own points with the name you gave them, map points with what they are. The game itself is never touched. |
| **Map that explains itself** | Click any icon to read what it is and what you can do there, the quests that happen at that spot and a button to open their guide. Optional layers show where every weapon, armor, shield, accessory and rune comes from. |
| **Achievements** | All 41 Steam achievements, split into *In progress*, *To do* and *Unlocked*, with the icon, what to do and progress measured from the save. Missable ones come first in a compact two-per-row grid; open one to see why it is missable and every step still left, with its place on the map. Quests, challenges, exploration categories and factions that count toward an achievement show a trophy, and their page says which achievement and what to do. |
| **Home** | 100% progress, recent achievements with date and time, total play time and last session, plus the last save. |
| **22 themes** | Game menus, Graphite, Pywel Gold, Hernand Forest, Scarlet Desert, Great Ocean, The Abyss, Pailune Snows, Delesyia Sunset, Calphade Rose and Parchment, each in dark and light (or following the system). |
| **PlayStation and Xbox** | No save on the PC? The app runs a short questionnaire (story chapter, factions, challenges and trophies), and the 100% guide shows only what is left. The questionnaire goes quest by quest inside each faction and part by part inside each challenge (each labyrinth, each constellation, each Abyss Nexus), so a half-finished faction or challenge is no problem. After that, tap the circle of any quest or step, the map points and the achievements to check them off, from your phone too. On PC you can also correct what the save says: the app asks first and keeps your correction until you undo it. |
| **Save from the Xbox cloud** *(experimental, new in 2.2)* | Play on Xbox and don't have the game on PC? *Settings → Bring my save from Xbox* downloads your save after you sign in on Microsoft's site, and *I don't have the game on this PC* brings the guide and the map from the web version. From there, send it all to your phone. |
| **Save from your PS5** *(experimental, new in 2.2, Windows app)* | Play on PS5? *Settings → Bring my save from PS5* gets your save over your home network, with no USB drive and no jailbreak. It needs a free [GarlicSaves](https://garlicsaves.com) account: read [how it works](#save-from-your-ps5) first. |
| **Save file from anywhere** *(new in 3.0)* | On GeForce NOW, or on a computer without the game? Download your save from Steam's own Cloud page and give it to the app or to the web version: see [GeForce NOW](#geforce-now). |
| **Honorary Greymanes** | The 238 people the game's data lets join your camp at a festival: their fixed work skills and ranks (Smithing III, Farming II…) with a filter that puts the best first, your Trust with each, who is ready to recruit, who already joined, and where to find them when the data says so. |
| **Web version** | [pywel-codex.github.io](https://pywel-codex.github.io/): the whole app in your phone's browser (iPhone and Android), with no PC running. Ideal for PS5 and Xbox. Add it to your home screen and use it like an app. Progress is kept on the device, with a backup file. |
| **Smart zoom** | The button with the corners and the pin, on the map and on the overlay: you and your destination (the tracked quest, or the nearest point you marked) stay on screen, and the map zooms in as you get closer. Zoom by hand and it waits 15 seconds. |
| **Overlay pinned over the game** (Windows) | The overlay can lose its frame, turn see-through and let clicks reach the game; **Ctrl+Shift+F9** brings it back. Choose the opacity in its settings. Nothing is injected into the game, so it needs a window or borderless full screen, not exclusive full screen. |
| **Phone and overlay** | Open it on your phone over the local network with a QR code. The compact overlay sits on top of the game and follows your character. It puts the tracked quest first: the current step, its objectives, where to go and what comes next, then everything nearby. It never lets the map get too small, and you choose what it shows. |
| **Updates itself** | Each time it starts, the app checks GitHub for a new version and installs it on its own. |

</details>

## On your phone

**Without a PC:** open the [web version](https://pywel-codex.github.io/) on your phone. On iPhone, *Share → Add to Home Screen*; on Android, *⋮ → Install app*. It has the guide, the map and the achievements, and what you check off is saved on the device (export a copy in **Settings** to move it to another device). Once it has been opened, it works offline too.

**From your PC to the web version:** *Settings → Take my progress to the web version* opens the site with everything from your save already ticked, or saves it as a file. On a console, bring your save to the PC with the game's cross-save first (you need the game on PC too; on Xbox the digital copy includes it), save once, and keep ticking on your phone.

**With the PC on:** in **Settings → Open on your phone**, turn on *Local network access* and scan the QR code with a phone on the same Wi‑Fi. The phone only reads data and has its own theme and layers; it cannot change anything.

## Community

Players can send new places, step-by-step guides and notices from the app or the website (*Map → Mark on the map*, the *Community* page, or a right-click on the map). The form opens on GitHub, needs a free account, and asks for screenshots and whether there are spoilers. Every one is reviewed before it goes online. What is approved lives on the website (`docs/community`), and the app reads it from there, so it needs no update. Solutions stay hidden until you open them. All 37 ancient ruins, 4 mazes and 16 sanctums already have a guide in English and Portuguese, compiled from public guides that each one links to.

## Privacy and safety

- **Read-only.** Pywel Codex never changes the game or your saves.
- **Live position (Windows, off by default since 3.0).** To move your character on the map in real time, the app reads its position from the running game's memory. It opens the game with read-only access and never writes to it. It is the only feature that accesses the running game. Turn it on in **Settings → Follow the character in real time**; without it, the map uses the position from your last save.
- **Out of the game's way.** While the game runs, the app does not read the game's files or draw the map (it waits until you close the game), does not update itself, and reads a save only after the game has finished writing it, without locking the file.
- **The PC app downloads nothing from the game.** Texts, quests and the map are extracted from your own install, on your machine, and cached in `%LOCALAPPDATA%\PywelCodex` (Windows; the portable version uses its own folder), `~/Library/Application Support/PywelCodex` (Mac) or `~/.local/share/pywel-codex` (Linux). Only the web version, made for players without the game on a PC, publishes the ready-made catalog and map (`python -m pywel_codex.site`). No game files and no saves go into it.
- **Xbox cloud (only if you use it).** You sign in on Microsoft's own page; the app never sees your password. Microsoft has no official way for other apps to read these saves, so the app uses Minecraft's public sign-in id (that name may show on the page) and it may stop working at any time. It only sends read requests to Microsoft's servers and never changes or uploads a save. On Windows the sign-in is kept encrypted for your user; *Sign out* deletes it together with the downloaded saves.
- **PS5 save (only if you use it).** Your encrypted save, which contains your PSN account ID, is sent to GarlicSaves, a third-party service made by fans, and opened on a volunteer's console. The project is not affiliated with it and cannot guarantee what is done with that data. Only Crimson Desert saves are sent. Your PSN password is never asked for, and no save on the PS5 is changed.
- **No game on this PC (only if you turn it on).** The app then downloads the guide data, the map and the pictures from the project's website.
- **Other devices (only if you turn it on).** With *Settings → Let other devices control this PC*, a device that scanned the QR code can change the page, the map and a few display settings of this app, nothing else on the PC. The same key lets it download a copy of your save. It travels over your home network without encryption, so use it only on a network you trust. Turning control off cancels every key.
- The built-in server only answers your own computer, and only accepts changes from the app's own pages. Network access is optional, read-only, and can be turned off at any time.
- Play time and library art come from Steam's local files. Achievement icons come from Steam's public CDN.

## FAQ

**An antivirus or VirusTotal says it is a virus.** It is a false alarm. The app is made in Python and packed with PyInstaller, and it has no paid digital signature, so a few engines (SecureAge and, at times, Microsoft's on VirusTotal) flag it without knowing what it does. The code is all here to read, and the Windows installer's SHA-256 is next to the file on the [release page](https://github.com/Nicknrss/pywel-codex/releases/latest). Download it only from there. If you prefer not to install anything, use the [web version](https://pywel-codex.github.io/).

**My game closes when the app is open.** Update to 3.0 or newer. Older versions read the game's files with up to 7 GB of memory, even with the game running, and could hold a save file open at the moment the game was replacing it. Both are fixed, and live position is off unless you turn it on. Since 3.7.1, it also turns itself off after the game crashes with it on. A few players still report it, and the cause has not been found. Settings shows how your last game sessions ended and prepares a report you can read before sending: please send it if it happens to you.

**Does the map show gear and random events?** Gear, yes: turn on the optional gear layers. Random events, not yet: the game files have no fixed points for them. If you know a reliable source, open an *issue*.

**Only a few wanted criminals showed up before.** Older versions only read three of them. Wanted posters and the other quests of that kind are now read from the game files, whether or not you have picked them up. Posters hang on the notice boards of each region's towns and villages: take one, and the hunt shows up as in progress.

**The app does not find my save (Epic, Game Pass).** Set **Settings → Save folder** to any folder that has your saves inside. If you used *Use my save file* before, also set *Settings → Save* to *Automatic (latest)*. Support for these stores was tested with sample folders only, so if yours is still not found, please [open an issue](../../issues) with the path of the folder. Without Steam, achievements are worked out from your save, and you can mark the others by hand.

**Something was not checked off.** Chests, sealed artifacts, Abyss Nexuses, gold and silver veins and 58 of the 71 grottos are read from your save. For the rest, such as mines and the other 13 grottos, the save shows nothing we can use: click the place on the map and choose *Mark as done*. If something you finished stays open, use *Report a mistake* on its card.

**Does it work for PlayStation or Xbox players?** Yes. On Xbox the app can download your save from the cloud (*Settings → Bring my save from Xbox*, experimental). On PS5 it can bring your save over your home network with the help of the GarlicSaves service ([how it works](#save-from-your-ps5), experimental). If you prefer, tracking is manual: when the app finds no save on the PC it runs a short questionnaire: which chapter you are on (or whether you finished the story), which factions and challenges you completed and which trophies you have. From then on the 100% guide shows only what is left, and you check off the rest by tapping quests, map points and achievements. You can also open it on your phone on the same network and check things off there. Without a PC, use the [web version](https://pywel-codex.github.io/) right on your phone. To switch between save and manual tracking, go to **Settings → PlayStation and Xbox**.

**I changed the game's language.** Change it in **Settings → Language**. The app re-reads the game's texts in the new language.

## For developers

<details>
<summary><b>Run from source, build and test</b></summary>

```sh
git clone https://github.com/Nicknrss/pywel-codex && cd pywel-codex
python -m venv .venv && .venv/bin/pip install -e .      # Windows: .venv\Scripts\pip
.venv/bin/python -m pywel_codex                         # --browser opens it in a browser
```
Requires Python 3.11 or newer. On Windows you can also start it with `Pywel Codex.bat`. To build the Windows installer and the portable version, run `.\build.ps1`.

```sh
python -m pytest
```
GitHub Actions runs the tests on Windows, Linux and macOS, and builds the Linux and Mac packages for each release.

Updates use GitHub's public API. For a private copy of the repository, set the `PYWEL_GITHUB_TOKEN` environment variable to a read-only token.

</details>

<details>
<summary><b>Where each part lives</b></summary>

| Part | File |
|---|---|
| Reading the `.pamt/.paz` packages (ChaCha20 + LZ4) | `pywel_codex/gamefs/` |
| Static tables and `.paloc` texts | `pywel_codex/gamefs/tables.py` |
| Catalog (quests, objectives, factions, journal, places) | `pywel_codex/data/extract.py` |
| Save: decryption, LZ4 and the reflected format | `pywel_codex/save/reader.py` |
| Player progress | `pywel_codex/save/progress.py` |
| 100% rules and achievements | `pywel_codex/compute.py` |
| Other PC stores: Epic and the Xbox app | `pywel_codex/stores.py` |
| Saves from the Xbox cloud | `pywel_codex/xbox.py` |
| Saves from a PS5 | `pywel_codex/ps5.py` and `ps5helper/` (a separate program, GPL-3.0) |
| Steam achievements and state | `pywel_codex/steam.py` |
| Map (SDF layers, the region bitmap and the Great Ocean correction, since the texture stores it scaled up) | `pywel_codex/mapgen.py` |
| Manual tracking (questionnaire, PlayStation and Xbox) | `pywel_codex/manual.py`, `pywel_codex/web/manual.js` |
| Chests (read from each area's level files) | `pywel_codex/data/points.py` |
| Wanted criminals and board quests (routes from the game's sequence paths) | `pywel_codex/data/points.py` |
| Map icons (cut from the game's UI atlases) | `pywel_codex/icons.py` |
| Map fog (what you have visited, from the save) | `pywel_codex/save/progress.py` |
| Web version (static PWA: the same app without the PC) | `pywel_codex/site.py`, `pywel_codex/web/static.js` |
| Local server + live events | `pywel_codex/server.py` |
| Updates (GitHub Releases) | `pywel_codex/updater.py` |
| Windows installer | `installer/`, `pywel_codex/winsetup.py` |
| Portable version | `tools/portable.py`, `pywel_codex/portable.py` |
| Interface | `pywel_codex/web/` |
| Interface texts in the other 13 languages | `pywel_codex/web/lang/` |
| Written guides (achievements, route, factions) | `pywel_codex/guides/` |

</details>

## Credits and license

Made by **[Nicknrss](https://github.com/Nicknrss)**.

MIT, except the separate PS5 program in [`ps5helper/`](ps5helper), which is GPL-3.0. See [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Where some of the people who can join the camp stand comes from the players of the [Greymane Atlas](https://greymane-atlas.netlify.app). Uses Leaflet, qrcode-generator, pywebview, NumPy, Pillow and cryptography. Crimson Desert is a trademark of Pearl Abyss Corp.
