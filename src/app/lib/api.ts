/* eslint-disable @typescript-eslint/no-explicit-any */
// PDF-only: no topic/types imports needed

const BASE: string = process.env.NEXT_PUBLIC_API_BASE || "";
export { BASE };

// Removed: get and post helpers (PDF-only)

export function getUserId(): string {
if (typeof window === "undefined") return "anon";
let u = localStorage.getItem("userId");
if (!u) {
const gen = (globalThis.crypto && typeof globalThis.crypto.randomUUID === "function")
? globalThis.crypto.randomUUID()
: Math.random().toString(36).slice(2);
u = gen;
localStorage.setItem("userId", u);
}
return u;
}

export const API = {
	// PDF-only endpoints: chat, upload, flashcards, quiz
};

export async function saveAttempt(
userId: string,
topicId: string,
score: number,
total: number
): Promise<{ ok: boolean }> {
const fd = new FormData();
fd.append("userId", userId);
fd.append("topicId", topicId);
fd.append("score", String(score));
fd.append("total", String(total));
const r = await fetch(`${BASE}/attempts/save`, { method: "POST", body: fd, cache: "no-store" });
if (!r.ok) return { ok: false };
return (await r.json()) as { ok: boolean };
}

export async function getProfile(
userId: string
): Promise<{ quizzes: number; accuracy: number; streak: number }> {
const r = await fetch(`${BASE}/profile/${userId}`, { cache: "no-store" });
if (!r.ok) return { quizzes: 0, accuracy: 0, streak: 0 };
return (await r.json()) as { quizzes: number; accuracy: number; streak: number };
}

// Removed: getChatHistory (PDF-only mode)

if (typeof window !== "undefined") {
console.log("API BASE =", BASE);
}