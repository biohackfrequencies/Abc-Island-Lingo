import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { Question } from '../types/index.ts';
import { PHRASE_AUDIO_BASE, phraseAudioUrls, phraseIdForQuestion } from './phraseAudio.ts';

test('phrase audio urls stay on the phrase id', () => {
    assert.deepEqual(phraseAudioUrls('hol-bon-pasku'), {
        local: '/audio/hol-bon-pasku.mp3',
        remote: `${PHRASE_AUDIO_BASE}hol-bon-pasku.mp3`,
    });
    assert.deepEqual(phraseAudioUrls('bas-1'), {
        local: '/audio/bas-1.mp3',
        remote: `${PHRASE_AUDIO_BASE}bas-1.mp3`,
    });
    assert.equal(phraseAudioUrls('../secret'), null);
    assert.equal(phraseAudioUrls('https://evil.example/a'), null);
});

test('a lesson play button uses one phrase id', () => {
    const spelling: Question = {
        id: 'q',
        type: 'spelling',
        prompt: 'Gift',
        correctAnswer: 'Regalo',
        audio: 'hol-regalo',
    };
    assert.equal(phraseIdForQuestion(spelling), 'hol-regalo');

    const course: Question = {
        id: 'q2',
        type: 'multiple-choice',
        prompt: 'Hello',
        correctAnswer: 'Bon dia',
        sourceId: 'bas-1',
        sourceIds: ['bas-1'],
    };
    assert.equal(phraseIdForQuestion(course), 'bas-1');

    const match: Question = {
        id: 'q3',
        type: 'match',
        prompt: 'Match',
        correctAnswer: 'a',
        sourceId: 'bas-1',
        sourceIds: ['bas-1', 'bas-2'],
    };
    assert.equal(phraseIdForQuestion(match), undefined);
});
