import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { getBundledSeasonalContent, isPhraseId } from '../content/seasonal.ts';
import { vocabulary } from '../data/vocabulary.ts';
import { recordingCsv, readingScriptMarkdown, recordingRows } from './audioScript.ts';

test('the recording script lists every course phrase and every holiday phrase', () => {
    const rows = recordingRows();
    const ids = rows.map((row) => row.id);
    assert.equal(new Set(ids).size, ids.length);
    for (const id of ids) assert.equal(isPhraseId(id), true, id);
    for (const entry of vocabulary) {
        const row = rows.find((item) => item.id === entry.id);
        assert.ok(row, entry.id);
        assert.equal(row.english, entry.meanings.en);
        assert.equal(row.papiamentu.includes('{'), false);
        assert.equal(row.papiamentu.includes('}'), false);
    }
    for (const lesson of getBundledSeasonalContent().lessons) {
        for (const phrase of lesson.phrases) {
            const row = rows.find((item) => item.id === phrase.id);
            assert.equal(row?.papiamentu, phrase.papiamento);
            assert.equal(row?.english, phrase.en);
        }
    }
    const file = readFileSync(new URL('../../docs/audio-recording-script.csv', import.meta.url), 'utf8');
    assert.equal(file, recordingCsv(rows));
    assert.ok(rows.length >= vocabulary.length + 15);

    const script = readFileSync(new URL('../../docs/audio-reading-script.md', import.meta.url), 'utf8');
    assert.equal(script, readingScriptMarkdown(rows));
    const numbered = [...script.matchAll(/^(\d+)\. \*\*(.+)\*\*$/gm)];
    assert.equal(numbered.length, rows.length);
    assert.equal(numbered[0][1], '1');
    assert.equal(numbered[0][2], rows[0].papiamentu);
    assert.equal(numbered[49][1], '50');
    assert.equal(numbered[50][1], '51');
    assert.match(script, /## Batch 2 of \d+ — 51 to /);
    assert.equal(numbered[rows.length - 1][1], String(rows.length));
    assert.equal(numbered[rows.length - 1][2], rows[rows.length - 1].papiamentu);
    rows.forEach((row, index) => {
        assert.ok(script.includes(`\`${row.id}\` · ${row.english} · optional: Number ${index + 1}`), row.id);
    });
});
