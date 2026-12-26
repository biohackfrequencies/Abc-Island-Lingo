import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import { messages } from '../i18n/messages';
import { useStore } from '../store/useStore';
import type { IslandVariant, Language } from '../types';

const choices: { id: Language; flag: string; label: string }[] = [
    { id: 'nl', flag: '🇳🇱', label: 'Ik spreek Nederlands' },
    { id: 'en', flag: '🇺🇸', label: 'I speak English' },
    { id: 'es', flag: '🇻🇪', label: 'Hablo Español' },
];

export const Onboarding: React.FC = () => {
    const setLanguage = useStore((state) => state.setLanguage);
    const setIslandVariant = useStore((state) => state.setIslandVariant);
    const navigate = useNavigate();
    const [pendingLanguage, setPendingLanguage] = useState<Language | null>(null);

    const finish = (variant: IslandVariant) => {
        if (!pendingLanguage) return;
        setLanguage(pendingLanguage);
        setIslandVariant(variant);
        navigate('/dashboard');
    };

    if (pendingLanguage) {
        const copy = messages[pendingLanguage];
        return (
            <div className="min-h-screen bg-slate-900 flex flex-col items-center justify-center px-4 py-6 text-center">
                <img src="/logo.png" alt="ABC Island Lingo" className="w-24 h-24 object-contain" />
                <p className="mt-4 text-xs font-bold uppercase tracking-[0.2em] text-brand-teal">ABC Island Lingo</p>
                <h1 className="mt-2 text-2xl font-extrabold text-white" data-testid="island-prompt">{copy.islandTitle}</h1>
                <div className="mt-5 grid gap-3 w-full max-w-sm">
                    <button
                        type="button"
                        data-testid="choose-aruba"
                        onClick={() => finish('aruba')}
                        className="bg-white hover:bg-teal-50 text-gray-800 font-bold py-3 px-4 rounded-2xl shadow-md text-left"
                    >
                        <span className="block text-base">{copy.islandAruba}</span>
                        <span className="block text-sm font-medium text-gray-500 mt-1">{copy.islandArubaBody}</span>
                    </button>
                    <button
                        type="button"
                        data-testid="choose-curacao"
                        onClick={() => finish('curacao')}
                        className="bg-white hover:bg-teal-50 text-gray-800 font-bold py-3 px-4 rounded-2xl shadow-md text-left"
                    >
                        <span className="block text-base">{copy.islandCuracao}</span>
                        <span className="block text-sm font-medium text-gray-500 mt-1">{copy.islandCuracaoBody}</span>
                    </button>
                </div>
                <p className="mt-6 text-sm text-gray-400">Aruba · Bonaire · Curaçao</p>
            </div>
        );
    }

    return (
        <div className="min-h-screen bg-slate-900 flex flex-col items-center justify-center p-6 text-center">
            <img src="/logo.png" alt="ABC Island Lingo" className="w-36 h-36 object-contain" />

            <p className="mt-6 text-sm font-bold uppercase tracking-[0.2em] text-brand-teal">ABC Island Lingo</p>
            <h1 className="text-4xl font-extrabold text-transparent bg-clip-text bg-gradient-ocean mb-4">
                Bon bini!
            </h1>
            <div className="mb-8 space-y-1" data-testid="language-prompt">
                <p className="text-lg font-bold text-white">Which language do you speak?</p>
                <p className="text-lg font-bold text-white">Welke taal spreek je?</p>
                <p className="text-lg font-bold text-white">¿Qué idioma hablas?</p>
            </div>

            <div className="grid gap-4 w-full max-w-sm">
                {choices.map((choice) => (
                    <button
                        key={choice.id}
                        type="button"
                        onClick={() => setPendingLanguage(choice.id)}
                        className="bg-white hover:bg-teal-50 border-2 border-transparent hover:border-brand-teal text-gray-800 font-bold py-4 px-6 rounded-2xl shadow-md transition-all flex items-center justify-between group"
                    >
                        <div className="flex items-center gap-3">
                            <span className="text-2xl">{choice.flag}</span>
                            <span>{choice.label}</span>
                        </div>
                        <ArrowRight className="text-gray-300 group-hover:text-brand-teal transition-colors" />
                    </button>
                ))}
            </div>

            <p className="mt-8 text-sm text-gray-400">Aruba · Bonaire · Curaçao</p>
        </div>
    );
};
