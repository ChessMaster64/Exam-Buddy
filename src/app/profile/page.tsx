"use client";
import { useEffect, useMemo, useState } from "react";
import { getProfile, getUserId } from "../lib/api";

export default function ProfilePage() {
  const userId = useMemo(() => getUserId(), []);
  const [stats, setStats] = useState<{ quizzes: number; accuracy: number; streak: number }>({
    quizzes: 0,
    accuracy: 0,
    streak: 0,
  });
  const [pdfFile, setPdfFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadedDocs, setUploadedDocs] = useState<Array<{ docId: string; filename: string; pages: number }>>([]);

  useEffect(() => {
    getProfile(userId).then(setStats);
  }, [userId]);

  async function handlePdfUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    
    setPdfFile(file);
    setUploading(true);
    
    try {
      const formData = new FormData();
      formData.append("file", file);
      
      const response = await fetch("http://127.0.0.1:8001/api/upload", {
        method: "POST",
        body: formData,
      });
      
      const data = await response.json();
      setUploadedDocs([...uploadedDocs, { 
        docId: data.docId, 
        filename: file.name, 
        pages: data.pages || 0 
      }]);
      setPdfFile(null);
    } catch (error) {
      console.error("Upload error:", error);
      alert("Error uploading PDF. Please try again.");
    } finally {
      setUploading(false);
    }
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4">
      <h2 className="text-2xl font-semibold text-neutral-100">Your Progress</h2>

      <div className="grid gap-4 md:grid-cols-3">
        <div className="rounded-xl border border-neutral-800 bg-neutral-900 p-4">
          <div className="text-3xl font-bold text-blue-400">{stats.quizzes}</div>
          <div className="text-sm text-neutral-400">Quizzes taken</div>
        </div>
        <div className="rounded-xl border border-neutral-800 bg-neutral-900 p-4">
          <div className="text-3xl font-bold text-emerald-400">{stats.accuracy}%</div>
          <div className="text-sm text-neutral-400">Average accuracy</div>
        </div>
        <div className="rounded-xl border border-neutral-800 bg-neutral-900 p-4">
          <div className="text-3xl font-bold text-purple-400">{stats.streak}</div>
          <div className="text-sm text-neutral-400">Day streak</div>
        </div>
      </div>

      {/* PDF Management Section */}
      <div className="rounded-xl border border-neutral-800 bg-neutral-900 p-6 shadow-[inset_0_1px_0_rgba(255,255,255,0.03),0_2px_10px_rgba(0,0,0,0.35)]">
        <h3 className="mb-4 flex items-center gap-2 text-xl font-semibold text-neutral-100">
          <span>📚</span> My PDF Documents
        </h3>
        
        {/* Upload Section */}
        <div className="mb-6">
          <label className="cursor-pointer">
            <div className="rounded-lg border-2 border-dashed border-neutral-700 bg-neutral-800 p-6 text-center transition hover:border-blue-500 hover:bg-neutral-750">
              <input
                type="file"
                accept=".pdf"
                onChange={handlePdfUpload}
                className="hidden"
                disabled={uploading}
              />
              <div className="flex flex-col items-center gap-2">
                <span className="text-3xl">📄</span>
                <p className="text-sm text-neutral-300">
                  {pdfFile ? pdfFile.name : uploading ? "Uploading..." : "Click to upload PDF"}
                </p>
                <p className="text-xs text-neutral-500">Upload study materials to use across Chat, Quiz, and Flashcards</p>
              </div>
            </div>
          </label>
        </div>

        {/* Uploaded Documents List */}
        {uploadedDocs.length > 0 ? (
          <div className="space-y-3">
            <h4 className="text-sm font-semibold text-neutral-400">Uploaded Documents</h4>
            {uploadedDocs.map((doc) => (
              <div
                key={doc.docId}
                className="flex items-center justify-between rounded-lg border border-neutral-800 bg-neutral-950 p-4"
              >
                <div className="flex items-center gap-3">
                  <span className="text-2xl">📄</span>
                  <div>
                    <p className="font-medium text-neutral-100">{doc.filename}</p>
                    <p className="text-xs text-neutral-500">
                      {doc.pages} pages • ID: {doc.docId.substring(0, 8)}...
                    </p>
                  </div>
                </div>
                <div className="flex gap-2">
                  <button
                    className="rounded-lg bg-blue-600 px-3 py-1 text-xs font-medium text-white hover:bg-blue-500"
                    onClick={() => navigator.clipboard.writeText(doc.docId)}
                  >
                    Copy ID
                  </button>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-center text-sm text-neutral-500">No documents uploaded yet</p>
        )}
      </div>

      <p className="text-neutral-300">Complete quizzes and chat sessions to see your progress here.</p>
    </div>
  );
}
