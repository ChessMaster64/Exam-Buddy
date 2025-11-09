import { ChatRequest, ChatResponse, Topic, QuizItem } from "./types";

export const mockTopics: Topic[] = [
{ id: "dsa", name: "Data Structures" },
{ id: "algo", name: "Algorithms" },
{ id: "db", name: "Databases" },
];

export function mockChat(req: ChatRequest): ChatResponse {
return {
answer:
req.mode === "quiz"
? "Quiz mode ready. Click Generate Quiz."
: `Explainer for ${req.topicIds.join(", ")}: Use spaced repetition, solve 3 past questions, then summarize in 5 bullet points.`,
citations: [
{ title: "CLRS: Chapter 2", chunkId: "clrs-2" },
{ title: "Grokking DSA: Arrays", chunkId: "grok-1" },
],
followups: ["Give 3 MCQs", "Explain with example", "Create flashcards"],
usage: { tokens: 120 },
};
}

export function mockQuiz(topicId: string, n: number): QuizItem[] {
return Array.from({ length: n }).map((_, i) => ({
id: `${topicId}-${i + 1}`,
stem: "What is the time complexity of binary search?",
options: ["O(n)", "O(log n)", "O(n log n)", "O(1)"],
correctIndex: 1,
explain:
"Binary search halves the search space each step, so complexity is logarithmic.",
source: "CLRS",
}));
}
