"use client";
import { useState, CSSProperties } from "react";
import { BASE } from "../lib/api";

interface Flashcard {
  id: string;
  front: string;
  back: string;
  references: { page: number; section?: string }[];
}

export default function FlashcardsPage() {
  const [pdfFile, setPdfFile] = useState<File | null>(null);
  const [docId, setDocId] = useState<string>("");
  const [flashcards, setFlashcards] = useState<Flashcard[]>([]);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [isFlipped, setIsFlipped] = useState(false);
  const [loading, setLoading] = useState(false);
  const [count, setCount] = useState(10);

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setPdfFile(file);
    setLoading(true);

    try {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("userId", "user-123"); // Replace with actual user ID

      const res = await fetch(`${BASE || "http://127.0.0.1:8001"}/api/upload`, {
        method: "POST",
        body: formData,
      });

      if (!res.ok) throw new Error("Upload failed");

      const data = await res.json();
      setDocId(data.docId);
      alert(`PDF uploaded! Document ID: ${data.docId}`);
    } catch (error) {
      console.error("Upload error:", error);
      alert("Failed to upload PDF");
    } finally {
      setLoading(false);
    }
  };

  const generateFlashcards = async () => {
    if (!docId) {
      alert("Please upload a PDF first");
      return;
    }

    setLoading(true);
    try {
      const formData = new FormData();
      formData.append("docId", docId);
      formData.append("count", String(count));
      const res = await fetch(`${BASE || "http://127.0.0.1:8001"}/api/flashcards`, {
        method: "POST",
        body: formData,
      });

      if (!res.ok) throw new Error("Failed to generate flashcards");

      const data = await res.json();
      setFlashcards(data.cards || []);
      setCurrentIndex(0);
      setIsFlipped(false);
    } catch (error) {
      console.error("Generate error:", error);
      alert("Failed to generate flashcards");
    } finally {
      setLoading(false);
    }
  };

  const nextCard = () => {
    setIsFlipped(false);
    setCurrentIndex((prev) => (prev + 1) % flashcards.length);
  };

  const prevCard = () => {
    setIsFlipped(false);
    setCurrentIndex((prev) => (prev - 1 + flashcards.length) % flashcards.length);
  };

  const currentCard = flashcards[currentIndex];

  const cardWrapperStyle: CSSProperties = { perspective: "1200px" };
  const frontFaceStyle: CSSProperties = {
    backfaceVisibility: "hidden",
    WebkitBackfaceVisibility: "hidden",
  };
  const backFaceStyle: CSSProperties = {
    ...frontFaceStyle,
    transform: "rotateY(180deg)",
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <h1 className="text-3xl font-bold text-neutral-100">Flashcards</h1>

      {/* PDF Upload Section */}
      <div className="rounded-lg border border-neutral-800 bg-neutral-900 p-6">
        <h2 className="text-xl font-semibold mb-4 text-neutral-100">Upload PDF</h2>
        <div className="flex gap-4 items-center">
          <input
            type="file"
            accept=".pdf"
            onChange={handleFileUpload}
            className="flex-1 text-sm text-neutral-400 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:bg-blue-600 file:text-white file:cursor-pointer hover:file:bg-blue-700"
          />
          {pdfFile && (
            <span className="text-sm text-neutral-400">
              {pdfFile.name} {docId && "✓"}
            </span>
          )}
        </div>
      </div>

      {/* Generate Section */}
      <div className="rounded-lg border border-neutral-800 bg-neutral-900 p-6">
        <h2 className="text-xl font-semibold mb-4 text-neutral-100">Generate Flashcards</h2>
        <div className="flex gap-4 items-center">
          <label className="text-neutral-400">
            Number of cards:
            <input
              type="number"
              value={count}
              onChange={(e) => setCount(parseInt(e.target.value) || 10)}
              min="1"
              max="50"
              className="ml-2 w-20 rounded bg-neutral-800 border border-neutral-700 px-3 py-1 text-neutral-100"
            />
          </label>
          <button
            onClick={generateFlashcards}
            disabled={loading || !docId}
            className="rounded-lg bg-blue-600 px-6 py-2 font-semibold text-white hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {loading ? "Generating..." : "Generate Flashcards"}
          </button>
        </div>
      </div>

      {/* Flashcard Display */}
      {flashcards.length > 0 && currentCard && (
        <div className="space-y-4">
          <div className="text-center text-neutral-400">
            Card {currentIndex + 1} of {flashcards.length}
          </div>

          {/* Flashcard */}
          <div
            onClick={() => setIsFlipped(!isFlipped)}
            style={cardWrapperStyle}
            className="h-64 w-full cursor-pointer"
          >
            <div
              style={{
                transformStyle: "preserve-3d",
                transition: "transform 0.6s ease",
                transform: isFlipped ? "rotateY(180deg)" : "rotateY(0deg)",
              }}
              className="relative h-full w-full"
            >
              <div
                style={frontFaceStyle}
                className="absolute inset-0 flex flex-col items-center justify-center rounded-lg border border-neutral-800 bg-neutral-900 px-6 py-8 text-center shadow-[inset_0_1px_0_rgba(255,255,255,0.03),0_2px_10px_rgba(0,0,0,0.35)]"
              >
                <p className="text-2xl font-medium text-neutral-100 whitespace-pre-wrap">{currentCard.front}</p>
                <p className="mt-4 text-sm text-neutral-500">Click to reveal answer</p>
              </div>
              <div
                style={backFaceStyle}
                className="absolute inset-0 flex flex-col items-center justify-center rounded-lg border border-neutral-800 bg-neutral-800 px-6 py-8 text-center shadow-[inset_0_1px_0_rgba(255,255,255,0.03),0_2px_10px_rgba(0,0,0,0.35)]"
              >
                <p className="text-xl text-neutral-100 whitespace-pre-wrap">
                  {currentCard.back ? currentCard.back : "No answer provided."}
                </p>
                {currentCard.references && currentCard.references.length > 0 && (
                  <div className="mt-4 text-xs text-neutral-400">
                    References: {currentCard.references.map((r) => `Page ${r.page}`).join(", ")}
                  </div>
                )}
                <p className="mt-4 text-sm text-neutral-500">Click to view prompt</p>
              </div>
            </div>
          </div>

          {/* Navigation */}
          <div className="flex justify-center gap-4">
            <button
              onClick={prevCard}
              className="rounded-lg bg-neutral-800 px-6 py-2 font-semibold text-neutral-100 hover:bg-neutral-700"
            >
              ← Previous
            </button>
            <button
              onClick={nextCard}
              className="rounded-lg bg-neutral-800 px-6 py-2 font-semibold text-neutral-100 hover:bg-neutral-700"
            >
              Next →
            </button>
          </div>
        </div>
      )}

      {flashcards.length === 0 && !loading && (
        <div className="text-center text-neutral-500 py-12">
          Upload a PDF and generate flashcards to get started
        </div>
      )}
    </div>
  );
}
