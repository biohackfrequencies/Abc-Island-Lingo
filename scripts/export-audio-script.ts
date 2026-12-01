import { writeFileSync } from 'node:fs';
import { recordingCsv } from '../src/lib/audioScript.ts';

const target = new URL('../docs/audio-recording-script.csv', import.meta.url);
writeFileSync(target, recordingCsv());
