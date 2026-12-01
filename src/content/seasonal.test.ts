import assert from 'node:assert/strict';
import { test } from 'node:test';
import {
    getBundledSeasonalContent,
    getSeasonalLesson,
    isSeasonalWindowOpen,
    parseMonthDay,
    seasonalViews,
    toPlayableSeasonalLesson,
    validateSeasonalContent,
} from './seasonal.ts';

const lesson = getBundledSeasonalContent().lessons[0];

test('the holiday window repeats from 1 December through 10 January', () => {
    assert.equal(isSeasonalWindowOpen('12-01', '01-10', '2026-12-01'), true);
    assert.equal(isSeasonalWindowOpen('12-01', '01-10', '2026-12-31'), true);
    assert.equal(isSeasonalWindowOpen('12-01', '01-10', '2027-01-01'), true);
    assert.equal(isSeasonalWindowOpen('12-01', '01-10', '2027-01-10'), true);
    assert.equal(isSeasonalWindowOpen('12-01', '01-10', '2027-01-11'), false);
    assert.equal(isSeasonalWindowOpen('12-01', '01-10', '2026-11-30'), false);
    assert.equal(parseMonthDay('02-30'), null);
    assert.equal(parseMonthDay('13-01'), null);
});

test('the bundled holiday lesson is free, in season, and still listed afterward', () => {
    assert.ok(lesson);
    assert.equal(lesson.id, 'season-bon-pasku');
    assert.equal(lesson.premium, false);
    assert.equal(lesson.keepReachable, true);
    assert.equal(lesson.showFrom, '12-01');
    assert.equal(lesson.showUntil, '01-10');
    assert.equal(lesson.title, 'Bon Pasku i Felis Aña Nobo!');
    assert.ok(lesson.phrases.length >= 15 && lesson.phrases.length <= 25);
    assert.equal(getSeasonalLesson(lesson.id)?.premium, false);

    const inSeason = seasonalViews(getBundledSeasonalContent(), '2026-12-01');
    assert.equal(inSeason.length, 1);
    assert.equal(inSeason[0].highlighted, true);
    const afterward = seasonalViews(getBundledSeasonalContent(), '2026-02-01');
    assert.equal(afterward.length, 1);
    assert.equal(afterward[0].highlighted, false);
    assert.equal(seasonalViews(getBundledSeasonalContent(), '2026-02-01', true)[0].highlighted, true);
});

test('holiday Papiamentu uses the Curaçao and Bonaire spellings', () => {
    const papiamentu = [
        ...lesson.phrases.map((phrase) => phrase.papiamento),
        ...lesson.questions.flatMap((question) => [question.answer, ...(question.options ?? [])]),
    ];
    for (const line of papiamentu) {
        const folded = line.toLowerCase();
        assert.equal(folded.includes('feliz'), false, line);
        assert.equal(folded.includes('kadou'), false, line);
        assert.equal(folded.includes('fuegu'), false, line);
    }
    const byId = new Map(lesson.phrases.map((phrase) => [phrase.id, phrase.papiamento]));
    assert.equal(byId.get('hol-bon-pasku'), 'Bon Pasku');
    assert.equal(byId.get('hol-felis-ana-nobo'), 'Felis Aña Nobo');
    assert.equal(byId.get('hol-pasku-di-nasementu'), 'Pasku di Nasementu');
    assert.equal(byId.get('hol-regalo'), 'Regalo');
    assert.equal(byId.get('hol-pagara'), 'Pagara');
});

test('every holiday phrase is practiced and every audio id belongs to a phrase', () => {
    const phraseIds = new Set(lesson.phrases.map((phrase) => phrase.id));
    const practiced = new Set(lesson.questions.map((question) => question.audio));
    assert.equal(practiced.size, lesson.phrases.length);
    for (const id of phraseIds) assert.ok(practiced.has(id));
    const playable = toPlayableSeasonalLesson(lesson);
    assert.equal(playable.questions.length, lesson.questions.length);
    assert.equal(playable.questions[0].audio, 'hol-bon-pasku');
});

test('a seasonal file with markup or a bad date is ignored', () => {
    assert.equal(validateSeasonalContent(null), null);
    assert.equal(validateSeasonalContent({ lessons: [{ id: 'not-seasonal' }] }), null);
    const broken = structuredClone(getBundledSeasonalContent()) as unknown as { lessons: Array<Record<string, unknown>> };
    broken.lessons[0].showFrom = '13-40';
    assert.equal(validateSeasonalContent(broken), null);
    broken.lessons[0].showFrom = '12-01';
    broken.lessons[0].title = '<script>';
    assert.equal(validateSeasonalContent(broken), null);
});
