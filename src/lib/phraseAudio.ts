import type { Question } from '../types';
import { isPhraseId } from '../content/seasonal';

/** MP3 files on the public website. The name is the phrase id. */
export const PHRASE_AUDIO_BASE = 'https://biohackfrequencies.github.io/Abc-Island-Lingo/audio/';

const ready = new Map<string, string | null>();

export function phraseAudioUrls(phraseId: string): { local: string; remote: string } | null {
    if (!isPhraseId(phraseId)) return null;
    return {
        local: `/audio/${phraseId}.mp3`,
        remote: `${PHRASE_AUDIO_BASE}${phraseId}.mp3`,
    };
}

/** One phrase per play button. Matching questions name several words, so they wait. */
export function phraseIdForQuestion(question: Question): string | undefined {
    if (question.audio && isPhraseId(question.audio)) return question.audio;
    const ids = question.sourceIds;
    if (ids && ids.length === 1 && isPhraseId(ids[0])) return ids[0];
    if ((!ids || ids.length === 0) && question.sourceId && isPhraseId(question.sourceId)) return question.sourceId;
    return undefined;
}

function headerIsAudio(response: Response): boolean {
    const type = (response.headers.get('content-type') ?? '').toLowerCase();
    if (type.includes('text/html') || type.includes('application/json') || type.includes('text/plain')) return false;
    return true;
}

async function localAudioExists(url: string): Promise<boolean> {
    try {
        let response = await fetch(url, { method: 'HEAD' });
        if (response.status === 405 || response.status === 501) {
            response = await fetch(url);
        }
        return response.ok && headerIsAudio(response);
    } catch {
        return false;
    }
}

function remoteAudioExists(url: string): Promise<boolean> {
    return new Promise((resolve) => {
        if (typeof Audio === 'undefined') {
            resolve(false);
            return;
        }
        const audio = new Audio();
        let settled = false;
        const finish = (ok: boolean) => {
            if (settled) return;
            settled = true;
            window.clearTimeout(timer);
            audio.removeAttribute('src');
            audio.load();
            resolve(ok);
        };
        const timer = window.setTimeout(() => finish(false), 6000);
        audio.preload = 'metadata';
        audio.addEventListener('loadedmetadata', () => finish(true), { once: true });
        audio.addEventListener('error', () => finish(false), { once: true });
        audio.src = url;
    });
}

/**
 * Local file first, then the website. A miss or an offline phone returns null
 * so the play button can stay hidden. A negative result is remembered for this visit.
 */
export async function resolvePhraseAudio(phraseId: string): Promise<string | null> {
    if (ready.has(phraseId)) return ready.get(phraseId) ?? null;
    const urls = phraseAudioUrls(phraseId);
    if (!urls) return null;
    if (await localAudioExists(urls.local)) {
        ready.set(phraseId, urls.local);
        return urls.local;
    }
    const online = typeof navigator === 'undefined' || navigator.onLine !== false;
    if (!online) return null;
    const found = await remoteAudioExists(urls.remote);
    const url = found ? urls.remote : null;
    ready.set(phraseId, url);
    return url;
}

let playing: HTMLAudioElement | null = null;

export function playPhraseAudio(url: string) {
    if (typeof Audio === 'undefined') return;
    playing?.pause();
    const audio = new Audio(url);
    playing = audio;
    void audio.play().catch(() => {
        // Autoplay or a vanished file. The button can be tapped again.
    });
}
