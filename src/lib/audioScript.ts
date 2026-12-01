import { getBundledSeasonalContent } from '../content/seasonal';
import { vocabulary } from '../data/vocabulary';
import { displayPap } from '../utils/coursePlan';

export interface RecordingRow {
    id: string;
    papiamentu: string;
    english: string;
}

/** Course vocabulary first, then holiday phrases. Cloze braces are left out so the line can be spoken. */
export function recordingRows(): RecordingRow[] {
    const rows: RecordingRow[] = vocabulary.map((entry) => ({
        id: entry.id,
        papiamentu: displayPap(entry),
        english: entry.meanings.en,
    }));
    for (const lesson of getBundledSeasonalContent().lessons) {
        for (const phrase of lesson.phrases) {
            rows.push({
                id: phrase.id,
                papiamentu: phrase.papiamento,
                english: phrase.en,
            });
        }
    }
    return rows;
}

export function csvField(value: string): string {
    if (/[",\r\n]/.test(value)) return `"${value.replace(/"/g, '""')}"`;
    return value;
}

export function recordingCsv(rows: RecordingRow[] = recordingRows()): string {
    const lines = [
        'id,papiamentu,english',
        ...rows.map((row) => [row.id, row.papiamentu, row.english].map(csvField).join(',')),
    ];
    return `${lines.join('\n')}\n`;
}
