# Recording script

`audio-recording-script.csv` is the list to record. One row is one MP3.

| Column | What to do with it |
|---|---|
| id | File name. `bas-1` becomes `bas-1.mp3`. Do not rename it. |
| papiamentu | The line to say. Cloze braces from the course are already removed. |
| english | The meaning, for the speaker. Do not read this aloud. |

Holiday lines are at the bottom. Their ids start with `hol-`.

Record a person, in one take, from `docs/audio-reading-script.md` (the same list is also `docs/audio-reading-script.pdf`). Commercial text-to-speech does not support Papiamentu, and Meta MMS is not licensed for this app, so do not generate the files with a voice model.

The printed script is numbered in this CSV’s order and split into batches of 50. Say the Papiamentu line, then pause for about a second. The number is optional. If you say it, keep it in the same breath as the phrase.

Cut the take into one MP3 per id:

```bash
python3 -m pip install -r tools/requirements.txt
python3 tools/split_phrase_recording.py take.wav --out build/phrase-audio
```

The report says whether the piece count matches the CSV. A mismatch is saved as `unmatched-001.mp3` and is not given a phrase id. Add `--dry-run` to count the pauses without writing the audio.

Put the finished files on the website as `docs/audio/<id>.mp3` on the `gh-pages` branch. The app loads:

`https://biohackfrequencies.github.io/Abc-Island-Lingo/audio/<id>.mp3`

A copy in `public/audio/<id>.mp3` plays offline and is used before the website file. If no file exists, the play button stays hidden.

After course words change, regenerate the CSV:

```bash
npx tsx scripts/export-audio-script.ts
```
