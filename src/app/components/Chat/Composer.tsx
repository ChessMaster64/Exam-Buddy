/* eslint-disable @typescript-eslint/no-explicit-any */
"use client";
import { useState } from "react";

export default function Composer({
  onSend,
}: {
  onSend: (text: string, mode: "explain" | "quiz" | "flashcards") => void;
}) {
  const [text, setText] = useState("");
  const [mode, setMode] = useState<"explain" | "quiz" | "flashcards">("explain");

  return (
    <form
      className="mt-1 flex gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        if (text.trim()) onSend(text, mode);
        setText("");
      }}
    >
      <select
        className="rounded border border-neutral-700 bg-neutral-900 px-2 py-2 text-neutral-100"
        value={mode}
        onChange={(e) => setMode(e.target.value as any)}
      >
        <option value="explain">Explain</option>
        <option value="quiz">Quiz</option>
        <option value="flashcards">Flashcards</option>
      </select>

      <input
        className="flex-1 rounded border border-neutral-700 bg-neutral-900 px-3 py-2 text-neutral-100 placeholder:text-neutral-500 focus:outline-none focus:ring-2 focus:ring-blue-400"
        placeholder="Ask a question…"
        value={text}
        onChange={(e) => setText(e.target.value)}
      />

      <button
        className="rounded bg-blue-500 px-4 py-2 font-semibold text-neutral-950 hover:bg-blue-400 focus:outline-none focus:ring-2 focus:ring-blue-400"
        type="submit"
      >
        Send
      </button>
    </form>
  );
}
