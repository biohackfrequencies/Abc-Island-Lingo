import assert from 'node:assert/strict';
import { test } from 'node:test';
import { getBundledSeasonalContent } from '../content/seasonal.ts';
import { getActiveRemoteContent } from '../content/remote.ts';
import { lessons } from '../data/lessons.ts';
import { vocabulary } from '../data/vocabulary.ts';
import { migratePersistedState } from './progress.ts';
import { localizePapiamento, toArubaPapiamento } from './island.ts';
import { localizeRemoteContent, localizeSeasonalContent, vocabularyFor } from './variantContent.ts';
import { generateLesson } from '../utils/lessonGenerator.ts';
import { displayPap } from '../utils/coursePlan.ts';

test('Aruba conversion keeps Bela as candle and uses sourced Aruba forms', () => {
    assert.equal(toArubaPapiamento('Kon ta bai?'), 'Con ta bay?');
    assert.equal(toArubaPapiamento('Bela'), 'Bela');
    assert.equal(toArubaPapiamento('Kandela'), 'Candela');
    assert.equal(toArubaPapiamento('Bon Pasku i Felis Aña Nobo!'), 'Bon Pasco y Feliz Aña Nobo!');
    assert.equal(toArubaPapiamento('Laman'), 'Lama');
    assert.equal(toArubaPapiamento('Kòfi'), 'Koffie');
    assert.equal(toArubaPapiamento('Salú'), 'Salud');
    assert.equal(toArubaPapiamento('Salu'), 'Salu');
    assert.equal(toArubaPapiamento('Dosshen'), 'Dos shen');
    assert.equal(localizePapiamento('Kon ta bai?', 'curacao'), 'Kon ta bai?');
});

test('both variants generate lessons whose answers match the selected spelling', () => {
    const basics = lessons.find((lesson) => lesson.id === 'l1-basics');
    assert.ok(basics);
    const curacao = generateLesson(basics, 'en', 'curacao');
    const aruba = generateLesson(basics, 'en', 'aruba');
    assert.equal(curacao.questions.length, aruba.questions.length);
    const curacaoText = JSON.stringify(curacao.questions);
    const arubaText = JSON.stringify(aruba.questions);
    assert.match(curacaoText, /Kon ta bai|Bon dia|Danki/);
    assert.doesNotMatch(arubaText, /Kon ta bai/);
    const arubaAll = lessons.map((lesson) => JSON.stringify(generateLesson(lesson, 'en', 'aruba').questions)).join('\n');
    assert.match(arubaAll, /Con ta bay/);
    assert.doesNotMatch(arubaAll, /Kon ta bai/);

    for (const variant of ['curacao', 'aruba'] as const) {
        const pool = vocabularyFor(variant);
        for (const lesson of lessons) {
            const generated = generateLesson(lesson, 'en', variant);
            for (const question of generated.questions) {
                if (Array.isArray(question.options) && question.type !== 'tap-picture' && question.type !== 'order') {
                    const keys = question.options.map((option) => option.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase());
                    assert.equal(new Set(keys).size, keys.length, `${variant} ${lesson.id} ${question.id} has duplicate options`);
                    assert.ok(question.options.length >= 2, `${variant} ${lesson.id} ${question.id} lost options`);
                }
                if (question.type === 'multiple-choice' || question.type === 'picture-word') {
                    assert.ok(Array.isArray(question.options) && question.options.includes(String(question.correctAnswer)));
                }
                if (question.type === 'order' && Array.isArray(question.options)) {
                    assert.deepEqual([...question.options].sort(), String(question.correctAnswer).split(' ').sort());
                }
                if (question.type === 'match' && question.pairs) {
                    const left = question.pairs.map((pair) => pair.left.toLowerCase());
                    assert.equal(new Set(left).size, left.length, `${variant} ${lesson.id} match has duplicate tiles`);
                }
            }
        }
        const greeting = pool.find((entry) => entry.id === 'bas-10');
        assert.ok(greeting);
        assert.equal(displayPap(greeting), variant === 'aruba' ? 'Con ta bay?' : 'Kon ta bai?');
    }
});

test('holiday and remote content convert for Aruba without changing the cached source text', () => {
    const seasonal = getBundledSeasonalContent();
    const arubaSeason = localizeSeasonalContent(seasonal, 'aruba');
    assert.equal(seasonal.lessons[0].title, 'Bon Pasku i Felis Aña Nobo!');
    assert.equal(arubaSeason.lessons[0].title, 'Bon Pasco y Feliz Aña Nobo!');
    assert.equal(arubaSeason.lessons[0].phrases.find((phrase) => phrase.id === 'hol-bela')?.papiamento, 'Bela');
    assert.equal(arubaSeason.lessons[0].phrases.find((phrase) => phrase.id === 'hol-ferf-kas')?.papiamento, 'Verf cas');
    const order = arubaSeason.lessons[0].questions.find((question) => question.type === 'order' && question.answer.includes('Pasco y'));
    assert.ok(order?.options?.includes('y'));
    assert.equal(order?.options?.includes('i'), false);

    const remote = getActiveRemoteContent();
    const arubaRemote = localizeRemoteContent(remote, 'aruba');
    assert.equal(remote.phraseOfTheWeek.papiamento, 'Kon ta bai?');
    assert.equal(arubaRemote.phraseOfTheWeek.papiamento, 'Con ta bay?');
    assert.equal(arubaRemote.vocabulary[0].papiamento, 'Dushi Corsou');
    assert.equal(remote.vocabulary[0].papiamento, 'Dushi Kòrsou');
});

test('an older save keeps progress and purchase, and island choice can be stored later', () => {
    const migrated = migratePersistedState({
        language: 'nl',
        isPremium: true,
        completedLessons: ['l1-basics'],
        xp: 15,
        streak: 2,
        lastStudyDate: '2026-12-01',
        displayName: 'Anna',
        mistakes: [],
    }, 4);
    assert.equal(migrated.language, 'nl');
    assert.equal(migrated.isPremium, true);
    assert.deepEqual(migrated.completedLessons, ['l1-basics']);
    assert.equal(migrated.xp, 15);
    assert.equal(migrated.islandVariant, null);

    const chosen = migratePersistedState({ ...migrated, islandVariant: 'aruba' }, 5);
    assert.equal(chosen.islandVariant, 'aruba');
    assert.equal(chosen.isPremium, true);
    assert.deepEqual(chosen.completedLessons, ['l1-basics']);
});

test('switching variants does not change vocabulary ids', () => {
    const aruba = vocabularyFor('aruba');
    assert.equal(aruba.length, vocabulary.length);
    assert.deepEqual(aruba.map((entry) => entry.id), vocabulary.map((entry) => entry.id));
});
