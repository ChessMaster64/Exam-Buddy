/* eslint-disable @typescript-eslint/no-explicit-any */
"use client";
import { useMemo, useState } from "react";
import { getUserId } from "../lib/api";
import MessageList from "../components/Chat/MessageList";
import Composer from "../components/Chat/Composer";
import CitationPanel from "../components/Chat/CitationPanel";

export default function ChatPage() {
  const [messages, setMessages] = useState<{ role: "user" | "assistant"; text: string }[]>([]);
  const [citations, setCitations] = useState<any[]>([]);
  // Removed: selected state (PDF-only)
  const [pdfFile, setPdfFile] = useState<File | null>(null);
  const [docId, setDocId] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const userId = useMemo(() => getUserId(), []);

  // No topics or chat history: PDF-only mode

  async function handlePdfUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setPdfFile(file);
    setUploading(true);
    try {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("userId", userId);
      const response = await fetch("http://127.0.0.1:8001/api/upload", {
        method: "POST",
        body: formData,
      });
      const data = await response.json();
      setDocId(data.docId);
      setMessages([{ role: "assistant", text: `PDF "${file.name}" uploaded successfully! You can now ask questions about it.` }]);
    } catch (error) {
      console.error("Upload error:", error);
      setMessages([{ role: "assistant", text: "Error uploading PDF. Please try again." }]);
    } finally {
      setUploading(false);
    }
  }

  async function send(text: string) {
    setMessages((m) => [...m, { role: "user", text }]);
    if (docId) {
      // Use PDF-based chat endpoint
      try {
        const formData = new FormData();
        formData.append("docId", docId);
        formData.append("query", text);
        const response = await fetch("http://127.0.0.1:8001/api/chat", {
          method: "POST",
          body: formData,
        });
        const data = await response.json();
        setMessages((m) => [...m, { role: "assistant", text: data.answer }]);
        if (data.references) {
          setCitations(data.references.map((ref: any) => ({ title: `Page ${ref.page}`, content: "" })));
        }
      } catch (error) {
        console.error("Chat error:", error);
        setMessages((m) => [...m, { role: "assistant", text: "Error processing your question." }]);
      }
    } else {
      setMessages((m) => [...m, { role: "assistant", text: "Please upload a PDF to start chatting." }]);
    }
  }

  return (
    <div className="mx-auto max-w-7xl px-4">
      {/* PDF Upload Section */}
      <div className="mb-6 rounded-xl border border-neutral-800 bg-neutral-900 p-6 shadow-[inset_0_1px_0_rgba(255,255,255,0.03),0_2px_10px_rgba(0,0,0,0.35)]">
        <h2 className="mb-4 flex items-center gap-2 text-xl font-semibold text-neutral-100">
          <span>📄</span> Upload PDF for Chat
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
              <span>PDF ready for chat</span>
            </div>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 md:grid-cols-[280px_1fr_320px]">
        {/* Left panel removed: PDF-only mode */}

        {/* Center chat */}
        <section
          className="flex flex-col rounded-xl border border-neutral-800 bg-neutral-900 shadow-[inset_0_1px_0_rgba(255,255,255,0.03),0_2px_10px_rgba(0,0,0,0.35)]"
          style={{ height: "calc(100vh - 320px)" }}
        >
          <div className="flex-1 overflow-y-auto p-4">
            <MessageList messages={messages} />
          </div>
          <div className="border-t border-neutral-800 p-4">
            <Composer onSend={send} />
          </div>
        </section>

        {/* Right citations */}
        <aside className="h-fit rounded-xl border border-neutral-800 bg-neutral-900 p-4 shadow-[inset_0_1px_0_rgba(255,255,255,0.03),0_2px_10px_rgba(0,0,0,0.35)]">
          <CitationPanel citations={citations} />
        </aside>
      </div>
    </div>
  );
}
