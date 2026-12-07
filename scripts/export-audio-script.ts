import { spawnSync } from 'node:child_process';
import { writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { recordingCsv, readingScriptMarkdown } from '../src/lib/audioScript.ts';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
writeFileSync(resolve(root, 'docs/audio-recording-script.csv'), recordingCsv());
writeFileSync(resolve(root, 'docs/audio-reading-script.md'), readingScriptMarkdown());

const pdf = spawnSync('python3', ['tools/make_reading_pdf.py'], { cwd: root, stdio: 'inherit' });
if (pdf.status !== 0) {
    process.exit(pdf.status ?? 1);
}
