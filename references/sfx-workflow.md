# SFX workflow: see the picture, find the sound, place it, listen

Read this when a reel needs a sound the built-in pack (`sfx/sfx.json`) does not have, when the footage was not
animated by the cook engine, or before you hand over any render with sound effects. The built-in rules in
`plan-format.md` (moves place their own sounds, sound moments from the transcript, meme cap, 0.18 s spacing) stay as
they are. This file adds to them. It never replaces them.

Tools (all installed on this Mac):
- `scripts/sfx_spots.py`: finds cuts and sudden motion in a video (ffmpeg only).
- `scripts/openverse.py`: searches Openverse, checks the licence, downloads, trims and adds a sound to `sfx.json`.
- `earshot` (global command, `~/.local/bin/earshot`): listens to audio for you, and makes new sound effects.
- `scripts/cook.py` writes `<video-name>_cooked.cues.json` next to every render: each placed sound, when its hit
  lands, and its name.

You cannot hear. Never say a sound "fits", "sounds good" or "is in sync" without an earshot reading behind it, and
quote the number (for example "strong match, z +3.9", "offset +12 ms").

## 1. See the picture: where do sounds belong?

Sound goes where something happens that the viewer should notice. Most frames get none.

1. **Cook engine reels (the usual case).** The engine knows every move to the frame (card-in, rise, boom, swap,
   typing, ticks, counters, stamps) and places its own sound on it. Do not detect these again. Your job is the
   transcript moments in `plan-format.md` (shock line, money talk, funny reveal and so on).
2. **Footage the engine did not animate** (raw cuts, b-roll, screen recordings, another editor's export, a
   HyperFrames or ffmpeg build): run
   `python3 scripts/sfx_spots.py <video> --out <video-name>.spots.json`.
   It prints one line per spot: `cut` (hard change of picture) or `motion` (a sudden burst of movement or a graphic
   appearing), with its time and strength. Then look before you trust it: render frames around each spot
   (`ffmpeg -ss <t-0.1> -i <video> -frames:v 3 -vf fps=30 spot_%d.png`) and decide what each spot is:
   - something appears or lands (card, text, sticker, logo): `pop`
   - something moves across or the camera whips, a hard cut between scenes: `woosh`
   - a click, a cursor, a toggle on a screen recording: `click`
   - a page or screen scrolls: `cooking` bed for the stretch
   - talking-head jitter, a hand moving, lighting flicker: no sound
   Tune with `--floor` (default 0.05; raise it when a busy video gives too many spots) and `--gap` (0.25 s).
   Pace check: a reel rarely needs more than one move sound every 1.5 s. Drop the weak spots.
3. **Transcript moments** come from the `.words.json`, as before. Picture and words together decide: a cut that
   lands on a money line gets `cash`, not `woosh`.

## 2. Find the sound

Try in this order and stop at the first that works:

1. **The built-in pack** (`sfx/sfx.json`). Aashish chose these sounds. Always first.
2. **Openverse** (real recordings, mostly Freesound):
   ```
   python3 scripts/openverse.py search "whoosh swoosh transition" --max-sec 3 --n 8 --fetch <tmp>/ov
   earshot rank "a fast air whoosh for a video transition" <tmp>/ov --top 3
   ```
   Search with the name of the sound ("camera shutter", "paper slide", "glass clink", "crowd gasp"), not the
   scene. `--fetch` downloads only previews whose licence passed. Then listen (step 4) before you add one:
   ```
   python3 scripts/openverse.py get <id> --name <new-name> --role <role> --gain -6 [--trim 0.10,0.55] [--peak auto]
   ```
   `get` checks the licence again, downloads into `sfx/openverse/`, trims it with short fades, adds it to
   `sfx.json` with its source and licence, and writes the credit to `sfx/openverse/CREDITS.md`. It refuses to
   overwrite a built-in sound. Use `--peak auto` for whooshes, risers and swells (their loudest moment is late), so
   that a manual `{"fx": "sfx", "at": T}` puts the peak on T. Roles are the ones in `sfx.json`: `move`, `pop`,
   `type`, `cook`, `tick`, `done`, `notify`, `money`, `warn`, `wow`, `curiosity`, `reveal`, `shock`,
   `funny-reveal`, `meme`. Use `--max SECONDS` to cut a long tail.
3. **earshot make** (made by code from public-domain recordings; free for commercial use, no credit):
   ```
   earshot make "a soft low thump when a card lands" -o sfx/earshot/card-thump.wav
   ```
   Read the first line: `clean` means usable. `earshot makes no X` means it is a stand-in: do not use it as X.
   Add it to `sfx.json` by hand: `"card-thump": {"file": "earshot/card-thump.wav", "role": "pop", "gain": -4,
   "source": "earshot (MIT, no credit)"}`.

### Licences (check before you download or use anything)

`openverse.py` enforces this. Do not get around it by downloading a URL yourself.
- **CC0** and **Public Domain Mark**: use freely, no credit.
- **CC BY**: use, credit required. After the render run
  `python3 scripts/openverse.py credits <video-name>_cooked.cues.json` and give the user the lines for the post
  caption or description. Tell them in one line that the post needs them.
- **Refused**: anything with **NC** (non-commercial: Aashish's reels promote his work and client reels are paid),
  **ND** (no derivatives: trimming and mixing are edits) and **SA** (share-alike would bind the whole reel).
- Openverse reports the licence; it does not guarantee it. If the source page (`landing` in `sfx.json`) says
  something else, the source page wins: remove the sound.
- Never add a sound of a real brand's jingle, a song, a film quote or a voice line from Openverse.

## 3. Place and time it

Times come from the `.words.json` (words) and from what you saw (frames). Rules:
- **Hits and pops**: on the frame the thing lands. earshot's study of motion videos measured a hit starting about
  80 ms before the picture changes and peaking about 60 ms after. The engine's built-in offsets already do this
  (card-in woosh at -0.03 s, pop +0.3 s as the card settles). Do not change them.
- **Whooshes**: the loudest moment goes on the fastest frame of the move. With `peak` set in `sfx.json`, a manual
  `at` is that frame. Without it, start the sound about 0.1 to 0.3 s before the move (check `earshot measure`:
  its `attack` is how long it takes to peak).
- **Risers**: the peak lands on the reveal (`at` = the reveal), as before. Never run one into a shock or reveal.
- **Beds** (`cooking`, `typing`): start with the action, `dur` = how long it lasts.
- **Words**: a moment sound lands at the end of the phrase (`end` of the last word), not on its first word.
- Match the motion: a soft blur dissolve gets a soft sound or none; a hard slam gets a hit. Big sounds only for big
  moves.
- Keep the existing caps: one moment sound per line, at most 4 memes, one-shots 0.18 s apart, voice never covered.

## 4. Listen with earshot

earshot runs on this Mac's CPU. Listening loads two models (about 20 to 40 s per CLI call). For more than three
listening calls in a row, write one small Python script with `from earshot import api`, so they load once:
`/Users/aashishbhagwat/.local/share/uv/tools/earshot/bin/python -c "from earshot import api; ..."`.

| Question | Command |
|---|---|
| Which candidate fits? | `earshot rank "WORDS" DIR --top 3` |
| Is this the sound I think? | `earshot match FILE "a fast air whoosh" --alts "wind" "a car passing"` (strong / plausible / weak / no match) |
| What does it sound like? | `earshot describe FILE` |
| Where is the clean hit in a long file? | `earshot find FILE "a single whoosh" --top 3` (start and end for `--trim`; skip trims marked head cut or tail cut) |
| How loud, when does it peak, how long? | `earshot measure FILE` (no models, fast) |
| Did the sounds land on the picture? | `earshot timeline <cooked>.mp4 --cues <cooked>.cues.json` |
| Show me the whole soundtrack | `earshot sheet <cooked>.mp4 -o sheet.png --cues <cooked>.cues.json`, then open the PNG |

Reading the sync check: `offset_ms` is sound minus picture (negative = early). Green on the sheet is within one
frame, amber within 100 ms, red is no sound. Only sync better than its `chance` figure means anything. A loud voice
masks small sounds: earshot may miss a quiet pop under speech; check the sheet before adding a second one.

## 5. The loop for one reel

1. Plan the cook as usual (`auto-mode.md`, `plan-format.md`). For non-engine footage, run `sfx_spots.py` first.
2. For each moment, take a built-in sound. Only when none fits: Openverse, then earshot make. Rank and match the
   candidates; add the winner with `openverse.py get`.
3. Render. `cook.py` prints the sound list and writes `<video-name>_cooked.cues.json`.
4. Check: `earshot timeline <cooked>.mp4 --cues <cooked>.cues.json` (and `earshot sheet` when something looks
   off). Fix late or early hits in the plan (`at`), never by changing the engine's offsets. Re-render.
5. Run `openverse.py credits` and give the user any credit lines with the file path.

## Limits (tested 7 Dec 2026)

- **RealSFX**: realsfx.com is a UK practical special-effects company (pyrotechnics, rain and fire rigs). It has no
  software, API or published method for placing sounds on a timeline. Its role here is filled by the engine's own
  cues, `sfx_spots.py` and earshot's sync check.
- **Openverse**: anonymous use allows 100 requests a minute and 1000 a day. The `category=sound_effect` filter
  returns nothing for Freesound items, so `openverse.py` filters by length instead. The downloaded file is
  Freesound's high-quality MP3 preview (128 kbps), not the original WAV (that needs a Freesound login). Licence data
  comes from Openverse and can be wrong; the source page wins.
- **sfx_spots.py**: sees changes of picture, not meaning. It cannot tell a card landing from a hand wave, and it
  misses slow fades. Its output is a list of candidates for you to check on frames, not a sound plan.
- **earshot**: hears through two models. Loudness, timing and "is this the kind of sound" on single sounds are
  reliable; tags inside a busy mix (voice + effects) are hints. It cannot judge taste, emotion, licences or speech.
  `earshot make` has no speech, music or memes, and its sounds are new takes of public-domain recordings.
  On a talking reel the voice makes about 6 onsets a second, so `timeline`'s "within 1 frame" share sits near its
  chance figure (tested: 45% against 40% chance on the 10 Nov reel). Trust its `NO HIT` lines and the offsets of
  the cues in `<cooked>.cues.json`, not the percentage. Each listening CLI call takes about 20 to 30 s.
- **Model download**: the first `earshot doctor --fetch` stalled twice at 388 MB through Hugging Face's Xet
  transfer. If a download hangs again: `HF_HUB_DISABLE_XET=1 earshot doctor --fetch`.
