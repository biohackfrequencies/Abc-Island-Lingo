import { ARUBA_WORDS } from '../data/arubaWords';

export type IslandVariant = 'aruba' | 'curacao';

export const ISLAND_VARIANTS: IslandVariant[] = ['aruba', 'curacao'];

export function isIslandVariant(value: unknown): value is IslandVariant {
    return value === 'aruba' || value === 'curacao';
}

/** Existing installs keep Bonaire/Curaçao spelling until the learner chooses. */
export function resolvedVariant(value: IslandVariant | null | undefined): IslandVariant {
    return value === 'aruba' ? 'aruba' : 'curacao';
}

function applyCase(source: string, mapped: string): string {
    if (!source) return mapped;
    if (source === source.toUpperCase() && source !== source.toLowerCase()) {
        return mapped.toUpperCase();
    }
    const first = source[0] ?? '';
    if (first === first.toUpperCase() && first !== first.toLowerCase()) {
        return mapped.charAt(0).toUpperCase() + mapped.slice(1);
    }
    return mapped;
}

function convertToken(token: string): string {
    const match = token.match(/^([^\p{L}]*)([\p{L}]+)([^\p{L}]*)$/u);
    if (!match) return token;
    const [, lead, word, trail] = match;
    const mapped = ARUBA_WORDS[word.toLowerCase()];
    if (!mapped) return token;
    return `${lead}${applyCase(word, mapped)}${trail}`;
}

/** Convert one Curaçao/Bonaire Papiamentu string into Aruba Papiamento. */
export function toArubaPapiamento(text: string): string {
    return text.replace(/[\p{L}]+/gu, (word) => {
        const mapped = ARUBA_WORDS[word.toLowerCase()];
        return mapped ? applyCase(word, mapped) : word;
    });
}

export function localizePapiamento(text: string, variant: IslandVariant): string {
    return variant === 'aruba' ? toArubaPapiamento(text) : text;
}

/** Convert a word-order tile list, splitting tokens that become two Aruba words. */
export function localizeOrderOptions(options: string[], variant: IslandVariant): string[] {
    if (variant !== 'aruba') return options;
    return options.flatMap((option) => {
        const converted = convertToken(option);
        return converted.includes(' ') ? converted.split(' ') : [converted];
    });
}

export function languageName(variant: IslandVariant, language: 'en' | 'nl' | 'es'): string {
    if (language === 'nl') return 'Papiaments';
    if (language === 'es') return variant === 'aruba' ? 'papiamento' : 'papiamentu';
    return variant === 'aruba' ? 'Papiamento' : 'Papiamentu';
}

/** Aruba copy names the language Papiamento. Dutch already says Papiaments. */
export function localizeLanguageMentions(text: string, variant: IslandVariant, language: 'en' | 'nl' | 'es'): string {
    if (variant !== 'aruba' || language === 'nl') return text;
    return text
        .replaceAll('Papiamentu', 'Papiamento')
        .replaceAll('papiamentu', 'papiamento');
}
