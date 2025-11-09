/* eslint-disable @next/next/no-html-link-for-pages */
import "./globals.css";

export const metadata = {
  title: "Exam Buddy - AI Exam Prep Coach",
  description: "Chat, generate quizzes, and build flashcards from your syllabus",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-neutral-950 text-neutral-100">
        {/* Header with high contrast */}
        <header className="sticky top-0 z-50 border-b border-neutral-800 bg-neutral-900 text-neutral-100 backdrop-blur">
          <div className="mx-auto max-w-7xl px-6 py-3">
            <div className="flex items-center justify-between">
              <a
                href="/"
                className="text-2xl font-bold bg-gradient-to-r from-blue-600 to-purple-600 bg-clip-text text-transparent"
              >
                Exam Buddy
              </a>
              <nav className="flex gap-6 text-sm font-semibold">
                <a href="/chat" className="hover:text-blue-600 transition-colors">
                  Chat
                </a>
                <a href="/flashcards" className="hover:text-blue-600 transition-colors">
                  Flashcards
                </a>
                <a href="/practice" className="hover:text-blue-600 transition-colors">
                  Practice
                </a>
                <a href="/profile" className="hover:text-blue-600 transition-colors">
                  Profile
                </a>
              </nav>
            </div>
          </div>
        </header>

        {/* Main canvas */}
        <main className="mx-auto max-w-7xl px-6 py-6">{children}</main>
      </body>
    </html>
  );
}
