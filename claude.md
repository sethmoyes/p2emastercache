# Pathfinder 2e Campaign Tools - Project Guidelines

## Project Overview
Campaign tools for the Abomination Vaults adventure path, set in Otari: a Flask
app (`avtools/web/app.py`) with GM, player and atlas pages, plus the
generators behind it. See `README.md` for running, deploying and the CLI tools.

## Major Refactor (October 2026)

The repo was restructured in October 2026: the code moved from `bin/` into the
`avtools` package, the web app was split into blueprints, a test suite was
added, and a lot of dead code, routes and data were removed. Paths, routes and
data sources from before then no longer exist. **Read
`.claude/refactor-2026-10.md` before changing anything**: an exhaustive record
of the review, every change, old-to-new paths, what was removed on purpose,
known gotchas, and the deployment steps that are still pending. It's
gitignored, so it exists only on the user's machine; if it's missing, ask the
user. Handoff prompts for follow-up work live next to it in `.claude/`.

## Sources of Truth

When two files disagree, this is the order that wins:

1. **`common/campaign-reference/floors/`** - room-by-room reference for every
   floor of Gauntlight Keep (rooms, creatures, DCs, NPCs, cross-floor links),
   from the book. It beats anything else in the repo, including the older
   `common/campaign-reference/etc/gauntlight_keep_levels.md`.
2. **`etc/floor_ecology.json`** - each floor's name and what actually wanders it
   (creatures, hazards, events), each entry citing its floor doc. The dungeon
   turn draws floor names, COMBAT and most ACTIVE_THREAT events from it. Don't
   restate floor ecology anywhere else; read it from here.
3. **Code defaults** - merchant rules live in `SETTINGS_SCHEMA` in
   `avtools/merchants.py`; the dice distribution lives in
   `get_category_from_sum` in `avtools/dungeon_turn.py`.
   This file describes them but the code is authoritative.

Data the tools read, in `etc/`:
- **`creatures.json`** - creature stats (level, HP, AC, attacks, abilities, AoN url).
  Names repeat across legacy and remaster entries; prefer looking a creature up
  by its AoN url.
- **`equipment.json`**, **`spells.json`** - shop stock
- **`dungeon_turn_events.json`** - OPPORTUNITY, COMPLICATION, DILEMMA and
  ACTIVE_THREAT templates. Templates with `"retired"` stay on file but never roll.
- **`floor_ecology.json`** - see above
- **`otari_shops.json`** - who runs each Otari shop, and their portrait (their own
  art, else a fitting Pathfinder NPC's from PathfinderWiki; Wrin's is cropped from
  the Ruins of Gauntlight cover into `static/art/portraits/`)
- **`talismans.json`** - talismans and fulu from AoN, for the talisman shop
  (`bin/data_management/fetch_talismans.py`; `equipment.json` has none)
- **`spoilers.json`** - items and spells AoN marks as Abomination Vaults spoilers;
  restocks leave them out (`bin/data_management/fetch_spoilers.py`)
- **`dieties.json`** - deities (read by the integrity checker)
- **`room_encounters.json`** - the creatures in each keyed room (A1-J20), by AoN
  page and count, for the combat tracker. Hand-built from the floor docs' "Creatures
  by room" tables (remaster stat block where AoN has one; `as` keeps the book's name;
  `unresolved` lists what AoN lacks or the captions garble). Floor docs win.
- **`conditions.json`** - every PF2e condition (remaster AoN IDs 58-99), what each does
  to a creature's numbers, and a `group` (combat, senses, dying, attitude, object)
- **`otari_people.json`** - who's who in Otari from the Player's Guide, for `/players/people`
- **`pathbuilder_items.json`** - rules text, traits and weapon/armor/shield numbers per
  item, for the shop pages' Pathbuilder export (`avtools/pathbuilder.py`); built by
  `bin/data_management/fetch_pathbuilder_items.py` from AoN

### Pathbuilder export (`avtools/pathbuilder.py`)
- Each shop page's "Add to Pathbuilder" button downloads the picked items (all by
  default) as a Pathbuilder 2e custom pack: `/players/shop/<slug>/pathbuilder.json`.
  Importing needs Pathbuilder's paid version; the dialog and `/players/pathbuilder`
  (`docs/PATHBUILDER_GUIDE.md`) say so.
- One pack ID for every shop and item IDs from the item's name, so re-importing
  updates instead of duplicating. Gear is category 8, shields -1, as in community packs.
- Scroll rules (one use when cast; Learn a Spell for spellbook and familiar casters,
  spontaneous casters only at level-up or retraining) are worded once in
  `avtools/items.py` (`SCROLL_CASTING`, `SCROLL_LEARNING`).

### Player tools (`avtools/web/players.py`, `static/css/players.css`)
- Every page outside the shops extends `players_base.html`: the Otari Market palette and
  band (`TOWN_VARS` from `themes.py`), a Main menu link, and the tool tabs (`town_tabs`).
- `/players/rules`: the threat bowl, the dice jar and exploration activities in pictures,
  with every number read from the code. `/players/guide` redirects there;
  `docs/DUNGEON_EXPLORATION_GUIDE.md` is the same rules in text for the GM's viewer: keep
  the two in step when the rules change.
- `/players/search`: every shop's stock in one search; a wishlist kept in the browser
  (`static/js/wishlist.js`, also starred on shop pages); `/players/pathbuilder.json`
  exports picks from several shops as one pack.
- `/players/table`: the threat bowl at a glance (linking to `/players/dungeon`) or the
  dice jar, a toggle kept per phone (bowl by default), and initiative, polled live. Each
  monster shows an original pixel face (`face()` in `players_table.js`) that gets bloodier
  every 25% of HP lost (`health()` in `players.py`), never its numbers.
- `/players/conditions`, `/players/people`: references; people notes stay in the browser.

Lore that isn't data (the Player's Guide, the Inner Sea gazetteer, the older
floor overview) lives in `common/campaign-reference/etc/`.
- **`maps.json`**, **`*_locations.json`** - the atlas

## Generation Rules

### Merchants (`avtools/merchants.py`)
Defaults (all adjustable from the GM page's Restock panel):
- Shops: 9-45 common, 3-9 uncommon; 6 random shops get a rare item
- Otari Market: 60-150 common, 15-45 uncommon, 3-9 rare
- Equipment max level: party level + `item_level_offset` (default 0)
- Spell max rank: party level
- Potions: 9-18 per shop at party level - 3 or higher (min level 1), at least
  one Spell Slot Restoration Potion
- Traveling merchants: written to `gm/traveling_merchant_N.md`; a restock
  replaces the whole set
- The Knotted Charm (Krev's talisman shop, party 2 only): off by default. With
  `talisman_shop` on, every restock stocks it (12-24 common, 4-9 uncommon, 0-1
  rare talismans up to the max item level, plus talisman cords and potions);
  with it off, a restock deletes its file and `/players` stops listing it. The
  shop and Ostrin Vael are invented for this campaign, not from the books. Its
  file is git- and docker-ignored so it only ever exists on the server that
  opened it.
- Left out of the campaign: spoilers (`hide_spoilers`, on by default, reads
  `etc/spoilers.json`) and the GM's "Never stock these" list (`excluded_items`)
  are dropped from every shop, scroll list, talisman list and traveling merchant
  on the next restock. The server keeps the last restock's settings in
  `DATA_DIR/state/restock_settings.json` and shows them to the GM only (the list
  itself can spoil).
- Always in stock: a shop's `always_stocked` items are listed once, Unlimited,
  outside the random roll. Crook's Nook: Thieves' Toolkit (Replacement Picks) at
  3 sp (AoN's price; `equipment.json` wrongly says 3 gp).

### Dungeon Turn (`avtools/dungeon_turn.py`, `avtools/ecology.py`)
- 5d20. Extreme rolls (5-15, 90-100) are always combat at a Severe or Extreme
  budget; they come up about once in 530 rolls.
- Any other roll: 50% quiet passage; otherwise 5-44 and 63-89 are COMBAT or
  ACTIVE_THREAT, 45-62 are OPPORTUNITY, COMPLICATION or DILEMMA.
- Combat comes from `floor_ecology.json`, scaled with the PF2e XP budget (Low on
  normal rolls) by party level and party size.
- Boss NPCs and unique named entities never appear as random encounters.
- Hazards vs creatures: sinkholes, traps, wards, manifestations, effects = hazards.

### Threat Bowl prototype (`avtools/threat.py`, `avtools/web/threat.py`)
An alternative to the dice jar, run on phones; the jar still works alongside it.
- `/gm/threat` (GM login) and `/players/dungeon`. State in `DATA_DIR/state/threat.json`;
  floor, party and Prepared tokens come from the GM session, and every card
  revealed (and search find) goes into the session's roll history.
- Beads: +1 per 10 minutes, +2 for noise; the bowl holds 12 and the rest spill.
- The GM page sets the party's floor, level and size (the GM session, shared with `/gm`).
- The GM spends beads on fixed abilities (`ABILITIES`, no drawing): complication
  3, dilemma 3, threat 5, fight 8 (Low), big fight 12 (Moderate). Each deals an
  event from the party's floor out of the whole pool (`threat.candidates`): fights
  from the floor's ecology sized by the XP budget; threats from its hazards/events
  (70%) or ACTIVE_THREAT templates; complications, dilemmas and opportunities from
  the templates. A shuffle bag per floor and type (`state['used']`) deals each once
  before any repeat; templates and hazards more than `LEVEL_REACH` (3) levels above
  the party are left out. The GM tiles show the pile size and how many are unseen.
- A played card is INCOMING first: players see its kind and its Sign, a clue to what
  this particular event is (the floor entry's `sign` in `floor_ecology.json`, or the
  template's `sign` in `dungeon_turn_events.json`). Every floor entry and every live
  complication, dilemma and threat template has its own; new events need one
  (`tests/test_threat.py`). A sign is a sound, track or smell, never the thing itself or
  the title. Then the GM reveals it, then marks it done.
- Prepared tokens buy `TOKEN_USES`, one list rendered on both screens: remove a
  bead (1); sneak past an incoming card (ALL the party's tokens, at least `SNEAK_MIN` = 4:
  the counterspell); downgrade an incoming card (2, once per card: it becomes the
  ability before it in `ABILITIES`, a big fight keeping its creatures at a Low budget;
  a complication fizzles out); find an opening (1: draw an
  OPPORTUNITY from the floor). There is no search roll.
- Players earn tokens themselves (`EARN_WAYS`, the rules from
  `docs/DUNGEON_EXPLORATION_GUIDE.md`: Scout, Cover Tracks, Track, Tactical Preparation
  (+1 bead), Thorough Analysis, Information Gathering), up to 9. The log names the player.
- Players can send only `threat.PLAYER_OPS` (the token uses and `earn`), and only while
  the GM has opened the table. 3-7 phones at once: every player move carries
  `tokens_seen`, and a stale count gets a 409 with the fresh view, so simultaneous taps
  never double-spend. Players clear revealed cards and openings on their own phone only.
  Players never see GM notes, stats or an unrevealed card's title; they do see `ABILITIES`
  (what beads buy).
- The player page is picture-first (a ring of beads, big icon alerts, big buttons);
  see the `ui-ux` skill before restyling it.
- `/gm/events` (`events_gm.html`, `static/js/events_gm.js`): the event viewer. Every card
  the bowl can deal (`threat.catalog()`: ecology entries and live templates, with the
  shuffle-bag ids, so it shows what's been dealt) from `GET /api/threat/events` (GM login:
  it carries GM notes). Search, filter and sort run in the browser; filters live in the URL.
  `tests/test_threat.py` keeps the catalog equal to what `candidates()` can deal.

## Important Rules

### Character Encoding
- ASCII only in generated text and script output: use OK/X, not check marks, and
  `<=`/`>=`, not their Unicode forms. Unicode breaks Windows consoles.

### Data Integrity
- DO NOT run data integrity scripts - the user has them running in other windows.
  Check before rewriting `equipment.json`, `creatures.json` or `dieties.json`.
- Use JSON parsing instead of markdown parsing when possible.

### Documents
- **NEVER create summary documents** - summarize work in chat only.
- No SUMMARY.md, STATUS.md, CHANGES.md, or similar files.
- The exception is the user-requested agent notes in `.claude/` (gitignored):
  `.claude/refactor-2026-10.md` and handoff prompts. Keep them accurate if you
  change what they describe.

### Named Enemies
- Don't use named enemies (Cratonys, Khurfel, Urthagul, and the like) as
  incidental encounters. They are either already dead from earlier play or need
  to be met through the adventure's own story. Use them in lore, flavor and GM
  notes, or when an event specifically leads to meeting them as a designed
  encounter.
- The two parties share one event deck at different points in the story, so no
  event may need a named NPC alive or a quest still open. Text the table sees
  uses the generic member of the faction ("the morlock king", "an outcast
  ghoul", "the Mud Lickers' boss"); GM notes may name the canon NPC and say what
  happens if they're gone. `tests/test_data.py` checks the table-facing fields.
- Events happen in passing: never move the party into, or assume it stands in, a
  keyed room. Something from a keyed room may reach the whole floor (a Gauntlight
  surge, drifting spores, a sound).
- Every confirm, alert and prompt uses `static/js/dialog.js` (`uiConfirm`,
  `uiAlert`, `uiPrompt`), styled by the page's own tokens; never the browser's.

### Creature Encounters
- Use exact creature names from `creatures.json`, with counts and level:
  "1d3 Ghouls (Level 1)" not "some ghouls".
- Every creature reference carries stats copied from `creatures.json` and its
  AoN url; never invent abilities or stats.

## Dungeon Turn Mechanics

### Time and Movement
- **Moving between floors**: 10 minutes (ADD 1 DIE TO JAR)
- **Exploring within a floor**: varies by action (see each event's time cost)
- **Resting**: short rest (10 min) = 1 die. A night in a barricaded room takes 4 beads out of the threat bowl
  (GM-only "Slept overnight"); back in Otari the GM empties the bowl ("Empty bowl", op `reset`)

### Dice Jar
- Each die in the jar is 10 minutes of dungeon time.
- Roll 5d20 to see what happens.

### Prepared Tokens
Some events grant "Prepared" tokens for efficient preparation:
- **Cost**: ADD 1 DIE TO JAR (10 minutes to prepare)
- **Benefit**: the next time you would add dice, spend the token to add 1 fewer
  (minimum 0)

## Event Writing Philosophy

Generic events ("A creature attacks", "You find supplies") are useless at the
table: the GM has to improvise everything. Every event should be something the
GM can run straight off the card.

1. **Know the floor.** Read its floor doc in `common/campaign-reference/floors/`
   and its entries in `floor_ecology.json`: who lives there, who they serve, what
   they're doing right now.
2. **Use real creatures** with stats and AoN links from `creatures.json`.
3. **Give it faction context.** Every creature serves someone (mitflits and the
   "Sky King", morlocks and the "Ghost Queen", Jafaki's seugathi, Urevian's
   devils, Khurfel's urdefhan).
4. **Make mechanics explicit.** "DC 19 Perception or they get a surprise round",
   not "they might surprise you". "1d3+1 morlocks arrive in 2 rounds", not "some
   enemies arrive".
5. **Make choices cost time.** DILEMMA options say what they do to the jar:
   "REMOVE 1 DIE", "ADD 1 DIE (20 minutes)", "NO DICE ADDED".
6. **Write GM notes** with the floor, faction ties, tactics, consequences, and
   what it hints at.
7. **Respect the fixed map.** Don't teleport the party into a keyed room; events
   happen in passing, between rooms.

### Flavor
- Small discoveries: a single cushion, a tool, a stain, a sound.
- Not full rooms or major plot points. Prompt questions, don't answer them.
- GOOD: "A single leech crawls across the floor. Where did it come from?"
- BAD: "A ritual vat filled with thousands of leeches for transformation"

### Combat Tracker (`/gm/combat`, `avtools/combat.py`, `avtools/aon.py`)
- Rules live in `avtools/combat.py` (`apply(state, op)`); the web layer is
  `avtools/web/combat.py`. The party and the fight are saved in
  `DATA_DIR/state/heroes.json` and `state/combat.json`, so they survive deploys.
- Monster d20s use `secrets.randbelow(20) + 1`: every face exactly 1 in 20. Keep it
  that way; never `Math.random` or modulo tricks.
- Ties go to the monsters (PF2e), then the higher modifier; the GM can reorder.
- Stats come live from AoN's search index (`aon.creature`), cached in
  `DATA_DIR/cache/aon/`; with AoN down it falls back to the cache, then
  `creatures.json`. Heroes get initiative only: players track their own HP.

## File Structure

```
avtools/            the package: dungeon turn, floor ecology, merchants, NPCs, hazards, data loading
avtools/web/        Flask app, templates, static assets
tests/              pytest suite (pip install -r requirements-dev.txt && pytest)
bin/maps/           atlas tooling
bin/data_management/ AoN integrity checker
etc/                data the tools read
players/            Otari shop inventories
gm/                 traveling merchants, GM quick reference, 2d20 overland table
docs/               player-facing exploration guide
common/             reference from the GM's campaign repo (floor docs win)
```
