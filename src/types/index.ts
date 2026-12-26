export type Language = 'en' | 'nl' | 'es';
export type { IslandVariant } from '../lib/island';

export interface Lesson {
    id: string;
    category: string; // e.g., "Famia i Hende", "Numbers"
    level: 'A1' | 'A2' | 'B1' | 'B2' | 'C1';
    title: string; // Title in Papiamento
    description: Record<Language, string>; // Localized description
    topic: string;
    questions: Question[];
}

// Helper type for content that can be a single string or localized
export type LocalizedContent = string | Record<Language, string>;
export type LocalizedAnswer = string | string[] | Record<Language, string | string[]>;

export interface DialogueLine {
    speaker: 'A' | 'B';
    text: string; // The Papiamento text
    translation?: string; // Localized translation
    isInteractive?: boolean; // If true, this line is hidden/tobefilled
}

export interface MatchPair {
    /** Papiamentu side of a matching pair. */
    left: string;
    /** Meaning in the learner's language. */
    right: string;
}

export interface Question {
    id: string;
    type: 'translate' | 'match' | 'multiple-choice' | 'order' | 'cloze' | 'spelling' | 'dialogue' | 'true-false' | 'tap-picture' | 'picture-word';
    prompt: LocalizedContent;
    pronunciation?: string; // e.g., "Bon dee-a"
    options?: string[] | Record<Language, string[]>; // Context-aware options
    correctAnswer: LocalizedAnswer;
    explanation?: LocalizedContent; // Explanation shown after answer
    /** Stable phrase id. The player looks for /audio/<id>.mp3, then the website copy. */
    audio?: string;
    image?: string; // URL to image
    /** Big pictogram for true/false when no photograph or drawing is available. */
    emoji?: string;
    /** Picture choices for tap-the-picture. `options` repeats the image paths. */
    pictures?: { src: string; label?: string }[];
    /** Correct pairs for a matching question. `options` is the shuffled meaning column. */
    pairs?: MatchPair[];
    dialogueLines?: DialogueLine[]; // For dialogue questions
    culturalTip?: LocalizedContent; // Cultural or language tip
    /** Vocabulary or conversation id, so a missed item can be rebuilt in another language. */
    sourceId?: string;
    /** Every vocabulary id a question practices, including each tile in a match. */
    sourceIds?: string[];
}

export interface DictionaryEntry {
    id: string;
    papiamento: string;
    meanings: Record<Language, string>;
    partOfSpeech: 'noun' | 'verb' | 'adjective' | 'phrase' | 'other';
    exampleSentence?: string;
}

export type ContentStrategy =
    | { type: 'ids'; ids: string[] }
    | { type: 'tag'; tag: string; count?: number }
    | { type: 'category'; category: string; count?: number }
    | { type: 'review' };

export interface LessonConfig {
    id: string;
    unit: number; // e.g. 1
    category: string;
    level: 'A1' | 'A2' | 'B1' | 'B2' | 'C1';
    title: string;
    topic: string;
    description: Record<Language, string>;
    content: ContentStrategy;
    /** End-of-unit practice. The course builder fills in the recycled words. */
    role?: 'review';
    /** Dialogue tags to include even when the lesson content is chosen by id. */
    dialogueTags?: string[];
    /** Conversations chosen by category, used when a lesson no longer filters by category. */
    dialogueCategories?: string[];
}
