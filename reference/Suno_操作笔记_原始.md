# Suno Studio 操作笔记（2026-11-27 整理，待实机核对）

Source: the Suno help center articles listed at the end. Wherever the live interface differs from these notes, the live interface wins. I have not yet seen the interface myself.

## Requirements

- Studio 2.0 needs **Premier or Platinum**. Studio 1 needs Premier only. Which plan you are on: [待确认].
- Uploads can be up to 8 minutes on Pro/Premier and up to 60 seconds on Basic.
- Studio accepts **WAV, MP3 and MIDI**.
- Use Chrome. Safari does not support Web MIDI. The window must be at least 768 px wide.
- A single generation can be up to 8 minutes (v6, v6-wild, v6-mini).

## Interface essentials (Studio 2.0)

- **Getting in:** the "Studio" icon under "Create" on the left. Or open a song in the Library and choose ⋯ → Edit → "Open in Studio".
- **Transport (above the timeline):** play, loop, **Tempo Settings**, **Time Signature** and metronome. Set the tempo to **96 BPM, 4/4**.
- **Chat Bar (bottom):** describe edits in plain language, for example adding an instrument, generating a section or changing a sound. It can generate an audio clip or a MIDI clip.
- **MIDI → audio:**
  - Drag an audio clip onto a MIDI track and Studio transcribes it to MIDI.
  - The other way round, you can ask Studio to "cover" a MIDI track as audio.
- **Take Lanes:** each generation gives two versions. Audition them, keep the better one, and commit it to the timeline.
- **Stems:** right-click an audio clip → "Split Stems" → "Split from Mix" / "Advanced Split". The stems are aligned in time.
- **Export (top right):** three options:
  - "Full Song" and "Selected Time Range" both go to the Library.
  - "Multitracks" downloads each track to the computer, as 32-bit WAV or MP3.
- **Saving:** automatic. Earlier versions are under the project menu → "Versions".
- **Timing:** some generations land slightly early or late against the beat. Check with the metronome (Shift-C) and solo (Shift-S).

## Our recolouring plan (melody is never allowed to change)

**Route A, preferred: MIDI-driven.**
1. Create a new project at 96 BPM, 4/4.
2. Import `midi/lat30_v1_terrain_melody.mid`. This is the pure terrain melody: 370 notes, with 16 quarter tones rounded to the nearest semitone.
3. Do it one region at a time. Use the time range from `upload/manifest.json` and ask the Chat Bar to play that range of the melody track as the region's lead instrument. The prompts are in `prompts.md`.
4. Bring in the arrangement in one of two ways:
   - import the matching `midi/regions/*.mid` and have each track covered as audio; or
   - upload `upload/*_full.wav` as a reference and let the Chat Bar add accompaniment tracks.
5. Export Multitracks as WAV into `suno/takes/`. I run the melody hit-rate check (pass line ≥ 0.85 and ≥ control + 0.25) and stitch the result back onto the original timeline.

**Route B, fallback: audio upload + Cover.**
1. Upload `upload/<nn>_<region>_full.wav`.
2. Run Cover with that region's style prompt.
3. Download and run the same check. Melody and timing are most at risk on this route.

## To confirm on the live interface

- Whether the Studio 2.0 Upload button is in the Chat Bar or the Transport.
- How to cover a MIDI track: the exact steps and the credit cost.
- Whether pitch bends in MIDI are honoured. Quarter tones are rounded for now.
- Whether a generated clip is locked to the project tempo.
- The commercial rights for your plan (the home page says paid subscribers have full commercial rights).

## Sources

- [Introducing Suno Studio 2.0](https://help.suno.com/en/articles/13670529)
- [Introduction to Studio](https://help.suno.com/en/articles/7940161)
- [How to Use: Audio Uploads](https://help.suno.com/en/articles/6141569)
- [What does Upload Audio do?](https://help.suno.com/en/articles/2477633)
- [How long will my song be?](https://help.suno.com/en/articles/13924929)
- Third-party (secondary reference only): [jackrighteous Studio stems guide](https://jackrighteous.com/blogs/guides-using-suno-ai-music-creation/suno-studio-add-new-instrument-stems), [sunofix stems cleanup](https://sunofix.app/blog/clean-up-suno-stems-before-mixing/)

## Live findings (2026-11-27)

**Route C, now preferred: one instrument per track, generated from MIDI.**
1. `export_parts.py v1 <region>` writes one MIDI file per instrument (`parts/<region>/`). Notes outside an instrument's range move by whole octaves.
2. Studio → Add new track → Upload the instrument's `.mid`. It lands on its own MIDI track, and the Magic Bar picks up that clip as its source.
3. Prompt: "Solo <instrument> only … play exactly the notes and timing of the MIDI clip … from m:ss to m:ss". The prompts are in `parts.md`. Generate. Two takes land on a new audio track whose file name ends in "Cover".
4. Export → Multitrack. It downloads a zip of WAVs (48 kHz, full-length, aligned from 0:00) and doesn't ask for a format. Then run `check_stem.py <wav> <mid>`.
5. Mix the stems ourselves at the end (Python or DaVinci), not in Suno.

Pitfalls:
- Pressing Escape closes the Magic Bar. Typed text then fires Studio's keyboard shortcuts (space plays, M mutes, and so on). Click the prompt box before typing.
- The Controls sliders only respond to dragging the handle; clicking the track and arrow keys do nothing.
- The page caches clips as encrypted .m4a files. Use Export, not the network cache.
- Credits are not shown before sending.

Results:
- Full orchestra from one prompt (east_asia): hit 0.772 vs control 0.535. Fails.
- Solo guzheng from MIDI: chroma hit 1.000 vs control 0.54; offset +0.046 s. Notes of 0.2 s or longer: 56/56 exact pitch. Sixteenths under 0.2 s: 59% exact by pYIN, which is unreliable on ringing plucks; this needs an ear check. The first note (5.31 s, A3, 1.2 s) is missing: the take starts at 6.5 s.

## State at 2026-11-27 17:30 (usage limit hit)
- All 15 East Asia instruments are generated in the Studio project "Untitled Project" (tracks named `[NN_id.id] Cover`); take 1 is committed for each.
- The glockenspiel needed a follow-up message ("render the actual note span"). The first shaker request hit a server error; the resend worked.
- The Multitrack export was still downloading into ~/Downloads (`Unconfirmed 369497.crdownload`, which will be the newest `Untitled Project (N).zip`).
- Next:
  1. Unzip the export into `takes/01_east_asia/all15/`.
  2. Run `check_stem.py` on each Cover wav. Widen the offset search, because some clips look shifted by seconds.
  3. Make a rough mix in Python from the stems.
  4. Re-generate the guzheng's missing first note (5.31 s).

## East Asia, 15 tracks: results (2026-11-27 evening)
- Stems are in `takes/01_east_asia/all15/<nn>_<id>.wav`. Alignment results are in `align.json` and `align_pitch.json`.
- Rough mix (`mix_region.py`): `01_东亚_Suno十五轨_粗混.mp3`. Melody hit rate in the mix is 0.991 vs control 0.611. Levels are in `01_east_asia_suno_mix.levels.json`.
- Exact pitch at zero offset, per instrument:
  - Guzheng 0.98, bass 0.84, pipa 0.74 (pitch class 0.78).
  - Erhu 0.50 (pitch class 0.71, octave errors). Dizi exact 0 / pitch class 0.65: the whole part is an octave off.
  - Cellos, violins and dungchen are chords or drones, which pYIN cannot judge.
- **Every clip starts late.** Parts that start at 5.0 s only sound from 6.25 s. Parts that enter at 30.0 s only sound from 37.5 s: dungchen, singing bowl, cymbals, dizi (36.0 s) and tanggu (35.1 s). Some parts run on past 52.5 s; the mix cuts them at the window edge.
- Fix to try: select an explicit timeline range a bar or two before the entry, then generate. The first test made with a selection started at 5.07 s.

## Late starts: cause and fix (2026-11-27 18:30)
- **Cause [measured]:** a Suno MIDI cover starts its audio at **1.25 × the first note's time**, which is the seconds value read at 120 BPM on a 96 BPM project. Every note before that point is dropped. Measured pairs (first note → audio start): 5.0→6.25, 28.75→36.0, 28.125→35.16, 30→37.5. Notes after the start are placed correctly. Selecting a time range on the lane does not help: the bowl retry still started at 37.5 s.
- **Fix:** `export_parts.py` also writes `parts/<region>/zero/NNz.mid`, with each part's first note moved to 0:00 by whole sixteenths (`shift_s` in `parts.json`). Its prompts also state the sounding octave range (`zero_prompt`). After export, pad the Cover wav with `shift_s` of silence at the front to put it back on the global timeline.
- **Six parts redone this way.** Old stems are in `all15/_late_v1/`.

  | Part | Before | After |
  |---|---|---|
  | erhu | exact 0.38 | exact 0.80, pitch class 0.91 |
  | dizi | exact 0 | exact 0.87 (right octave) |
  | dungchen | onsets 0.11 | onsets 1.00 |
  | tanggu | onsets 0.55 | onsets 1.00 |
  | bowl | onsets 0.20 | onsets 0.50 (inharmonic, so pitch can't be measured) |
  | cymbals | — | onsets 0.42 (smeared attacks) |

  Every part's audio now starts exactly on its first note.
- Mix v2: `01_东亚_Suno十五轨_粗混v2_准时.mp3`, −14 LUFS, melody hit 0.982 vs control 0.637.
- **Still late:** guzheng, pipa, violins, cellos, bass, shaker, glock, celesta and dagu came from the original files. Those that start at 5.0 lose 5.0–6.25 s; the guzheng's first note at 5.31 is missing. Redo them with the zero files (9 generations).
- **Every new region uses the zero/ files from the start.**

## Remaining 9 parts redone with zero files, then comped (2026-11-27 19:45)
- **Export:** after 65 tracks, Export → Multitrack produced no download (tried twice). Instead, right-click a clip → **Download .WAV**. It renders on the server in about a minute and downloads only that clip (`Untitled Project [0m00s-0mNNs].wav`). With zero files every clip starts at 0:00, so it lines up after padding by `shift_s`. The raw clips are in `takes/01_east_asia/clips9/`.
- **Old vs new at zero offset:**

  | Part | Old: exact / onsets | New: exact / onsets | Opening (first 1.3 s) | Kept |
  |---|---|---|---|---|
  | guzheng | 1.00 / 0.96 | 0.95 / 0.96 | 0.50 → 1.00 | new |
  | pipa | 0.76 / 0.88 | 0.67 / 0.59 | | old + new opening |
  | violins | 0.50 | 0.36 | | old + new opening |
  | cellos | pitch class 0.32 | pitch class 0.67 | | new |
  | bass | 0.89 | 0.79 | | old + new opening |
  | glock | 0.80 | 0.40 | | old |
  | celesta | 0.83 | 0.67 | | old |
  | dagu | onsets 0.39 | onsets 0.27 | opening fixed | old + new opening |
  | shaker | onsets 0.97 | onsets 0.90 | 0.20 → 0.80 | new |

- **Comp rule** (`comp_stems.py`, choices in `all15/comp.json`): keep the better take. Where that is the late take, fill the gap before its audio start (1.25 × first note) from the zero-start take, with a 120 ms equal-power crossfade. Shifted zero takes are in `all15/_zero/`; late takes are in `all15/_late_v1/`.
- **Mix v3:** `01_东亚_Suno十五轨_粗混v3_全部准时.mp3`, −14 LUFS, melody hit 0.974 vs control 0.656. All 15 parts sound from their first note.

## Region 2 (喜马拉雅—南亚, 52.5–72.5 s): one new project per region (2026-11-27 20:30)
- **New project per region.** With about 65 tracks in one project, generation failed with "Something went wrong" and nothing exported. Fix: Project menu → New Project → Empty Project, then Tempo → 96 BPM.
- **Upload:** Add new track → Upload files. A page patch catches the hidden file input, then `file_upload`. The Magic Bar chip selects the new MIDI clip automatically.
- **Generate:** click the prompt box first. If the Magic Bar is closed, typed text fires Studio shortcuts (once it opened the library and piano roll and soloed a track; no notes were changed). A leftover time selection makes Suno ask "selected beats or whole clip"; answer "whole clip".
- **Download:** after Commit Take, right-click the clip → Download .WAV, then `./grab_clip.sh <region> NN_id`, then `place_clips.py <region>`. A take that is only being auditioned (not committed) has no Download in its menu.
- **Suno adds a low C drone (C2–C4) to Hindustani parts even when the prompt says "no drone".** Checking pitch needs the drone removed: subtract the CQT per-bin median over time, then take the argmax within the part's range. In the mix, each pitched part gets a high-pass just below its lowest written note (`MIXES["02_south_asia"]` in `mix_region.py`).
- **Results (zero offset, drone removed):**
  - sitar (melody), swarmandal, bansuri: exact 1.00
  - tanpura 0.88
  - glock 0.60
  - violins: v1 0.17 → redo with the notes written into the prompt, 0.50 exact / 0.67 pc
  - celesta: v1 0.17 → redo 0.33 / 0.67 pc
  - cellos pc 0.67 (chords)
  - sarangi part: sarangi v1 0.55, sarangi redo 0.42, santoor 0.45. The line itself is fast with octave-moved leaps, and Suno can't follow it. Kept v1, mixed at −13 dB.
  - drums: onsets 0.82–0.92; ghungroo 0.63
- Mix v1: `takes/02_south_asia/02_南亚_Suno十四轨_粗混v1.mp3`, −14 LUFS, melody hit 1.00 vs control 0.67. First-take clips are in `clips_v1/`; redo clips are in `redo/clips/`.
- **Tip:** for parts with few long notes, write each note and its time in seconds into the prompt. This worked better than the MIDI alone.

## Region 3 (伊朗高原, 72.5–92.5 s), 2026-11-27 23:30
- **Results (zero offset, drone removed):**
  - santur (melody) 0.89, kamancheh 1.00, tar 0.97, violins 1.00, glock 1.00
  - celesta 0.50 exact / 0.67 pc
  - cellos and bass chord tones 0.67 / 0.62
  - zang onsets 0.86
- **Daf and dohol ignore the written rhythm.** Both takes played a steady stroke about every 1.5 s, or rolls (hit 0.2–0.45), even with every stroke time written in the prompt plus "no rolls". The timbre is good. Fix: `drum_oneshots.py` cuts isolated strokes from Suno's own take, groups them by brightness (one group per MIDI drum note), and places one stroke per MIDI note, with gain from velocity.
  - For tombak, each stroke is cut off at the next hit.
  - GM congas run high-to-low: 64 = dum, 62 = muted slap.
  - Result: daf 0.94, dohol 0.89. Tombak is exact by construction; the attack detector shows 0.57 because soft tek strokes between loud ones don't register.
  - The originals are in `clips_v1/`. For daf the source is the redo take, which has the cleaner single strokes.
- **Ney:** the first phrase (0–3.4 s) was correct. The second came 5.4 s early with invented notes. `comp_repeat.py` keeps the first phrase and pastes it at 10.0 s, where the MIDI repeats it note for note (the script asserts this). Ney is now 1.00.
- **Mix v1:** `takes/03_iran_plateau/03_伊朗_Suno十三轨_粗混v1.mp3`, −14 LUFS, melody hit 1.00 vs control 0.38.
- **Joined preview:** `join_regions.py` places each region mix at its core start and sums the 2 s tails, at 96 BPM throughout. Output: `takes/joined/01-03_东亚到伊朗_连起来试听v1.mp3` (song 5.0–94.5 s). Loudness across the joins is steady, with no gap.
- **Workflow tip:** after clicking "Upload files", run `find "file input"` before `file_upload`; the ref isn't registered until a read.

## Region 4 (西亚, 92.5–107.5 s), 2026-11-28 00:30
- **A new empty project sends Suno's chat agent down a different path.** The first "Render the entire MIDI clip…" prompt made a Wavetable synth track and rendered that instead of an audio Cover. Fix: start every prompt with "Make a Cover of the selected MIDI clip '…': generate new audio takes with Suno's AI audio model on a new audio track, sounding like a real recorded …; not a synth, no Wavetable or virtual instrument." That gives the usual two takes on a "… Cover" track.
- **Tempo:** clicking the tempo display at a fixed coordinate missed. Clicking the "Tempo" button (ref_13) works: the popover opens, triple-click the value, type 96, press Enter. Rewind (Back to Start) before uploading.
- **Instruments:**
  - qanun lead (the melody is a fast 0.1 s trill line, which suits plucks), oud, Arabic violin, Arabic ney
  - violin, viola and cello sections
  - darbuka, riq, bendir
  - glockenspiel, celesta
- **Results:**
  - qanun chroma 1.00, oud 1.00, Arabic violin 1.00, violins 1.00, glock 1.00, celesta 1.00
  - ney: run 1 was right, runs 2 and 3 drifted. `comp_repeat.py` 3.5 s → 5.0, 10.0 brought it to 1.00.
  - violas 0.60 (kept, −14 dB)
  - cellos: take 1 wandered (0.33 chord tones), take 2 reached 0.61 and is used; take 1 is in `clips_v1/`.
  - Every drum ignored the rhythm (0.6–0.69) and was rebuilt with `drum_oneshots.py`: riq 0.82, bendir 1.00, darbuka exact by construction.
- **Tip:** a take's "Audition Take 2" → "Commit Take 2" swap costs nothing; try it before regenerating.
- `export_parts.py` now drops exact duplicate notes (same pitch and start) when sources are merged, such as drone + pad.
- `drum_oneshots.py` output now covers every MIDI hit even when the take is shorter.
- **Mix v1:** `04_西亚_Suno十二轨_粗混v1.mp3`, melody hit 1.00. Joined preview: `joined/01-04_东亚到西亚_连起来试听v1.mp3`.

## 第 5 区 尼罗河—利比亚（2026-11-28）

maqam Rast（C），埃及 firqa 编制，十三轨。区间 107.5–140.0 s。

| 声部 | 用的版本 | 检查（chroma / 对照） | 处理 |
|---|---|---|---|
| 01 violin（主旋律） | take 1 | 0.97 / 0.49 | — |
| 02 oud | take 1 | 0.88 / 0.40 | — |
| 03 violins | take 1 | 1.00 / 0.42 | — |
| 04 kawala | take 1 | 0.96 / 0.48 | — |
| 05 rebab | take 2 | 0.79 / 0.53 | 未过线，−14 dB 压低 |
| 06 accordion | 重新生成后的 take 1 | 0.88 / 0.68 | 前两条低一个八度并带左手低音；新提示写明“只用右手、不低于 C4”；240 Hz 高通切掉多出的低八度，−14 dB |
| 07 cellos | take 2 | C+G 占 0.47 | 以 C 为中心，带出 D/A（都在 Rast 音阶里），−13 dB |
| 08 tabla | 重建 | 0.34 → 0.92 | drum_oneshots.py |
| 09 riq | 重建 | 0.51 → 0.97 | drum_oneshots.py |
| 10 frame（tar） | 重建 | 命中 1.00，多出 23 个起音（单击里自带余震） | drum_oneshots.py |
| 11 cymbal | take 1 | — | 只生成 1.25 s，结尾硬切 → 加 0.3 s 淡出，混响 0.6 |
| 12 glock | 重建 | 两条 take 0.40 / 0.60 → 精确音高 1.00 | 新工具 pitched_oneshots.py：取一下干净敲击（频谱峰测音高），按谱移调到每个音 |
| 13 celesta | take 1 | 0.83 / 0.77 | 单音重建失败（选到的敲击音高不稳），退回原 take，−11 dB |

- 混音里主旋律命中 1.00，对照 0.63。五个区各自响度 −14.2 到 −13.8 LUFS。
- 文件：`takes/05_nile_libya/05_尼罗河_Suno十三轨_粗混v1.{wav,mp3}`，`takes/joined/01-05_东亚到尼罗河_连起来试听v1.{wav,mp3}`。
- 经验：
  - 长音铺底声部（手风琴）容易被 Suno 降八度、加和弦，要写明“只用右手、最低音 C4（262 Hz）”。
  - 和弦铺底的检查用整段 chroma 占比，chk.py 的对照组对静态和弦没有区分力。
  - 金属条类（glock）单音重建用频谱峰测音高，pyin 测不准。
  - Suno 中途报了一次“Couldn't reach the server”，但音轨已经生成，可以照常下载。

## 第 6 区 马格里布（2026-11-28）

Gnawa / 阿马齐格五声（C 小调五声），新 Suno 项目，区间 140.0–162.5 s。在原先 12 个声部的基础上，实际用了 10 个。

| 声部 | 用的版本 | 检查 | 处理 |
|---|---|---|---|
| 01 ghaita（领奏） | take 1 | chroma 1.00 / 对照 0.30 | — |
| 02 mandole | take 1 | 1.00 / 0.43 | — |
| 03 guembri | take 1 | 精确音高 0.85 | 低音区 chroma 量不了，用精确音高；音量往前推（−4 dB） |
| 04 violin | take 1 | 1.00 / 0.66 | — |
| 05 violins | 不用 | 两条都没拉谱上的长音（拉成 G3/C4） | 只有 5 个音，和声由 guembri 和 cellos 负责 |
| 06 cellos | take 2 | C 为中心，带 D#/F/A#（都在本区音阶里） | −13 dB |
| 07 qraqeb | 重建 | 0.54 → 按 MIDI 排 | drum_oneshots.py |
| 08 claps | take 2 重建 | 0.97 | take 1 是空的（Suno 没渲染出声音）；拍手太密，drum_oneshots 新加了逐级放宽的阈值，放宽时单击限长 0.3 s |
| 09 tbel | 重建 | 1.00 | drum_oneshots.py |
| 10 shaker | 不生成 | — | 和 qraqeb 节奏相同 |
| 11 glock | 重建 | 精确音高 0.80 | pitched_oneshots.py，用的是区 5 那下干净敲击（两区音色一致）；测音高频段限定在谱面 −14 到 +26 半音 |
| 12 celesta | take 1 | 精确 0.17 | −14 dB，只作点缀 |

- 混音里领奏命中 1.00，对照 0.52。各区响度 −14.2 到 −13.9 LUFS。
- 文件：`takes/06_maghreb/06_马格里布_Suno十轨_粗混v1.{wav,mp3}`，`takes/joined/01-06_东亚到马格里布_连起来试听v1.{wav,mp3}`。
- 经验：
  - 选区残留时，Suno 会问“只翻 MIDI 还是填满选区”，选“只翻 MIDI”或“完整 MIDI”。
  - 刚提交就下载可能拿到静音文件，先看波形再下。

## 第 7 区 大西洋（2026-11-28）

洋面过渡，在马格里布和墨西哥湾岸之间换一口气。新 Suno 项目，区间 162.5–180.0 s，8 个声部。按水深走的旋律线由大提琴领奏，颤音琴高一个八度，圆号组再低一个八度只当音色。

| 声部 | 用的版本 | 检查 | 处理 |
|---|---|---|---|
| 01 horns | take 2 | chroma 0.57 / 对照 0.41 | 前 9 个音大致对，结尾跑掉；−7 dB，只当音色（铜管第一次出现） |
| 02 cellos（领奏） | take 1 | 0.93 / 0.63，精确 0.79 | — |
| 03 harp | take 1 | 1.00 / 0.55，精确 0.77 | — |
| 04 vibes | take 1 | 1.00 / 0.63 | — |
| 05 crotales | take 2 | 每个谱面音的音名都对（精确 1.00），但两条都低了两个八度，还加了颤音 | 700 Hz 高通只留谱面八度的泛音，−16 dB；单击重建没成功（测到的是泛音） |
| 06 oceandrum | take 1，包络整形 | 音色对，但每 1.25 s 起伏一次 | 新工具 swell_env.py：按 MIDI 每个音做一次起落（45% 上升） |
| 07 glock / 08 celesta | 用区 5 的音频 | 动机逐音相同 | 直接复用，需在说明里注明 |

- 混音里领奏命中 1.00，对照 0.66。
- 文件：`takes/07_ocean/07_大西洋_Suno八轨_粗混v1.{wav,mp3}`，`takes/joined/01-07_东亚到大西洋_连起来试听v1.{wav,mp3}`（177 s，−14.0 LUFS）。
- 经验：
  - 高音金属类（crotales）Suno 常往下移两个八度、加颤音；音名对的话可以用高通补救。
  - 长音质感类（海浪鼓）的起伏不跟谱时，按 MIDI 整形包络，比重新生成更稳。

## 第 8 区 美国墨西哥湾沿岸（2026-11-28）

布鲁斯，第一次用整套鼓（能量再往上走一级），混响更干。新 Suno 项目，区间 180.0–202.5 s。原有 12 个声部，实际用 11 个。

| 声部 | 用的版本 | 检查 | 处理 |
|---|---|---|---|
| 01 slide（领奏，滑棒吉他） | take 1 | chroma 1.00 / 对照 0.28，精确 0.83 | — |
| 02 tenorsax | take 1 | 1.00 / 0.33 | 低八度跟旋律；4 个音按音域规则上移一个八度 |
| 03 guitar | take 1 | 分段和弦占比 0.58 / 对照 0.26 | 跟着和弦走，另加了布鲁斯七音 |
| 04 organ | take 2 | 两条都加了低音根音；185 Hz 高通后 0.50 / 0.23（take 1 0.45） | −12 dB |
| 05 bass | take 1 | 精确 0.64（take 2 0.22） | −6 dB |
| 06 kick / 07 snare / 08 hihat | 重建 | 都是 1.00 | drum_oneshots.py；hihat 那条带低频轰鸣，混音时 2 kHz 高通 |
| 09 tambourine | 不生成 | — | 和踩镲节奏完全相同 |
| 10 harmonica | take 1 | 1.00 / 0.76（只有 5 个音） | 反旋律，−7 dB |
| 11 glock | 重建 | 精确 0.80 | 用区 5 那下敲击 |
| 12 celesta | take 1 | 精确 0.83 | — |
| hz 弦乐、pad 低音长音 | 不用 | — | Suno 长音铺底最弱，和声已经由风琴和贝斯承担 |

- 混音里领奏命中 1.00，对照 0.37。
- 文件：`takes/08_gulf_coast/08_墨西哥湾_Suno十一轨_粗混v1.{wav,mp3}`，`takes/joined/01-08_东亚到墨西哥湾_连起来试听v1.{wav,mp3}`（199.5 s，各区都是 −14.0 LUFS）。
- 经验：
  - 和弦伴奏声部（风琴）常被加上低音根音，检查和混音都先高通到谱面最低音以下。
  - 和弦声部用分段占比检查（secshare：每 1.25 s 一段，比对谱面音名和移调对照）。

## 第 9 区 墨西哥北部（2026-11-28）

诺特尼奥 / 马里亚奇，目前最明亮的一段。新 Suno 项目，区间 202.5–215.0 s，用了 9 个声部，其中 Suno 新生成 5 条。

| 声部 | 用的版本 | 检查 | 处理 |
|---|---|---|---|
| 01 accordion（领奏） | take 1 | chroma 1.00 / 对照 0.50，精确 1.00 | 提示词写明“只用右手、最低音 C4”，这次一次过 |
| 02 violin（马里亚奇小提琴，三度在下） | take 1 | 1.00 / 0.57，精确 0.76 | — |
| 03 bajosexto | take 1 | 分段和弦占比 0.53 / 对照 0.23（150 Hz 高通） | Suno 问结尾和弦和文字描述不一致，回答“整段、按谱” |
| 04 tololoche | take 1 | 精确 1.00 | — |
| 05 kick / 06 snare | 重建 | 1.00 | 素材用区 8 那套鼓的 Suno 原始 take（同一套鼓），这一区没有新生成 |
| 07 trumpets | take 1 | 1.00 / 0.39，精确 0.52 | 往前推（−4 dB） |
| 08 glock / 09 celesta | 用区 5/7 的音频 | 动机逐音相同 | — |
| hz 弦乐、pad、shaker、3 下通鼓 | 不用 | — | 长音铺底弱；shaker 和底鼓加军鼓的网格相同；通鼓只有 3 下 |

- 混音里领奏命中 1.00，对照 0.54。
- drum_oneshots.py 新规则：一下敲击内部如果又出现一次起音（60 ms 后 20 ms 内跳升 ≥6 dB），就在那里截断。原因是区 9 的波尔卡网格更密，选中的单击里带的装饰音会露出来。区 8 的 kick/snare 按新规则重做并重新混音；hihat 保持旧做法（RETRIG=0），因为新规则下命中率降到 0.75。
- 新现象：这个项目里，新生成的音频会放进第 1 轨（替换掉上一条的音频），下载前先截图确认片段名。
- 文件：`takes/09_mexico/09_墨西哥_Suno九轨_粗混v1.{wav,mp3}`，`takes/joined/01-09_东亚到墨西哥_连起来试听v1.{wav,mp3}`（212 s）。

## 第 10 区 太平洋（2026-11-28）

全程最宽的一片海，也是推向结尾的高潮。新 Suno 项目，区间 215.0–245.0 s，10 个声部（新生成 6 条）。按水深走的旋律线由无词男声合唱领唱，大提琴组高一个八度。

| 声部 | 用的版本 | 检查 | 处理 |
|---|---|---|---|
| 01 choir（领唱） | 两条 take 逐音挑选 | 结尾上行：take 1 晚了一个音，take 2 没唱 | 新工具 comp_notes.py：每个谱面音在两条 take 和 ±1 个音的位移里挑音名最准的一段，60 ms 交叉淡化 |
| 02 cellos | take 1 | chroma 0.87 / 对照 0.49，精确 0.83 | — |
| 03 koto | take 1 | 1.00 / 0.60，精确 0.82 | — |
| 04 marimba | take 2 | 0.96 / 0.49，精确 0.96（take 1 对照 0.76，没过线） | — |
| 05 bells（管钟） | take 2 逐音挑选 | take 1 0.50；take 2 音名对，但每隔一下混进一个 C | comp_notes.py 只用 take 2 自己的 G/E 敲击，按谱放到每个音上（0.84 / 对照 0.02）；两条都把最后的 E6 敲成了 E5，这一下单独升一个八度 |
| 06 oceandrum | take 1 包络整形 | 音色对 | swell_env.py |
| 07 dagu / 08 cymbals | 复用区 1 / 区 5 的音频 | — | 最深海（152°E）提示音 |
| 09 glock / 10 celesta | 复用区 5/7 的音频 | 动机逐音相同 | — |

- 管钟检查要注意：管钟最响的分音比听到的音高高一个八度，所以“精确音高”量不准（0.08），用分段音名占比。
- 混音里领唱命中 1.00，对照 0.52。文件：`takes/10_ocean/10_太平洋_Suno十轨_粗混v1.{wav,mp3}`。

## 尾声 回到东海（2026-11-28）

区间 245.0–250.0 s，和区 10 在同一个 Suno 项目里生成。5 条新生成，全部一次过。

| 声部 | 检查 | 处理 |
|---|---|---|
| 01 guzheng（领奏） | 1.00 / 0.62 | — |
| 02 dizi | 1.00 / 0.76，精确 1.00 | — |
| 03 pipa | 1.00 / 0.69 | — |
| 04 erhu | 1.00 / 0.80（音名少，对照偏高），精确 0.60 | 放低（−9 dB） |
| 05 cellos | 精确 0.75（4 个音里 3 个对） | — |
| 06 dagu | 复用区 1 的音频 | — |

- 混音里领奏命中 1.00，对照 0.58。尾声比其他区低 3 dB，最后 2 秒淡出，像回到起点后安静下来（`11_尾声_Suno六轨_粗混v1_收尾-3dB.wav`）。

## 全曲连听 v1（2026-11-28）

- `takes/joined/01-11_东亚绕地球一圈_完整连听v1.{wav,mp3}`：全曲 5.0–252.0 s，共 247 s，−14.0 LUFS。
- 各区响度：01–10 都在 −14.0 ± 0.1 LUFS；尾声 −16.9。
- 还没做：序曲 0–5 s（MIDI 有，没有 Suno 版本）。
