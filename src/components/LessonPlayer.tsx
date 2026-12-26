import React, { useMemo, useRef, useState, useSyncExternalStore } from 'react';
import { useLocation, useParams, useNavigate } from 'react-router-dom';
import { Check, X } from 'lucide-react';
import { toPlayableLesson } from '../content/remote';
import { useRemoteContent } from '../content/useRemoteContent';
import { toPlayableSeasonalLesson } from '../content/seasonal';
import { useSeasonalContent } from '../content/useSeasonalContent';
import { lessons } from '../data/lessons';
import { messages } from '../i18n/messages';
import { isLessonLocked } from '../lib/progress';
import { useStore } from '../store/useStore';
import type { Language, Question } from '../types';
import { phraseIdForQuestion } from '../lib/phraseAudio';
import { resolvedVariant } from '../lib/island';
import { localizeLesson, localizeRemoteLesson, localizeSeasonalLesson } from '../lib/variantContent';
import { answerFeedback, generateLesson, matchKey, questionForPractice } from '../utils/lessonGenerator';
import { PaywallCard } from './PaywallCard';
import { PhraseAudioButton } from './PhraseAudioButton';

interface PlacedWord {
    word: string;
    bankIndex: number;
}

interface PracticeItem {
    key: string;
    lessonId: string;
    question: Question;
}

function subscribeHydration(onStoreChange: () => void) {
    const unsubStore = useStore.subscribe(onStoreChange);
    const unsubHydration = useStore.persist.onFinishHydration(onStoreChange);
    // Hydration can finish before this subscription is registered. Check again after the current turn.
    queueMicrotask(() => {
        if (useStore.persist.hasHydrated()) onStoreChange();
    });
    return () => {
        unsubStore();
        unsubHydration();
    };
}

function useHydrated() {
    return useSyncExternalStore(subscribeHydration, () => useStore.persist.hasHydrated(), () => false);
}

const CloseLessonButton: React.FC = () => {
    const navigate = useNavigate();
    const language = useStore((state) => state.language) ?? 'en';
    return (
        <button
            type="button"
            onClick={() => navigate('/dashboard')}
            data-testid="lesson-close"
            aria-label={messages[language].dismiss}
            className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-full border border-white/10 bg-slate-900/80 text-white"
        >
            <X size={24} />
        </button>
    );
};

const LessonMessage: React.FC<{ title: string; body?: string }> = ({ title, body }) => {
    const navigate = useNavigate();
    const language = useStore((state) => state.language) ?? 'en';
    return (
        <div className="flex h-[100dvh] flex-col overflow-hidden bg-slate-900 text-white">
            <header className="safe-top sticky top-0 z-50 bg-slate-900 px-4 pb-3">
                <CloseLessonButton />
            </header>
            <div className="safe-bottom flex min-h-0 flex-1 flex-col items-center justify-center gap-3 px-6 text-center">
                <h1 className="text-2xl font-extrabold">{title}</h1>
                {body && <p className="max-w-md text-gray-300">{body}</p>}
                <button type="button" onClick={() => navigate('/dashboard')} className="mt-4 rounded-xl bg-brand-teal px-6 py-3 font-bold text-slate-900">
                    {messages[language].backHome}
                </button>
            </div>
        </div>
    );
};

const LockedLesson: React.FC<{ title: string }> = ({ title }) => {
    const language = (useStore((state) => state.language) ?? 'en') as Language;
    const copy = messages[language];
    return (
        <div className="flex h-[100dvh] flex-col overflow-hidden bg-slate-900 text-white" data-testid="locked-lesson">
            <header className="safe-top sticky top-0 z-50 bg-slate-900 px-4 pb-3">
                <CloseLessonButton />
            </header>
            <div className="safe-bottom min-h-0 flex-1 overflow-y-auto px-6">
                <p className="text-sm font-bold uppercase tracking-wide text-brand-teal">{copy.lessonLockedTitle}</p>
                <h1 className="mb-2 mt-2 text-3xl font-extrabold">{title}</h1>
                <p className="mb-6 text-gray-300">{copy.lessonLockedBody}</p>
                <PaywallCard />
            </div>
        </div>
    );
};

export const LessonPlayer: React.FC = () => {
    const { lessonId } = useParams();
    const location = useLocation();
    const isReview = location.pathname === '/review';
    const navigate = useNavigate();
    const completeLesson = useStore((state) => state.completeLesson);
    const recordMistake = useStore((state) => state.recordMistake);
    const clearMistake = useStore((state) => state.clearMistake);
    const mistakes = useStore((state) => state.mistakes);
    const language = useStore((state) => state.language);
    const islandVariant = resolvedVariant(useStore((state) => state.islandVariant));
    const isPremium = useStore((state) => state.isPremium);
    const currentLang = (language || 'en') as Language;
    const copy = messages[currentLang];
    const remote = useRemoteContent();
    const remoteLesson = remote.lessons.find((lesson) => lesson.id === lessonId) ?? null;
    const seasonal = useSeasonalContent();
    const seasonalLesson = seasonal.lessons.find((lesson) => lesson.id === lessonId) ?? null;
    const playableRemote = remoteLesson ? localizeRemoteLesson(remoteLesson, islandVariant) : null;
    const playableSeasonal = seasonalLesson ? localizeSeasonalLesson(seasonalLesson, islandVariant) : null;

    const lessonConfig = lessons.find(l => l.id === lessonId);
    const locked = !isReview && (seasonalLesson
        ? seasonalLesson.premium && !isPremium
        : remoteLesson
            ? remoteLesson.premium && !isPremium
            : !!lessonConfig && isLessonLocked(lessonConfig.unit, isPremium));

    const lesson = useMemo(() => {
        if (isReview || locked) return null;
        if (playableSeasonal) return localizeLesson(toPlayableSeasonalLesson(playableSeasonal), islandVariant, currentLang);
        if (playableRemote) return localizeLesson(toPlayableLesson(playableRemote), islandVariant, currentLang);
        if (!lessonConfig) return null;
        return generateLesson(lessonConfig, currentLang, islandVariant);
    }, [currentLang, islandVariant, isReview, lessonConfig, locked, playableRemote, playableSeasonal]);

    const [currentIndex, setCurrentIndex] = useState(0);
    const [selectedOption, setSelectedOption] = useState<string | null>(null);
    const [isCorrect, setIsCorrect] = useState<boolean | null>(null);
    const [placed, setPlaced] = useState<PlacedWord[]>([]);
    const [matchLeft, setMatchLeft] = useState<string | null>(null);
    const [matchPairs, setMatchPairs] = useState<{ left: string; right: string }[]>([]);
    const [round, setRound] = useState<'lesson' | 'review'>('lesson');
    const [reviewQueue, setReviewQueue] = useState<Question[]>([]);
    const sessionMisses = useRef<Map<string, Question>>(new Map());
    const hydrated = useHydrated();
    const [reviewItems, setReviewItems] = useState<PracticeItem[] | null>(null);
    if (isReview && hydrated && reviewItems === null) {
        setReviewItems(mistakes.map((item) => ({
            key: item.key,
            lessonId: item.lessonId,
            question: questionForPractice(item, currentLang, islandVariant),
        })));
    }

    const questions = isReview
        ? (reviewItems ?? []).map((item) => item.question)
        : round === 'review'
            ? reviewQueue
            : (lesson?.questions ?? []);

    const lessonTitle = isReview ? copy.reviewTitle : (playableSeasonal?.title ?? playableRemote?.title ?? (lessonConfig ? generateLesson(lessonConfig, currentLang, islandVariant).title : copy.lessonMissing));
    if (isReview && !reviewItems) return <div className="h-[100dvh] bg-slate-900" />;
    if (isReview && questions.length === 0) return <LessonMessage title={copy.reviewEmptyTitle} body={copy.reviewEmptyBody} />;
    if (!isReview && !seasonalLesson && !remoteLesson && !lessonConfig) return <LessonMessage title={copy.lessonMissing} />;
    if (locked) return <LockedLesson title={lessonTitle} />;
    if (!isReview && questions.length === 0) return <LessonMessage title={lessonTitle} body={copy.lessonEmpty} />;

    const currentQuestion = questions[currentIndex];
    if (!currentQuestion) return <LessonMessage title={lessonTitle} body={copy.lessonEmpty} />;
    const progress = (currentIndex / questions.length) * 100;
    const reviewing = isReview || round === 'review';

    // Helper to get content based on language
    const getLocalizedText = (content?: string | Record<string, string>): string => {
        if (!content) return '';
        if (typeof content === 'string') return content;
        return content[currentLang] || content['en'] || '';
    };

    const getLocalizedOptions = (): string[] => {
        const opt = currentQuestion.options;
        if (!opt) return [];
        if (Array.isArray(opt)) return opt;
        // It's a record
        const record = opt as Record<string, string[]>;
        return record[currentLang] || record['en'] || [];
    };

    const getCorrectAnswer = (): string | string[] => {
        const ans = currentQuestion.correctAnswer;
        if (typeof ans === 'string' || Array.isArray(ans)) return ans;
        // It's a localized record
        // Force type assertion or check since key access on union might be tricky?
        // Actually Record<Language, ...> and currentLang is string (or Language).
        // TypeScript shouldn't complain if currentLang is of type Language.
        // But ans is LocalizedAnswer which is complex.
        const record = ans as Record<string, string | string[]>;
        const localized = record[currentLang];
        // It could be string or string[], normalize
        return localized || record['en'] || '';
    };

    const normalizeText = (text: string) => {
        return text.normalize('NFD').replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
    };

    const practiceItem = isReview ? reviewItems?.[currentIndex] : null;
    const mistakeKey = practiceItem?.key ?? `${lesson?.id ?? lessonId ?? 'lesson'}:${currentQuestion.id}`;
    const mistakeLessonId = practiceItem?.lessonId ?? lesson?.id ?? lessonId ?? 'lesson';

    const resetAnswer = () => {
        setSelectedOption(null);
        setIsCorrect(null);
        setPlaced([]);
        setMatchLeft(null);
        setMatchPairs([]);
    };

    const chooseMatch = (side: 'left' | 'right', value: string) => {
        if (isCorrect !== null || currentQuestion.type !== 'match' || !currentQuestion.pairs) return;
        if (side === 'left') {
            setMatchLeft(value);
            return;
        }
        if (!matchLeft) return;
        const next = matchPairs.filter((pair) => pair.left !== matchLeft && pair.right !== value);
        next.push({ left: matchLeft, right: value });
        setMatchPairs(next);
        setMatchLeft(null);
        setSelectedOption(next.length === currentQuestion.pairs.length ? matchKey(next) : null);
    };

    const commitPlaced = (next: PlacedWord[]) => {
        setPlaced(next);
        setSelectedOption(next.length ? next.map((item) => item.word).join(' ') : null);
    };

    const handleCheck = () => {
        if (!selectedOption) return;

        const correctAns = getCorrectAnswer();
        let correct = false;

        // Use relaxed comparison: normalize both expected answer and user input
        if (Array.isArray(correctAns)) {
            correct = correctAns.some(a => normalizeText(a) === normalizeText(selectedOption));
        } else {
            correct = normalizeText(selectedOption) === normalizeText(correctAns as string);
        }

        if (correct) {
            clearMistake(mistakeKey);
            sessionMisses.current.delete(currentQuestion.id);
        } else {
            recordMistake({
                key: mistakeKey,
                lessonId: mistakeLessonId,
                questionId: currentQuestion.id,
                sourceId: currentQuestion.sourceId,
                question: currentQuestion,
                language: currentLang,
            });
            if (!isReview && round === 'lesson') {
                sessionMisses.current.set(currentQuestion.id, currentQuestion);
            }
        }

        setIsCorrect(correct);
    };

    const handleNext = () => {
        if (currentIndex < questions.length - 1) {
            setCurrentIndex(prev => prev + 1);
            resetAnswer();
            return;
        }
        if (!isReview && round === 'lesson' && sessionMisses.current.size > 0) {
            setReviewQueue([...sessionMisses.current.values()]);
            sessionMisses.current.clear();
            setRound('review');
            setCurrentIndex(0);
            resetAnswer();
            return;
        }
        if (!isReview && lesson) completeLesson(lesson.id);
        navigate('/dashboard');
    };

    const promptText = getLocalizedText(currentQuestion.prompt);
    const explanationText = getLocalizedText(currentQuestion.explanation);
    const displayedCorrectAnswer = answerFeedback(currentQuestion, currentLang, islandVariant);

    return (
        <div className="mx-auto flex h-[100dvh] w-full max-w-3xl flex-col overflow-hidden bg-gradient-to-b from-slate-900 to-slate-800 text-white shadow-2xl">
            <header className="safe-top sticky top-0 z-50 flex items-center gap-4 bg-slate-900/95 px-4 pb-3 backdrop-blur-sm">
                <CloseLessonButton />
                <div className="h-3 flex-1 overflow-hidden rounded-full bg-slate-800 md:h-4">
                    <div
                        className="h-full bg-brand-green transition-all duration-300 shadow-[0_0_10px_rgba(34,197,94,0.5)]"
                        style={{ width: `${progress}%` }}
                    />
                </div>
            </header>

            <div data-testid="lesson-scroll" className="flex min-h-0 w-full min-w-0 flex-1 flex-col overflow-y-auto px-4 py-6 sm:px-6 md:px-10">
                <div className="mb-6 md:mb-10 w-full min-w-0 text-center">
                    {reviewing && (
                        <p className="text-brand-teal font-bold uppercase tracking-wide text-sm mb-3">{copy.reviewBanner}</p>
                    )}
                    {currentQuestion.type === 'true-false' && currentQuestion.image && (
                        <img src={currentQuestion.image} alt="" className="w-40 h-40 md:w-52 md:h-52 object-cover rounded-3xl mx-auto mb-4 border border-white/10" data-testid="exercise-image" />
                    )}
                    {currentQuestion.type === 'true-false' && !currentQuestion.image && currentQuestion.emoji && (
                        <div className="text-7xl md:text-8xl mb-4" data-testid="exercise-emoji">{currentQuestion.emoji}</div>
                    )}
                    <h2 className="text-2xl md:text-4xl font-bold mb-4 md:mb-8 leading-relaxed" data-testid="question-prompt">
                        {currentQuestion.type === 'cloze'
                            ? promptText.split('\n\n')[0]
                            : promptText}
                    </h2>
                    {currentQuestion.pronunciation && (
                        <p className="text-gray-400 text-sm md:text-xl font-mono tracking-wide">[{currentQuestion.pronunciation}]</p>
                    )}
                    <PhraseAudioButton phraseId={phraseIdForQuestion(currentQuestion)} className="mt-2" />
                </div>

                {/* Question Types Logic */}
                <div className="w-full min-w-0" data-testid={`question-${currentQuestion.type}`}>
                    {/* Spelling (Input) */}
                    {currentQuestion.type === 'spelling' && (
                        <div className="w-full">
                            <input
                                type="text"
                                autoFocus
                                placeholder={copy.typeHere}
                                className={`
                                    w-full bg-slate-800 border-b-4 border-slate-700 text-2xl md:text-4xl font-bold text-center tracking-wider p-4 md:p-8 rounded-xl focus:outline-none focus:border-brand-teal text-white placeholder-slate-600 mb-8 transition-colors
                                    ${isCorrect === true ? 'border-green-500 text-green-400' : isCorrect === false ? 'border-red-500 text-red-400' : ''}
                                `}
                                onChange={(e) => {
                                    if (isCorrect !== null) return;
                                    setSelectedOption(e.target.value);
                                }}
                                onKeyDown={(e) => {
                                    if (e.key === 'Enter' && selectedOption) {
                                        handleCheck();
                                    }
                                }}
                                disabled={isCorrect !== null}
                                value={selectedOption || ''}
                            />
                        </div>
                    )}

                    {/* Cloze (Fill-in-blank) - Reusing multiple choice style for options */}
                    {currentQuestion.type === 'cloze' && (
                        <div className="grid gap-3 md:gap-6">
                            <div className="bg-slate-800 p-6 md:p-10 rounded-xl border border-slate-700 mb-6 text-xl md:text-3xl text-center font-mono leading-relaxed">
                                {currentQuestion.prompt.toString().split('\n\n')[1] /* Show just the sentence part in the box */}
                            </div>
                            <div className="grid grid-cols-2 gap-3 md:gap-6">
                                {getLocalizedOptions().map((opt) => (
                                    <button
                                        key={opt}
                                        onClick={() => !isCorrect && setSelectedOption(opt)}
                                        className={`
                                            p-4 md:p-8 border-2 rounded-2xl font-bold transition-all text-lg md:text-2xl
                                            ${selectedOption === opt
                                                ? isCorrect === null
                                                    ? 'border-brand-teal bg-brand-teal/20 text-brand-teal'
                                                    : isCorrect
                                                        ? 'border-green-500 bg-green-500/20 text-green-400'
                                                        : 'border-red-500 bg-red-500/20 text-red-400'
                                                : 'border-slate-700 bg-slate-800 text-slate-300 hover:bg-slate-700 hover:border-slate-500'
                                            }
                                        `}
                                    >
                                        {opt}
                                    </button>
                                ))}
                            </div>
                        </div>
                    )}

                    {/* Dialogue (Chat Mode) */}
                    {currentQuestion.type === 'dialogue' && currentQuestion.dialogueLines && (
                        <div className="w-full max-w-md md:max-w-2xl mx-auto mb-6">
                            <div className="space-y-4 md:space-y-6 mb-8 md:mb-12">
                                {currentQuestion.dialogueLines.map((line, idx) => {
                                    const isHidden = line.isInteractive;
                                    return (
                                        <div key={idx} className={`flex ${line.speaker === 'A' ? 'justify-start' : 'justify-end'}`}>
                                            <div className={`
                                                max-w-[80%] p-3 md:p-6 rounded-2xl text-sm md:text-xl relative
                                                ${line.speaker === 'A'
                                                    ? 'bg-slate-700 text-slate-200 rounded-tl-sm'
                                                    : 'bg-brand-teal text-slate-900 font-medium rounded-tr-sm'
                                                }
                                                ${isHidden && !selectedOption ? 'animate-pulse border-2 border-dashed border-white/50' : ''}
                                            `}>
                                                {isHidden && !selectedOption ? '___' : isHidden && selectedOption ? selectedOption : line.text}
                                                {!isHidden && <div className="text-[10px] md:text-sm opacity-60 mt-1">{line.translation}</div>}
                                            </div>
                                        </div>
                                    );
                                })}
                            </div>

                            <div className="grid gap-3 md:gap-4">
                                {getLocalizedOptions().map((opt) => (
                                    <button
                                        key={opt}
                                        onClick={() => !isCorrect && setSelectedOption(opt)}
                                        className={`
                                            p-4 md:p-6 border-2 rounded-xl font-bold transition-all text-left text-lg md:text-xl
                                            ${selectedOption === opt
                                                ? isCorrect === null
                                                    ? 'border-brand-teal bg-brand-teal/20 text-brand-teal'
                                                    : isCorrect
                                                        ? 'border-green-500 bg-green-500/20 text-green-400'
                                                        : 'border-red-500 bg-red-500/20 text-red-400'
                                                : 'border-slate-700 bg-slate-800 text-slate-300 hover:bg-slate-700 hover:border-slate-500'
                                            }
                                        `}
                                    >
                                        {opt}
                                    </button>
                                ))}
                            </div>
                        </div>
                    )}

                    {/* True or false, with an emoji when the word has an obvious picture */}
                    {currentQuestion.type === 'true-false' && (
                        <div className="grid grid-cols-2 gap-3 md:gap-6">
                            {getLocalizedOptions().map((opt, idx) => (
                                <button
                                    key={`${opt}-${idx}`}
                                    type="button"
                                    onClick={() => !isCorrect && setSelectedOption(opt)}
                                    className={`
                                        p-6 md:p-10 border-2 rounded-2xl font-bold transition-all text-xl md:text-3xl
                                        ${selectedOption === opt
                                            ? isCorrect === null
                                                ? 'border-brand-teal bg-brand-teal/20 text-brand-teal'
                                                : isCorrect
                                                    ? 'border-green-500 bg-green-500/20 text-green-400'
                                                    : 'border-red-500 bg-red-500/20 text-red-400'
                                            : 'border-slate-700 bg-slate-800 text-slate-300 hover:bg-slate-700 hover:border-slate-500'
                                        }
                                    `}
                                >
                                    {opt}
                                </button>
                            ))}
                        </div>
                    )}

                    {currentQuestion.type === 'tap-picture' && currentQuestion.pictures && (
                        <div className="mx-auto grid w-full min-w-0 max-w-lg grid-cols-2 gap-3" data-testid="picture-grid">
                            {currentQuestion.pictures.map((tile) => (
                                <button
                                    key={tile.src}
                                    type="button"
                                    onClick={() => !isCorrect && setSelectedOption(tile.src)}
                                    className={`min-w-0 w-full overflow-hidden rounded-2xl border-2 bg-slate-800 text-left ${
                                        selectedOption === tile.src
                                            ? isCorrect === null
                                                ? 'border-brand-teal'
                                                : isCorrect
                                                    ? 'border-green-500'
                                                    : 'border-red-500'
                                            : 'border-slate-700'
                                    }`}
                                >
                                    <img src={tile.src} alt={tile.label ?? ''} className="block aspect-square h-auto w-full max-w-full object-cover" />
                                    {tile.label && <span className="block truncate px-3 py-2 text-sm font-bold text-slate-200 md:text-base">{tile.label}</span>}
                                </button>
                            ))}
                        </div>
                    )}

                    {currentQuestion.type === 'picture-word' && (
                        <div data-testid="picture-word">
                            {currentQuestion.image && (
                                <img src={currentQuestion.image} alt="" className="w-48 h-48 md:w-64 md:h-64 object-cover rounded-3xl mx-auto mb-6 border border-white/10" data-testid="exercise-image" />
                            )}
                            <div className="grid gap-3 md:gap-4">
                                {getLocalizedOptions().map((opt, idx) => (
                                    <button
                                        key={`${opt}-${idx}`}
                                        type="button"
                                        onClick={() => !isCorrect && setSelectedOption(opt)}
                                        className={`p-4 md:p-6 border-2 rounded-2xl text-left font-bold text-lg md:text-2xl ${
                                            selectedOption === opt
                                                ? isCorrect === null
                                                    ? 'border-brand-teal bg-brand-teal/20 text-brand-teal'
                                                    : isCorrect
                                                        ? 'border-green-500 bg-green-500/20 text-green-400'
                                                        : 'border-red-500 bg-red-500/20 text-red-400'
                                                : 'border-slate-700 bg-slate-800 text-slate-300'
                                        }`}
                                    >
                                        {opt}
                                    </button>
                                ))}
                            </div>
                        </div>
                    )}

                    {/* Tap the matching pairs */}
                    {currentQuestion.type === 'match' && currentQuestion.pairs && (
                        <div className="space-y-4">
                            <p className="text-center text-gray-400">{copy.tapPairs}</p>
                            <div className="grid grid-cols-2 gap-3 md:gap-4" data-testid="match-board">
                                <div className="flex flex-col gap-3">
                                    {currentQuestion.pairs.map((pair) => {
                                        const paired = matchPairs.findIndex((item) => item.left === pair.left);
                                        const selected = matchLeft === pair.left;
                                        return (
                                            <button
                                                key={pair.left}
                                                type="button"
                                                data-testid="match-left"
                                                onClick={() => chooseMatch('left', pair.left)}
                                                className={`p-4 md:p-5 rounded-2xl border-2 font-bold text-left text-base md:text-xl ${
                                                    selected
                                                        ? 'border-brand-teal bg-brand-teal/20 text-brand-teal'
                                                        : paired >= 0
                                                            ? 'border-emerald-400/80 bg-emerald-500/10 text-white'
                                                            : 'border-slate-700 bg-slate-800 text-white'
                                                }`}
                                            >
                                                {pair.left}
                                            </button>
                                        );
                                    })}
                                </div>
                                <div className="flex flex-col gap-3">
                                    {getLocalizedOptions().map((meaning, idx) => {
                                        const paired = matchPairs.findIndex((item) => item.right === meaning);
                                        return (
                                            <button
                                                key={`${meaning}-${idx}`}
                                                type="button"
                                                data-testid="match-right"
                                                onClick={() => chooseMatch('right', meaning)}
                                                className={`p-4 md:p-5 rounded-2xl border-2 font-bold text-left text-base md:text-xl ${
                                                    paired >= 0
                                                        ? 'border-emerald-400/80 bg-emerald-500/10 text-white'
                                                        : 'border-slate-700 bg-slate-800 text-slate-200 hover:border-slate-500'
                                                }`}
                                            >
                                                {meaning}
                                            </button>
                                        );
                                    })}
                                </div>
                            </div>
                        </div>
                    )}

                    {/* Multiple Choice & Translate (Button Selection) */}
                    {(currentQuestion.type === 'multiple-choice' || currentQuestion.type === 'translate') && (
                        <div className="grid gap-3 md:gap-6">
                            {getLocalizedOptions().map((opt) => (
                                <button
                                    key={opt}
                                    onClick={() => !isCorrect && setSelectedOption(opt)}
                                    className={`
                                        p-4 md:p-8 border-2 rounded-2xl text-left font-bold transition-all text-lg md:text-3xl w-full
                                        ${selectedOption === opt
                                            ? isCorrect === null
                                                ? 'border-brand-teal bg-brand-teal/20 text-brand-teal' // Selected
                                                : isCorrect
                                                    ? 'border-green-500 bg-green-500/20 text-green-400' // Correct
                                                    : 'border-red-500 bg-red-500/20 text-red-400' // Wrong
                                            : 'border-slate-700 bg-slate-800 text-slate-300 hover:bg-slate-700 hover:border-slate-500'
                                        }
                                    `}
                                >
                                    {opt}
                                </button>
                            ))}
                        </div>
                    )}

                    {/* Order / Sentence Building */}
                    {currentQuestion.type === 'order' && (
                        <div className="space-y-8 md:space-y-12">
                            {/* Answer Area */}
                            <div className="min-h-[60px] md:min-h-[100px] border-b-2 border-slate-700 flex flex-wrap gap-2 md:gap-4 pb-2 md:pb-6 items-end" data-testid="answer-area">
                                {placed.length > 0 ? placed.map((token, idx) => (
                                    <button
                                        key={`${token.bankIndex}-${idx}`}
                                        type="button"
                                        onClick={() => {
                                            if (isCorrect !== null) return;
                                            commitPlaced(placed.filter((_, i) => i !== idx));
                                        }}
                                        className="bg-brand-teal text-slate-900 font-bold px-3 py-2 md:px-6 md:py-4 rounded-lg text-sm md:text-2xl"
                                    >
                                        {token.word}
                                    </button>
                                )) : <span className="text-gray-600 italic text-lg md:text-2xl">{copy.tapWords}</span>}
                            </div>

                            {/* Word Bank */}
                            <div className="flex flex-wrap gap-3 md:gap-6 justify-center" data-testid="word-bank">
                                {getLocalizedOptions().map((word, idx) => {
                                    const used = placed.some((token) => token.bankIndex === idx);
                                    return (
                                        <button
                                            key={`${word}-${idx}`}
                                            type="button"
                                            disabled={used || isCorrect !== null}
                                            aria-disabled={used}
                                            onClick={() => {
                                                if (isCorrect !== null || used) return;
                                                commitPlaced([...placed, { word, bankIndex: idx }]);
                                            }}
                                            className={`font-bold px-4 py-3 md:px-8 md:py-6 rounded-xl text-base md:text-2xl transition-all ${used
                                                ? 'bg-slate-800 text-slate-500 border-b-4 border-slate-900 opacity-40 cursor-default'
                                                : 'bg-slate-700 border-b-4 border-slate-900 text-white active:border-b-0 active:translate-y-1'
                                                }`}
                                        >
                                            {word}
                                        </button>
                                    );
                                })}
                            </div>
                        </div>
                    )}
                </div>
                {currentQuestion.culturalTip && (
                    <div className="mt-6 flex items-start gap-3 rounded-xl border border-indigo-500/30 bg-indigo-900/50 p-4">
                        <span className="text-2xl">💡</span>
                        <div>
                            <p className="mb-1 text-xs font-bold uppercase text-indigo-300">
                                {copy.didYouKnow}
                            </p>
                            <p className="text-sm text-indigo-100 md:text-lg">
                                {getLocalizedText(currentQuestion.culturalTip)}
                            </p>
                        </div>
                    </div>
                )}
            </div>

            <div className={`safe-bottom sticky bottom-0 z-40 border-t border-slate-800 p-4 transition-colors duration-300 ${isCorrect === true ? 'bg-green-900/30 border-green-900' : isCorrect === false ? 'bg-red-900/30 border-red-900' : 'bg-slate-900'}`}>
                <div className="flex flex-col gap-4 max-w-3xl mx-auto">
                    {isCorrect === true && (
                        <div className="flex flex-col gap-2 mb-2 animate-bounce-short">
                            <div className="flex items-center gap-2 text-green-400 font-bold md:text-2xl">
                                <div className="bg-green-500 text-black p-1 rounded-full"><Check size={20} className="md:w-8 md:h-8" /></div>
                                <span>{copy.correct}</span>
                            </div>
                            {explanationText && (
                                <p className="text-sm md:text-xl text-green-200 ml-9 bg-green-900/40 p-2 rounded-lg border border-green-800/50">
                                    💡 {explanationText}
                                </p>
                            )}
                        </div>
                    )}
                    {isCorrect === false && (
                        <div className="flex flex-col gap-2 mb-2">
                            <div className="flex items-center gap-2 text-red-400 font-bold md:text-2xl">
                                <div className="bg-red-500 text-white p-1 rounded-full"><X size={20} className="md:w-8 md:h-8" /></div>
                                <span>{copy.wrongAnswer}: {displayedCorrectAnswer}</span>
                            </div>
                            {explanationText && (
                                <p className="text-sm md:text-xl text-red-200 ml-9 bg-red-900/40 p-2 rounded-lg border border-red-800/50">
                                    💡 {explanationText}
                                </p>
                            )}
                        </div>
                    )}

                    <button
                        onClick={isCorrect !== null ? handleNext : handleCheck}
                        disabled={!selectedOption && isCorrect === null}
                        className={`
                            w-full py-4 px-8 rounded-xl font-bold text-white shadow-lg transition-all text-lg md:text-2xl md:py-6
                            ${!selectedOption && isCorrect === null
                                ? 'bg-slate-700 text-slate-500 cursor-not-allowed'
                                : isCorrect !== null
                                    ? isCorrect ? 'bg-green-500 hover:bg-green-400 shadow-green-500/30' : 'bg-red-500 hover:bg-red-400 shadow-red-500/30'
                                    : 'bg-brand-green hover:bg-green-400 shadow-green-500/30'
                            }
                        `}
                    >
                        {isCorrect !== null ? (currentIndex === questions.length - 1 ? copy.finish : copy.next) : copy.check}
                    </button>
                </div>
            </div>
        </div>
    );
};
