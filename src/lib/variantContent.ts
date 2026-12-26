import { conversations, type Conversation } from '../data/conversations';
import { vocabulary, type VocabEntry } from '../data/vocabulary';
import type { SeasonalContent, SeasonalLesson } from '../content/seasonal';
import type { RemoteContent, RemoteLesson } from '../content/remote';
import type { DictionaryEntry, Language, Lesson, LessonConfig, Question } from '../types';
import { localizeLanguageMentions, localizeOrderOptions, localizePapiamento, type IslandVariant } from './island';

function localizeTip(tip: VocabEntry['culturalTip'], variant: IslandVariant, id: string): VocabEntry['culturalTip'] {
    if (!tip) return tip;
    if (variant === 'aruba' && id === 'trans-3') {
        return {
            en: "On Aruba the public bus is the 'Bus'. 'Autobus' is the same vehicle.",
            nl: "Op Aruba is de openbare bus de 'Bus'. 'Autobus' is hetzelfde voertuig.",
            es: "En Aruba el autobús público es el 'Bus'. 'Autobus' es el mismo vehículo.",
        };
    }
    if (variant !== 'aruba') return tip;
    return {
        en: localizePapiamento(tip.en, variant),
        nl: localizePapiamento(tip.nl, variant),
        es: localizePapiamento(tip.es, variant),
    };
}

export function localizeVocabEntry(entry: VocabEntry, variant: IslandVariant): VocabEntry {
    if (variant !== 'aruba') return entry;
    return {
        ...entry,
        papiamento: localizePapiamento(entry.papiamento, variant),
        culturalTip: localizeTip(entry.culturalTip, variant, entry.id),
    };
}

export function vocabularyFor(variant: IslandVariant): VocabEntry[] {
    return variant === 'aruba' ? vocabulary.map((entry) => localizeVocabEntry(entry, variant)) : vocabulary;
}

export function vocabById(id: string, variant: IslandVariant): VocabEntry | undefined {
    const entry = vocabulary.find((item) => item.id === id);
    return entry ? localizeVocabEntry(entry, variant) : undefined;
}

export function conversationsFor(variant: IslandVariant): Conversation[] {
    if (variant !== 'aruba') return conversations;
    return conversations.map((conversation) => ({
        ...conversation,
        lines: conversation.lines.map((line) => ({
            ...line,
            text: localizePapiamento(line.text, variant),
        })),
    }));
}

export function localizeLessonConfig(config: LessonConfig, variant: IslandVariant): LessonConfig {
    if (variant !== 'aruba') return config;
    return {
        ...config,
        title: localizePapiamento(config.title, variant),
        category: localizePapiamento(config.category, variant),
        description: {
            en: localizePapiamento(config.description.en, variant),
            nl: localizePapiamento(config.description.nl, variant),
            es: localizePapiamento(config.description.es, variant),
        },
    };
}

function localizePrompt(prompt: Question['prompt'], variant: IslandVariant, language: Language): Question['prompt'] {
    if (typeof prompt === 'string') {
        return localizeLanguageMentions(localizePapiamento(prompt, variant), variant, language);
    }
    return {
        en: localizeLanguageMentions(localizePapiamento(prompt.en, variant), variant, 'en'),
        nl: localizeLanguageMentions(localizePapiamento(prompt.nl, variant), variant, 'nl'),
        es: localizeLanguageMentions(localizePapiamento(prompt.es, variant), variant, 'es'),
    };
}

function uniqueOptions(correct: string, options: string[]): string[] {
    const seen = new Set<string>();
    const result: string[] = [];
    for (const option of [correct, ...options]) {
        const key = option.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();
        if (!option || seen.has(key)) continue;
        seen.add(key);
        result.push(option);
    }
    return result;
}

export function localizeQuestion(question: Question, variant: IslandVariant, language: Language): Question {
    if (variant !== 'aruba') {
        return {
            ...question,
            prompt: localizePrompt(question.prompt, variant, language),
        };
    }
    const options = Array.isArray(question.options)
        ? (question.type === 'order'
            ? localizeOrderOptions(question.options, variant)
            : question.options.map((option) => (
                option.startsWith('/') || option.includes('/assets/')
                    ? option
                    : localizePapiamento(option, variant)
            )))
        : question.options;
    const correctAnswer = typeof question.correctAnswer === 'string'
        && !question.correctAnswer.includes('/assets/')
        && question.type !== 'translate'
        && question.type !== 'true-false'
        ? localizePapiamento(question.correctAnswer, variant)
        : question.correctAnswer;
    const next: Question = {
        ...question,
        prompt: localizePrompt(question.prompt, variant, language),
        options: Array.isArray(options) && typeof correctAnswer === 'string' && question.type !== 'order' && question.type !== 'tap-picture'
            ? uniqueOptions(correctAnswer, options)
            : options,
        correctAnswer,
        explanation: question.explanation
            ? (typeof question.explanation === 'string'
                ? localizePapiamento(question.explanation, variant)
                : {
                    en: localizePapiamento(question.explanation.en, variant),
                    nl: localizePapiamento(question.explanation.nl, variant),
                    es: localizePapiamento(question.explanation.es, variant),
                })
            : question.explanation,
        culturalTip: question.culturalTip
            ? (typeof question.culturalTip === 'string'
                ? localizePapiamento(question.culturalTip, variant)
                : {
                    en: localizePapiamento(question.culturalTip.en, variant),
                    nl: localizePapiamento(question.culturalTip.nl, variant),
                    es: localizePapiamento(question.culturalTip.es, variant),
                })
            : question.culturalTip,
        dialogueLines: question.dialogueLines?.map((line) => ({
            ...line,
            text: localizePapiamento(line.text, variant),
        })),
        pairs: question.pairs?.map((pair) => ({
            ...pair,
            left: localizePapiamento(pair.left, variant),
        })),
    };
    return next;
}

export function localizeLesson(lesson: Lesson, variant: IslandVariant, language: Language): Lesson {
    return {
        ...lesson,
        title: localizePapiamento(lesson.title, variant),
        category: localizePapiamento(lesson.category, variant),
        description: {
            en: localizeLanguageMentions(lesson.description.en, variant, 'en'),
            nl: lesson.description.nl,
            es: localizeLanguageMentions(lesson.description.es, variant, 'es'),
        },
        questions: lesson.questions.map((question) => localizeQuestion(question, variant, language)),
    };
}

export function localizeSeasonalLesson(lesson: SeasonalLesson, variant: IslandVariant): SeasonalLesson {
    const phrases = lesson.phrases.map((phrase) => ({
        ...phrase,
        papiamento: localizePapiamento(phrase.papiamento, variant),
    }));
    const questions = lesson.questions.map((question) => {
        const answer = localizePapiamento(question.answer, variant);
        const options = question.options
            ? (question.type === 'order'
                ? localizeOrderOptions(question.options, variant)
                : uniqueOptions(answer, question.options.map((option) => localizePapiamento(option, variant))))
            : question.options;
        return {
            ...question,
            prompt: typeof question.prompt === 'string'
                ? localizeLanguageMentions(question.prompt, variant, 'en')
                : {
                    en: localizeLanguageMentions(question.prompt.en, variant, 'en'),
                    nl: question.prompt.nl,
                    es: localizeLanguageMentions(question.prompt.es, variant, 'es'),
                },
            options,
            answer: question.type === 'order' && options ? options.join(' ') : answer,
            explanation: question.explanation
                ? {
                    en: localizePapiamento(question.explanation.en, variant),
                    nl: localizePapiamento(question.explanation.nl, variant),
                    es: localizePapiamento(question.explanation.es, variant),
                }
                : question.explanation,
        };
    });
    return {
        ...lesson,
        title: localizePapiamento(lesson.title, variant),
        description: {
            en: localizeLanguageMentions(lesson.description.en, variant, 'en'),
            nl: lesson.description.nl,
            es: localizeLanguageMentions(lesson.description.es, variant, 'es'),
        },
        phrases,
        questions,
    };
}

export function localizeSeasonalContent(content: SeasonalContent, variant: IslandVariant): SeasonalContent {
    return { lessons: content.lessons.map((lesson) => localizeSeasonalLesson(lesson, variant)) };
}

export function localizeRemoteLesson(lesson: RemoteLesson, variant: IslandVariant): RemoteLesson {
    return {
        ...lesson,
        title: localizePapiamento(lesson.title, variant),
        questions: lesson.questions.map((question) => {
            const answer = localizePapiamento(question.answer, variant);
            const options = question.options
                ? (question.type === 'order'
                    ? localizeOrderOptions(question.options, variant)
                    : uniqueOptions(answer, question.options.map((option) => localizePapiamento(option, variant))))
                : question.options;
            return {
                ...question,
                prompt: typeof question.prompt === 'string'
                    ? question.prompt
                    : {
                        en: localizeLanguageMentions(question.prompt.en, variant, 'en'),
                        nl: question.prompt.nl,
                        es: localizeLanguageMentions(question.prompt.es, variant, 'es'),
                    },
                options,
                answer: question.type === 'order' && options ? options.join(' ') : answer,
            };
        }),
    };
}

export function localizeRemoteContent(content: RemoteContent, variant: IslandVariant): RemoteContent {
    return {
        phraseOfTheWeek: {
            ...content.phraseOfTheWeek,
            papiamento: localizePapiamento(content.phraseOfTheWeek.papiamento, variant),
        },
        vocabulary: content.vocabulary.map((entry) => ({
            ...entry,
            papiamento: localizePapiamento(entry.papiamento, variant),
        })),
        lessons: content.lessons.map((lesson) => localizeRemoteLesson(lesson, variant)),
    };
}

export function localizeDictionaryEntry(entry: DictionaryEntry, variant: IslandVariant): DictionaryEntry {
    return { ...entry, papiamento: localizePapiamento(entry.papiamento, variant) };
}
