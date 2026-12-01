# Recording script

`audio-recording-script.csv` is the list to record. One row is one MP3.

| Column | What to do with it |
|---|---|
| id | File name. `bas-1` becomes `bas-1.mp3`. Do not rename it. |
| papiamentu | The line to say. Cloze braces from the course are already removed. |
| english | The meaning, for the speaker. Do not read this aloud. |

Holiday lines are at the bottom. Their ids start with `hol-`.

Record a person. Commercial text-to-speech does not support Papiamentu, and Meta MMS is not licensed for this app, so do not generate the files with a voice model.

Put the finished files on the website as `docs/audio/<id>.mp3` on the `gh-pages` branch. The app loads:

`https://biohackfrequencies.github.io/Abc-Island-Lingo/audio/<id>.mp3`

A copy in `public/audio/<id>.mp3` plays offline and is used before the website file. If no file exists, the play button stays hidden.

After course words change, regenerate the CSV:

```bash
npx tsx scripts/export-audio-script.ts
```
