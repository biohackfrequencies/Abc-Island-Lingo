import assert from 'node:assert/strict';
import { test } from 'node:test';
import {
    getActiveSeasonalContent,
    getBundledSeasonalContent,
    getSeasonalLesson,
    isSeasonalWindowOpen,
    parseMonthDay,
    seasonalViews,
    validateSeasonalContent,
} from './seasonal.ts';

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

test('the Christmas lesson is gone from the bundled copy and cannot stay reachable', () => {
    assert.deepEqual(getBundledSeasonalContent().lessons, []);
    assert.equal(getSeasonalLesson('season-bon-pasku'), null);
    assert.deepEqual(seasonalViews(getActiveSeasonalContent(), '2026-12-26', true), []);
    assert.equal(validateSeasonalContent({ lessons: [] })?.lessons.length, 0);
});


test('a seasonal file with markup or a bad date is ignored', () => {
    assert.equal(validateSeasonalContent(null), null);
    assert.equal(validateSeasonalContent({ lessons: [{ id: 'not-seasonal' }] }), null);
});
