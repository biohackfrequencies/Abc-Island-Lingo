import React, { useEffect, useState } from 'react';
import { Volume2 } from 'lucide-react';
import { messages } from '../i18n/messages';
import { playPhraseAudio, resolvePhraseAudio } from '../lib/phraseAudio';
import { useStore } from '../store/useStore';

export const PhraseAudioButton: React.FC<{ phraseId?: string; className?: string }> = ({ phraseId, className }) => {
    const language = useStore((state) => state.language) ?? 'en';
    const [resolved, setResolved] = useState<{ id: string; url: string | null } | null>(null);
    const url = resolved && resolved.id === phraseId ? resolved.url : null;

    useEffect(() => {
        if (!phraseId) return;
        let cancelled = false;
        resolvePhraseAudio(phraseId).then((found) => {
            if (!cancelled) setResolved({ id: phraseId, url: found });
        });
        return () => {
            cancelled = true;
        };
    }, [phraseId]);

    if (!url) return null;

    return (
        <div className={className ? `flex justify-center ${className}` : 'flex justify-center'}>
            <button
                type="button"
                data-testid="phrase-audio"
                aria-label={messages[language].playPhrase}
                onClick={(event) => {
                    event.stopPropagation();
                    event.preventDefault();
                    playPhraseAudio(url);
                }}
                className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-slate-900/80 px-4 py-2 text-sm font-bold text-brand-teal"
            >
                <Volume2 size={18} aria-hidden />
                {messages[language].playPhrase}
            </button>
        </div>
    );
};
