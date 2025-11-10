"use client";
import { useMemo, useState } from "react";
import { BASE, getUserId, saveAttempt } from "../lib/api";

interface QuizItem {
  id: string;
  stem: string;
  options: string[];
  correctIndex: number;
  explain?: string;
  answerText?: string;
  references?: { page?: number; section?: string }[];
}

export default function PracticePage() {
  // PDF-only mode: no topics
  const [quiz, setQuiz] = useState<QuizItem[]>([]);
  const [selectedAnswers, setSelectedAnswers] = useState<Record<string, number>>({});
  const [pdfFile, setPdfFile] = useState<File | null>(null);
  const [docId, setDocId] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [questionCount, setQuestionCount] = useState<number>(5);
  const [difficulty, setDifficulty] = useState<string>("medium");
  const [questionType, setQuestionType] = useState<string>("auto"); // mcq | true_false | short_answer | auto
  const [submitted, setSubmitted] = useState<boolean>(false);
  const [score, setScore] = useState<number | null>(null);
  const userId = useMemo(() => getUserId(), []);

  // No topics: PDF-only mode

  async function handlePdfUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setPdfFile(file);
    setQuiz([]);
    setSelectedAnswers({});
    setErrorMessage(null);
    setUploading(true);
    try {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("userId", userId);
      const response = await fetch(`${BASE || "http://127.0.0.1:8001"}/api/upload`, {
        method: "POST",
        body: formData,
      });
      const data = await response.json();
      setDocId(data.docId);
    } catch (error) {
      console.error("Upload error:", error);
      alert("Error uploading PDF. Please try again.");
    } finally {
      setUploading(false);
    }
  }

  async function generate() {
    if (!docId) {
      alert("Please upload a PDF before generating a quiz.");
      return;
    }

    setGenerating(true);
    setQuiz([]);
    setSelectedAnswers({});
    setErrorMessage(null);
    setSubmitted(false);
    setScore(null);

    try {
      const formData = new FormData();
      formData.append("docId", docId);
      formData.append("count", String(questionCount));
      formData.append("difficulty", difficulty);
      formData.append("qtype", questionType);
      const response = await fetch(`${BASE || "http://127.0.0.1:8001"}/api/quiz`, {
        method: "POST",
        body: formData,
      });
      const data = await response.json();

      if (Array.isArray(data.quiz)) {
        const quizItems = (data.quiz as unknown[])
          .map((rawItem, idx) => {
            if (rawItem === null || typeof rawItem !== "object") {
              return null;
            }

            const item = rawItem as Record<string, unknown>;
            const options = Array.isArray(item.options)
              ? item.options
                  .map((opt) => (typeof opt === "string" ? opt.trim() : String(opt)))
                  .filter((opt) => opt.length > 0)
              : [];

            let correctIndex = typeof item.correct_index === "number" ? (item.correct_index as number) : -1;
            const rawAnswer = [
              item.answer_text,
              item.answerText,
              item.correct_answer,
              item.answer,
            ].find((val) => typeof val === "string" && val.trim().length > 0) as string | undefined;
            let answerText = rawAnswer ? rawAnswer.trim() : "";

            if (options.length > 0) {
              if (correctIndex >= 0 && correctIndex < options.length) {
                answerText = options[correctIndex];
              } else if (answerText) {
                const exactIdx = options.findIndex(
                  (opt) => opt.toLowerCase() === answerText.toLowerCase()
                );
                if (exactIdx !== -1) {
                  correctIndex = exactIdx;
                  answerText = options[exactIdx];
                } else if (answerText.length === 1) {
                  const guessed = answerText.toUpperCase().charCodeAt(0) - 65;
                  if (guessed >= 0 && guessed < options.length) {
                    correctIndex = guessed;
                    answerText = options[guessed];
                  }
                } else {
                  const fuzzyIdx = options.findIndex((opt) => answerText.toLowerCase().includes(opt.toLowerCase()));
                  if (fuzzyIdx !== -1) {
                    correctIndex = fuzzyIdx;
                    answerText = options[fuzzyIdx];
                  }
                }
              }
            }

            const stemSource = [item.question, item.stem, item.prompt]
              .find((val) => typeof val === "string" && val.trim().length > 0) as string | undefined;
            const explanationSource = [
              item.explanation,
              item.explain,
              item.rationale,
              item.reason,
            ].find((val) => typeof val === "string" && val.trim().length > 0) as string | undefined;

            const stem = stemSource ? stemSource.trim() : "";
            const explanation = explanationSource ? explanationSource.trim() : "";
            const references = Array.isArray(item.references) ? (item.references as { page?: number }[]) : [];

            if (!stem && !answerText && options.length === 0) {
              return null;
            }

            const normalized: QuizItem = {
              id: typeof item.id === "string" && item.id.trim().length > 0 ? item.id : `pdf-q${idx + 1}`,
              stem: stem || `Question ${idx + 1}`,
              options,
              correctIndex: correctIndex >= 0 && correctIndex < options.length ? correctIndex : -1,
              explain: explanation || answerText,
              answerText: answerText || explanation,
              references,
            };

            return normalized;
          })
          .filter((entry): entry is QuizItem => entry !== null);

        setQuiz(quizItems);
        if (!quizItems.length) {
          setErrorMessage(data.error || "No quiz questions were generated from this PDF.");
        } else if (data.error) {
          setErrorMessage(data.error);
        }
      } else {
        setErrorMessage(data.error || "Quiz generation did not return any questions.");
        setQuiz([]);
      }
    } catch (error) {
      console.error("Quiz generation error:", error);
      setErrorMessage("Error generating quiz. Please try again.");
    } finally {
      setGenerating(false);
    }
  }

  function handleOptionSelect(questionId: string, optionIdx: number) {
    if (submitted) return;
    setSelectedAnswers((prev) => ({ ...prev, [questionId]: optionIdx }));
  }

  // Removed: score and allAnswered (PDF-only)

  // No topic-based save: PDF-only mode

  const allAnswered = quiz.length > 0 && quiz.every((q) => typeof selectedAnswers[q.id] === "number");

  async function submitResults() {
    if (!allAnswered || !docId) return;
    // compute score
    const s = quiz.reduce((acc, q) => {
      const sel = selectedAnswers[q.id];
      if (typeof sel === "number" && q.correctIndex >= 0 && sel === q.correctIndex) return acc + 1;
      return acc;
    }, 0);
    setSubmitted(true);
    setScore(s);
    // Save attempt to backend
    try {
      await saveAttempt(userId, docId, s, quiz.length);
    } catch (err) {
      console.warn("Save attempt failed", err);
    }
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-6">
      {/* PDF Upload Section */}
      <div className="mb-6 rounded-xl border border-neutral-800 bg-neutral-900 p-6 shadow-[inset_0_1px_0_rgba(255,255,255,0.03),0_2px_10px_rgba(0,0,0,0.35)]">
        <h2 className="mb-4 flex items-center gap-2 text-xl font-semibold text-neutral-100">
          <span>📄</span> Upload PDF for Quiz
        </h2>
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
          <label className="flex-1 cursor-pointer">
            <div className="rounded-lg border-2 border-dashed border-neutral-700 bg-neutral-800 p-4 text-center transition hover:border-blue-500 hover:bg-neutral-750">
              <input
                type="file"
                accept=".pdf"
                onChange={handlePdfUpload}
                className="hidden"
                disabled={uploading}
              />
              <p className="text-sm text-neutral-300">
                {pdfFile ? pdfFile.name : uploading ? "Uploading..." : "Click to upload PDF"}
              </p>
            </div>
          </label>
          {docId && (
            <div className="flex items-center gap-2 text-sm text-green-400">
              <span>✓</span>
              <span>PDF ready</span>
            </div>
          )}
        </div>
      </div>

      {/* Toolbar */}
      <div className="sticky top-16 z-40 mb-4 flex items-center gap-3 border-b border-neutral-800 bg-neutral-950/80 px-1 py-3 backdrop-blur">
        <button
          onClick={generate}
          disabled={generating || !docId}
          className="rounded-lg bg-blue-500 px-4 py-2 font-semibold text-neutral-950 hover:bg-blue-400 focus:outline-none focus:ring-2 focus:ring-blue-400 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {generating ? "Generating..." : "Generate quiz"}
        </button>
        <div className="flex items-center gap-2 text-sm text-neutral-300">
          <label className="flex items-center gap-2">
            <span>Count</span>
            <input
              type="number"
              min={1}
              max={25}
              value={questionCount}
              onChange={(e) => setQuestionCount(Math.min(25, Math.max(1, Number(e.target.value))))}
              className="w-16 rounded-md border border-neutral-700 bg-neutral-900 px-2 py-1 text-neutral-100 focus:border-blue-500 focus:outline-none"
            />
          </label>
          <label className="flex items-center gap-2">
            <span>Difficulty</span>
            <select
              value={difficulty}
              onChange={(e) => setDifficulty(e.target.value)}
              className="rounded-md border border-neutral-700 bg-neutral-900 px-2 py-1 text-neutral-100 focus:border-blue-500 focus:outline-none"
            >
              <option value="easy">easy</option>
              <option value="medium">medium</option>
              <option value="hard">hard</option>
            </select>
          </label>
          <label className="flex items-center gap-2">
            <span>Type</span>
            <select
              value={questionType}
              onChange={(e) => setQuestionType(e.target.value)}
              className="rounded-md border border-neutral-700 bg-neutral-900 px-2 py-1 text-neutral-100 focus:border-blue-500 focus:outline-none"
            >
              <option value="auto">mixed</option>
              <option value="mcq">MCQ</option>
              <option value="true_false">True/False</option>
              <option value="short_answer">Short answer</option>
            </select>
          </label>
        </div>
        {docId && (
          <span className="text-sm text-neutral-400">
            Quiz will be generated from your uploaded PDF
          </span>
        )}
      </div>

      {errorMessage && (
        <div className="mb-4 rounded-xl border border-red-800/60 bg-red-900/20 px-4 py-3 text-sm text-red-200">
          {errorMessage}
        </div>
      )}

      {/* Quiz list */}
      <div className="grid gap-4">
        {quiz.length === 0 && !generating && !errorMessage && (
          <div className="rounded-xl border border-neutral-800 bg-neutral-900 p-5 text-neutral-300">
            Upload a PDF and click Generate quiz to start.
          </div>
        )}
        {quiz.map((q, i) => {
          const selected = selectedAnswers[q.id];
          const correctOptionText =
            q.correctIndex >= 0 && q.correctIndex < q.options.length
              ? q.options[q.correctIndex]
              : q.answerText || "";
          const showDetails = submitted;
          const referenceText = Array.isArray(q.references)
            ? q.references
                .map((ref) => {
                  if (ref && typeof ref === "object" && "page" in ref && typeof ref.page === "number") {
                    return `Page ${ref.page}`;
                  }
                  return null;
                })
                .filter((ref): ref is string => Boolean(ref))
                .join(", ")
            : "";

          return (
            <div
              key={q.id}
              className="rounded-xl border border-neutral-800 bg-neutral-900 p-5 shadow-[inset_0_1px_0_rgba(255,255,255,0.03),0_2px_10px_rgba(0,0,0,0.35)]"
            >
              <div className="mb-2 text-sm text-neutral-400">Question {i + 1}</div>
              <p className="mb-4 text-lg font-medium leading-snug text-neutral-100">{q.stem}</p>

              {q.options.length > 0 ? (
                <div className="space-y-2">
                  {q.options.map((option, idx) => {
                    const isSelected = selected === idx;
                    const isCorrectOption = q.correctIndex === idx && q.correctIndex !== -1;
                    const baseClasses = "w-full rounded-lg border border-neutral-800 px-4 py-3 text-left transition";
                    const stateClasses = submitted
                      ? isCorrectOption
                        ? "border-green-500 bg-green-900/20 text-green-100"
                        : isSelected
                        ? "border-red-500 bg-red-900/20 text-red-200"
                        : "opacity-80 text-neutral-300"
                      : isSelected
                      ? "border-blue-500 bg-neutral-800/60 text-neutral-100"
                      : "hover:border-blue-400 hover:bg-neutral-800/60 text-neutral-100";
                    return (
                      <button
                        key={idx}
                        type="button"
                        onClick={() => handleOptionSelect(q.id, idx)}
                        className={`${baseClasses} ${stateClasses}`}
                      >
                        <div className="flex items-start gap-3">
                          <span className="font-semibold text-neutral-300">
                            {String.fromCharCode(65 + idx)}.
                          </span>
                          <span className="flex-1 text-neutral-100">{option}</span>
                        </div>
                      </button>
                    );
                  })}
                </div>
              ) : (
                <div className="rounded-lg border border-neutral-800 bg-neutral-900 px-4 py-3 text-neutral-200">
                  {q.answerText ? `Answer: ${q.answerText}` : "Answer not available."}
                </div>
              )}

              {showDetails && correctOptionText && q.options.length > 0 && (
                <div className="mt-4 rounded-lg border border-green-800/40 bg-green-900/15 px-4 py-3 text-sm text-green-200">
                  Correct answer: {correctOptionText}
                </div>
              )}

              {showDetails && q.explain && (
                <div className="mt-3 text-sm text-blue-300">{q.explain}</div>
              )}

              {showDetails && referenceText && (
                <div className="mt-2 text-xs text-neutral-500">References: {referenceText}</div>
              )}
            </div>
          );
        })}
      </div>

      {/* Submit and result */}
      {quiz.length > 0 && (
        <div className="mt-6 flex items-center gap-3">
          <button
            onClick={submitResults}
            disabled={!allAnswered || submitted}
            className="rounded-lg bg-green-500 px-4 py-2 font-semibold text-neutral-950 hover:bg-green-400 focus:outline-none focus:ring-2 focus:ring-green-400 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {submitted ? "Submitted" : allAnswered ? "Submit results" : "Answer all questions"}
          </button>
          {submitted && score !== null && (
            <div className="text-sm text-neutral-300">
              Score: {score} / {quiz.length}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
