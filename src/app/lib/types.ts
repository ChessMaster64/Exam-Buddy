export type Topic = { id: string; name: string; parentId?: string | null };
export type Citation = { title: string; url?: string; chunkId?: string };
export type ChatRequest = {
sessionId: string;
message: string;
topicIds: string[];
mode: "explain" | "quiz" | "flashcards";
};
export type ChatResponse = {
answer: string;
citations: Citation[];
followups: string[];
usage?: { tokens?: number };
};
export type QuizItem = {
id: string;
stem: string;
options: string[];
correctIndex: number;
explain?: string;
source?: string;
};