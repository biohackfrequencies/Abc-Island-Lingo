import React from 'react';
import { Link } from 'react-router-dom';
import { Check, PlayCircle } from 'lucide-react';
import { seasonalViews } from '../content/seasonal';
import { useSeasonalContent } from '../content/useSeasonalContent';
import { messages } from '../i18n/messages';
import { resolvedVariant } from '../lib/island';
import { localizeSeasonalLesson } from '../lib/variantContent';
import { localDateString } from '../lib/progress';
import { useStore } from '../store/useStore';

function holidayForced(): boolean {
    if (typeof window === 'undefined') return false;
    return new URLSearchParams(window.location.search).get('holiday') === '1';
}

function useHolidayViews() {
    const content = useSeasonalContent();
    const variant = resolvedVariant(useStore((state) => state.islandVariant));
    const today = localDateString();
    return seasonalViews(content, today, holidayForced()).map((view) => ({
        ...view,
        lesson: localizeSeasonalLesson(view.lesson, variant),
    }));
}

export const HolidayBanner: React.FC = () => {
    const language = useStore((state) => state.language) ?? 'en';
    const completedLessons = useStore((state) => state.completedLessons);
    const copy = messages[language];
    const done = new Set(completedLessons);
    const views = useHolidayViews().filter((view) => view.highlighted);
    if (views.length === 0) return null;

    return (
        <>
            {views.map(({ lesson }) => (
                <section
                    key={lesson.id}
                    data-testid="holiday-banner"
                    className="mx-6 mb-8 overflow-hidden rounded-3xl border-2 border-amber-200/80 bg-gradient-to-br from-red-900 via-slate-900 to-emerald-900 p-6 shadow-lg shadow-red-950/40"
                >
                    <p className="text-xs font-bold uppercase tracking-[0.18em] text-amber-200">{copy.holidayEyebrow}</p>
                    <h3 className="mt-2 text-3xl font-extrabold leading-tight text-white">{lesson.title}</h3>
                    <p className="mt-2 text-sm text-amber-50/90">{lesson.description[language]}</p>
                    <Link
                        to={`/lesson/${lesson.id}`}
                        data-testid="holiday-start"
                        className="mt-5 inline-flex items-center gap-2 rounded-xl bg-amber-300 px-6 py-3 font-bold text-slate-900"
                    >
                        {done.has(lesson.id) ? <Check size={20} /> : <PlayCircle size={20} />}
                        {copy.holidayStart}
                    </Link>
                </section>
            ))}
        </>
    );
};

export const HolidayLessonLinks: React.FC<{ variant: 'home' | 'lessons' }> = ({ variant }) => {
    const language = useStore((state) => state.language) ?? 'en';
    const completedLessons = useStore((state) => state.completedLessons);
    const copy = messages[language];
    const done = new Set(completedLessons);
    const views = useHolidayViews().filter((view) => variant === 'lessons' || !view.highlighted);
    if (views.length === 0) return null;

    return (
        <div className={variant === 'home' ? 'mb-8 space-y-4' : 'mb-10 space-y-4'}>
            {views.map(({ lesson, highlighted }) => (
                <Link
                    key={lesson.id}
                    to={`/lesson/${lesson.id}`}
                    data-testid={highlighted ? 'holiday-lesson' : 'holiday-archive'}
                    className={highlighted
                        ? 'block rounded-3xl border-2 border-amber-200/80 bg-gradient-to-br from-red-900 via-slate-900 to-emerald-900 p-5'
                        : 'block rounded-2xl border border-slate-700 bg-slate-800 p-4'}
                >
                    <p className={`text-xs font-bold uppercase tracking-wide ${highlighted ? 'text-amber-200' : 'text-gray-400'}`}>
                        {highlighted ? copy.holidayEyebrow : copy.holidayOffSeason}
                    </p>
                    <h3 className="mt-1 text-xl font-extrabold text-white">{lesson.title}</h3>
                    <p className={`mt-1 text-sm ${highlighted ? 'text-amber-50/90' : 'text-gray-400'}`}>
                        {highlighted ? lesson.description[language] : copy.holidayOffSeasonBody}
                    </p>
                    {done.has(lesson.id) && (
                        <span className="mt-3 inline-flex items-center gap-1 text-sm font-bold text-brand-green">
                            <Check size={16} />
                            {copy.holidayDone}
                        </span>
                    )}
                </Link>
            ))}
        </div>
    );
};
