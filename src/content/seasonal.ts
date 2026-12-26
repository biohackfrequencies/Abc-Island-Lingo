import bundledFile from '../../content/seasonal.json';
import type { Language, Lesson, Question } from '../types';

/**
 * Text file on the public website. Editing it does not install code.
 * The site root is the docs folder on the gh-pages branch.
 */
export const SEASONAL_CONTENT_URL =
    'https://biohackfrequencies.github.io/Abc-Island-Lingo/seasonal.json';

const CACHE_KEY = 'abc-island-lingo-seasonal-content-v1';
const LEVELS = ['A1', 'A2', 'B1', 'B2', 'C1'] as const;
const QUESTION_TYPES = ['multiple-choice', 'spelling', 'translate', 'order'] as const;
const PARTS = ['noun', 'verb', 'adjective', 'phrase', 'other'] as const;
const MONTH_LENGTHS = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];

export interface SeasonalPhrase {
    id: string;
    papiamento: string;
    en: string;
    nl: string;
    es: string;
    partOfSpeech: 'noun' | 'verb' | 'adjective' | 'phrase' | 'other';
}

export interface SeasonalQuestion {
    type: 'multiple-choice' | 'spelling' | 'translate' | 'order';
    prompt: string | Record<Language, string>;
    options?: string[];
    answer: string;
    audio?: string;
    explanation?: Record<Language, string>;
}

export interface SeasonalLesson {
    id: string;
    title: string;
    premium: boolean;
    level: 'A1' | 'A2' | 'B1' | 'B2' | 'C1';
    description: Record<Language, string>;
    /** Month-day, repeating every year. Example: 12-01. */
    showFrom: string;
    /** Month-day, repeating every year. A date before showFrom wraps past New Year. */
    showUntil: string;
    /** Stay in the lesson list after the highlighted window closes. */
    keepReachable: boolean;
    phrases: SeasonalPhrase[];
    questions: SeasonalQuestion[];
}

export interface SeasonalContent {
    lessons: SeasonalLesson[];
}

export interface SeasonalView {
    lesson: SeasonalLesson;
    highlighted: boolean;
}

function isRecord(value: unknown): value is Record<string, unknown> {
    return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function cleanString(value: unknown, max: number): string | null {
    if (typeof value !== 'string') return null;
    const trimmed = value.trim();
    if (!trimmed || trimmed.length > max) return null;
    if (/[<>]/.test(trimmed)) return null;
    for (let index = 0; index < trimmed.length; index += 1) {
        if (trimmed.charCodeAt(index) < 32) return null;
    }
    return trimmed;
}

function localized(value: unknown, max: number): Record<Language, string> | null {
    if (!isRecord(value)) return null;
    const en = cleanString(value.en, max);
    const nl = cleanString(value.nl, max);
    const es = cleanString(value.es, max);
    if (!en || !nl || !es) return null;
    return { en, nl, es };
}

function promptOf(value: unknown): SeasonalQuestion['prompt'] | null {
    const single = cleanString(value, 300);
    if (single) return single;
    return localized(value, 300);
}

export function parseMonthDay(value: string): { month: number; day: number } | null {
    const match = /^(\d{2})-(\d{2})$/.exec(value);
    if (!match) return null;
    const month = Number(match[1]);
    const day = Number(match[2]);
    if (month < 1 || month > 12 || day < 1 || day > MONTH_LENGTHS[month - 1]) return null;
    return { month, day };
}

function monthDayNumber(month: number, day: number): number {
    return month * 100 + day;
}

/** True when today (YYYY-MM-DD) falls in a repeating window. A later start wraps into January. */
export function isSeasonalWindowOpen(showFrom: string, showUntil: string, today: string): boolean {
    const start = parseMonthDay(showFrom);
    const end = parseMonthDay(showUntil);
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(today);
    if (!start || !end || !match) return false;
    const month = Number(match[2]);
    const day = Number(match[3]);
    if (month < 1 || month > 12 || day < 1 || day > 31) return false;
    const current = monthDayNumber(month, day);
    const startValue = monthDayNumber(start.month, start.day);
    const endValue = monthDayNumber(end.month, end.day);
    if (startValue <= endValue) return current >= startValue && current <= endValue;
    return current >= startValue || current <= endValue;
}

export function seasonalViews(content: SeasonalContent, today: string, forceHighlight = false): SeasonalView[] {
    const views: SeasonalView[] = [];
    for (const lesson of content.lessons) {
        const highlighted = forceHighlight || isSeasonalWindowOpen(lesson.showFrom, lesson.showUntil, today);
        if (!highlighted && !lesson.keepReachable) continue;
        views.push({ lesson, highlighted });
    }
    return views;
}

function lessonId(value: unknown): string | null {
    const id = cleanString(value, 48);
    if (!id || !/^season-[a-z0-9-]+$/.test(id)) return null;
    return id;
}

export function isPhraseId(value: string): boolean {
    return /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(value) && value.length <= 48;
}

function phraseOf(value: unknown, seen: Set<string>): SeasonalPhrase | null {
    if (!isRecord(value)) return null;
    const id = cleanString(value.id, 48);
    const papiamento = cleanString(value.papiamento, 200);
    const text = localized(value, 200);
    const part = value.partOfSpeech;
    if (!id || !isPhraseId(id) || seen.has(id) || !papiamento || !text) return null;
    if (typeof part !== 'string' || !PARTS.includes(part as SeasonalPhrase['partOfSpeech'])) return null;
    seen.add(id);
    return { id, papiamento, ...text, partOfSpeech: part as SeasonalPhrase['partOfSpeech'] };
}

function questionOf(value: unknown, phraseIds: Set<string>): SeasonalQuestion | null {
    if (!isRecord(value)) return null;
    const type = value.type;
    if (typeof type !== 'string' || !QUESTION_TYPES.includes(type as SeasonalQuestion['type'])) return null;
    const prompt = promptOf(value.prompt);
    const answer = cleanString(value.answer, 200);
    if (!prompt || !answer) return null;
    const kind = type as SeasonalQuestion['type'];
    let options: string[] | undefined;
    if (kind === 'spelling') {
        if (value.options !== undefined) return null;
    } else {
        if (!Array.isArray(value.options) || value.options.length < 2 || value.options.length > 8) return null;
        options = [];
        for (const option of value.options) {
            const text = cleanString(option, 120);
            if (!text) return null;
            options.push(text);
        }
        if (kind === 'order') {
            if (options.join(' ') !== answer) return null;
        } else if (!options.includes(answer)) {
            return null;
        }
    }
    let audio: string | undefined;
    if (value.audio !== undefined) {
        const id = cleanString(value.audio, 48);
        if (!id || !phraseIds.has(id)) return null;
        audio = id;
    }
    let explanation: Record<Language, string> | undefined;
    if (value.explanation !== undefined) {
        const text = localized(value.explanation, 300);
        if (!text) return null;
        explanation = text;
    }
    return { type: kind, prompt, options, answer, audio, explanation };
}

function lessonOf(value: unknown, seen: Set<string>): SeasonalLesson | null {
    if (!isRecord(value)) return null;
    const id = lessonId(value.id);
    const title = cleanString(value.title, 80);
    const description = localized(value.description, 240);
    const showFrom = cleanString(value.showFrom, 5);
    const showUntil = cleanString(value.showUntil, 5);
    const level = typeof value.level === 'string' && LEVELS.includes(value.level as SeasonalLesson['level'])
        ? value.level as SeasonalLesson['level']
        : null;
    if (!id || seen.has(id) || !title || !description || !level || typeof value.premium !== 'boolean') return null;
    if (typeof value.keepReachable !== 'boolean' || !showFrom || !showUntil) return null;
    if (!parseMonthDay(showFrom) || !parseMonthDay(showUntil)) return null;
    if (!Array.isArray(value.phrases) || value.phrases.length < 1 || value.phrases.length > 40) return null;
    if (!Array.isArray(value.questions) || value.questions.length < 1 || value.questions.length > 40) return null;
    seen.add(id);
    const phrases: SeasonalPhrase[] = [];
    for (const entry of value.phrases) {
        const parsed = phraseOf(entry, seen);
        if (!parsed) return null;
        phrases.push(parsed);
    }
    const phraseIds = new Set(phrases.map((phrase) => phrase.id));
    const questions: SeasonalQuestion[] = [];
    for (const entry of value.questions) {
        const parsed = questionOf(entry, phraseIds);
        if (!parsed) return null;
        questions.push(parsed);
    }
    return {
        id,
        title,
        premium: value.premium,
        level,
        description,
        showFrom,
        showUntil,
        keepReachable: value.keepReachable,
        phrases,
        questions,
    };
}

/** Accept only text lessons. A file with markup, code, or an unknown shape is ignored. */
export function validateSeasonalContent(value: unknown): SeasonalContent | null {
    if (!isRecord(value)) return null;
    if (!Array.isArray(value.lessons) || value.lessons.length > 20) return null;
    const seen = new Set<string>();
    const lessons: SeasonalLesson[] = [];
    for (const entry of value.lessons) {
        const parsed = lessonOf(entry, seen);
        if (!parsed) return null;
        lessons.push(parsed);
    }
    return { lessons };
}

export function toPlayableSeasonalLesson(lesson: SeasonalLesson): Lesson {
    const questions: Question[] = lesson.questions.map((question, index) => ({
        id: `${lesson.id}-q${index + 1}`,
        type: question.type,
        prompt: question.prompt,
        options: question.options,
        correctAnswer: question.answer,
        explanation: question.explanation,
        audio: question.audio,
        sourceId: question.audio,
        sourceIds: question.audio ? [question.audio] : undefined,
    }));
    return {
        id: lesson.id,
        category: 'Pasku',
        level: lesson.level,
        title: lesson.title,
        topic: lesson.description.en,
        description: lesson.description,
        questions,
    };
}

function storage(): Storage | null {
    try {
        if (typeof localStorage === 'undefined') return null;
        return localStorage;
    } catch {
        return null;
    }
}

export function readCachedSeasonalContent(): SeasonalContent | null {
    const store = storage();
    if (!store) return null;
    try {
        const raw = store.getItem(CACHE_KEY);
        if (!raw) return null;
        const parsed = validateSeasonalContent(JSON.parse(raw));
        return parsed ? withoutRetiredLessons(parsed) : null;
    } catch {
        return null;
    }
}

/** The Christmas lesson is retired. A cached or remote copy must not bring it back. */
const RETIRED_SEASONAL_IDS = new Set(['season-bon-pasku']);

function withoutRetiredLessons(content: SeasonalContent): SeasonalContent {
    return { lessons: content.lessons.filter((lesson) => !RETIRED_SEASONAL_IDS.has(lesson.id)) };
}

const parsedBundle = validateSeasonalContent(bundledFile);
if (!parsedBundle) {
    throw new Error('content/seasonal.json is not valid seasonal content');
}
const bundled: SeasonalContent = withoutRetiredLessons(parsedBundle);

let active: SeasonalContent = withoutRetiredLessons(readCachedSeasonalContent() ?? bundled);
const listeners = new Set<(content: SeasonalContent) => void>();
let refreshPromise: Promise<void> | null = null;

export function getBundledSeasonalContent(): SeasonalContent {
    return bundled;
}

export function getActiveSeasonalContent(): SeasonalContent {
    return active;
}

export function getSeasonalLesson(id: string): SeasonalLesson | null {
    return active.lessons.find((lesson) => lesson.id === id) ?? null;
}

function publish(content: SeasonalContent) {
    active = withoutRetiredLessons(content);
    const store = storage();
    if (store) {
        try {
            store.setItem(CACHE_KEY, JSON.stringify(active));
        } catch {
            // The in-memory copy still works for this visit.
        }
    }
    listeners.forEach((listener) => listener(active));
}

export function subscribeSeasonalContent(listener: (content: SeasonalContent) => void): () => void {
    listeners.add(listener);
    return () => listeners.delete(listener);
}

export async function fetchSeasonalContent(signal?: AbortSignal): Promise<SeasonalContent | null> {
    const response = await fetch(SEASONAL_CONTENT_URL, { signal, cache: 'no-store' });
    if (!response.ok) return null;
    const type = response.headers.get('content-type') ?? '';
    if (type.includes('text/html')) return null;
    return validateSeasonalContent(await response.json());
}

/** Download once per app launch. A failure keeps the cached or bundled copy. */
export function refreshSeasonalContent(): Promise<void> {
    if (!refreshPromise) {
        const controller = new AbortController();
        const timeout = setTimeout(() => controller.abort(), 8000);
        refreshPromise = fetchSeasonalContent(controller.signal)
            .then((next) => {
                if (next) publish(next);
            })
            .catch(() => {
                // Offline, blocked, or not valid JSON. Keep what is already on the device.
            })
            .finally(() => clearTimeout(timeout));
    }
    return refreshPromise;
}
