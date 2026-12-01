import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { getBundledSeasonalContent, isPhraseId } from '../content/seasonal.ts';
import { vocabulary } from '../data/vocabulary.ts';
import { recordingCsv, recordingRows } from './audioScript.ts';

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
});
