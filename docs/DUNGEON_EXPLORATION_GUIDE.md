# Dungeon Exploration Guide

Players see these rules as pictures at `/players/rules` (How the dungeon works). This is
the same thing in text, for the GM's document viewer. The numbers come from the code:
the bowl from `avtools/threat.py`, the jar from `avtools/dungeon_turn.py` and
`avtools/web/table.py`. If they ever disagree, the code wins.

Time is the enemy in the Gauntlight. The longer you spend, the more likely something
finds you. The GM runs one of two systems.

---

## The threat bowl (new)

1. **Time passes.** Every 10 minutes the GM drops a bead in the bowl; being loud adds 2 more.
2. **The bowl fills.** It holds 12. Beads past 12 spill and are lost.
3. **The GM spends beads** on one of five moves, each dealt from the floor you're on:

   | Move | Beads | What it means |
   |---|---|---|
   | Complication | 3 | Something slows you down |
   | Dilemma | 3 | A hard choice, with a cost either way |
   | Threat | 5 | A trap, a hazard or sudden danger |
   | Fight | 8 | Something attacks (a Low-threat fight) |
   | Big fight | 12 | Something big attacks (a Moderate-threat fight) |

4. **You get a warning.** Your phones show what kind of trouble is coming and a Sign:
   a sound, a track, a smell.
5. **You choose:** sneak past it, downgrade it, or face it.
6. **It happens.** The GM reveals it and you play it out.

Nothing repeats on a floor until the GM has dealt everything of that kind there.

### Prepared tokens in the bowl

The party shares one purse of up to 9 tokens. Tap **Earn a token** on The dungeon page
when you earn one; the log shows who.

| Spend | Tokens | When | What it does |
|---|---|---|---|
| Remove a bead | 1 | Any time | One bead out of the bowl: 10 minutes back |
| Sneak past | All (at least 4) | When a warning appears | The incoming card never happens. It's the counterspell, so it takes every token the party holds |
| Downgrade | 2 | When a warning appears | The incoming card becomes the ability below it (big fight to fight, fight to threat, threat to dilemma, dilemma to complication); a complication fizzles out |
| Find an opening | 1 | Any time | Draw an Opportunity from this floor: a shortcut, a cache, an ally |

---

## The dice jar (classic)

1. Every 10 minutes of activity, the GM adds 1 die to the jar.
2. When the jar holds 5, the GM rolls all five (5d20) and the jar empties.
3. Roughly what a roll brings:
   - **Quiet passage**, nothing finds you: about half of all rolls.
   - **Trouble**, a fight or a sudden danger: about a quarter.
   - **A situation**, an opportunity, a complication or a hard choice: about a quarter.
   - **Extreme roll**, a deadly fight: very rare, about 1 roll in 500.

### What costs time

| Adds dice | Free |
|---|---|
| Searching a room thoroughly, studying, picking a hard lock: 1 die | A quick look around, opening an unlocked door |
| An exploration activity (below): 1 die | Moving quickly through rooms |
| Moving between floors: 1 die | A brief conversation |
| A short rest (10 minutes): 1 die | Combat (tracked separately) |

### Prepared tokens in the jar

Whenever you would add dice, spend a token to add 1 fewer (never below 0). Invest time
when it's safe; save time when it's dangerous.

---

## Earning Prepared tokens (both systems)

- **Scout**, **Cover Tracks** or **Track** (exploration activities): +1 token each.
- **Tactical Preparation:** a safe spot and no fight coming. Spend 10 minutes (a bead, or
  a die) preparing fallback plans: +1 token.
- **Thorough Analysis:** when an event offers a quick or a thorough option, the thorough
  one also gives +1 token.
- **Efficient Information Gathering:** succeed at gathering information or help: +1 token.

Tokens never expire.

---

## Exploration activities

Each takes about 10 minutes: a bead in the bowl, or a die in the jar.
Full rules: [Archives of Nethys](https://2e.aonprd.com/Rules.aspx?ID=470).

| Activity | What it does | Token |
|---|---|---|
| Scout | Range ahead and behind at half speed; everyone gets +1 to initiative in the next fight | +1 |
| Cover Tracks | Move at half speed and hide your trail | +1 |
| Track | Follow a trail at half speed with Survival | +1 |
| Search | Look for hidden doors, traps and secrets as you move | |
| Avoid Notice | Sneak along with Stealth, and roll Stealth for initiative | |
| Defend | Move with your shield raised, ready when a fight starts | |
| Detect Magic | Keep casting detect magic as you go | |
| Investigate | Recall Knowledge as you go, to learn about what you find | |
| Repeat a Spell | Cast the same spell over and over as you move | |
| Hustle | Double travel speed for 10 minutes times your Constitution (at least 10) | |
| Treat Wounds | Heal an ally with Medicine; 10 minutes per patient | |
| Refocus | Regain 1 Focus Point | |

---

## Playing well in the dungeon

- **Every skill matters.** Athletics forces doors, Thievery picks them quietly, Diplomacy
  and Deception talk you past guards, Survival finds safe paths. Ask "can I try...?"; the
  answer is usually yes.
- **Combat is optional.** Sneak past, talk, scare, distract, or wait for a patrol to pass.
  When you do fight, look for high ground, cover and the room itself. Retreat is valid.
- **Choices cost time.** Fast or safe, loud or quiet, loot now or come back later. There's
  rarely a right answer: weigh your time, your HP and spells, and your goal.
- **The dungeon is alive.** Creatures eat, sleep, argue, haul supplies and patrol.
  Distracted ones are easier to slip past or ambush; patrols have routes you can learn.
- **Talk as a party,** but when danger is immediate, act.
