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

/** About fifty phrases fit on a few printed pages and make a natural pause in a long take. */
export const READING_BATCH_SIZE = 50;

function mdText(value: string): string {
    return value.replace(/[\\`*_{}[\]]/g, (char) => `\\${char}`);
}

/** Printable one-take script. Number 1 is the first data row of the CSV. */
export function readingScriptMarkdown(rows: RecordingRow[] = recordingRows(), batchSize = READING_BATCH_SIZE): string {
    const size = Math.max(1, batchSize);
    const batches = Math.max(1, Math.ceil(rows.length / size));
    const lines = [
        '# Reading script',
        '',
        'Read this in one take. Say only the Papiamentu line, then pause for about a second.',
        'Do not read the English, and do not read the id.',
        '',
        'The number is optional. If you say it, keep it in the same breath as the phrase, then pause.',
        'For the first line that is: Number 1. Bon dia',
        'Do not pause between the number and the phrase. A pause is only between phrases.',
        'If a pause does land after every number, the splitter still keeps the phrase and drops the number.',
        'Record a person. Do not use a text-to-speech voice.',
        '',
        `${rows.length} phrases, in the same order as docs/audio-recording-script.csv, in batches of ${size}.`,
        '',
    ];
    for (let batch = 0; batch < batches; batch += 1) {
        const slice = rows.slice(batch * size, (batch + 1) * size);
        if (slice.length === 0) continue;
        const first = batch * size + 1;
        const last = first + slice.length - 1;
        lines.push(`## Batch ${batch + 1} of ${batches} — ${first} to ${last}`, '');
        slice.forEach((row, index) => {
            const number = first + index;
            lines.push(`${number}. **${mdText(row.papiamentu)}**`, '');
            lines.push(`   \`${row.id}\` · ${mdText(row.english)} · optional: Number ${number}`, '');
        });
    }
    return `${lines.join('\n')}\n`;
}
