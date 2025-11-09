export default function Home() {
  return (
    <section className="py-12">
      <div className="mx-auto max-w-6xl grid gap-12 md:grid-cols-2 items-center px-4">
        <div className="space-y-6">
          <h1 className="text-5xl font-bold leading-tight text-neutral-100">
            Ace exams with an{" "}
            <span className="bg-gradient-to-r from-blue-500 to-purple-500 bg-clip-text text-transparent">
              AI coach
            </span>
          </h1>
          <p className="text-lg text-neutral-300">
            Chat with AI, generate personalized quizzes, and build flashcards from your syllabus. Smart studying made simple.
          </p>
          <div className="flex gap-4">
            <a
              href="/chat"
              className="rounded-lg bg-gradient-to-r from-blue-500 to-purple-500 px-6 py-3 font-semibold text-neutral-950 hover:shadow-lg transition-all"
            >
              Start practice
            </a>
            <a
              href="/practice"
              className="rounded-lg border-2 border-blue-500 px-6 py-3 font-semibold text-neutral-100 hover:bg-neutral-900/70 transition-colors"
            >
              Generate quiz
            </a>
          </div>
        </div>

        <div className="rounded-2xl border border-neutral-800 bg-neutral-900 p-8 shadow-[inset_0_1px_0_rgba(255,255,255,0.03),0_2px_10px_rgba(0,0,0,0.35)]">
          <h3 className="mb-4 text-xl font-semibold text-neutral-100">What you get</h3>
          <ul className="space-y-4">
            <li className="flex gap-3">
              <span className="text-2xl">💬</span>
              <div>
                <div className="font-medium text-neutral-100">Topic-aware chat with citations</div>
                <div className="text-sm text-neutral-400">Get explanations backed by sources</div>
              </div>
            </li>
            <li className="flex gap-3">
              <span className="text-2xl">📝</span>
              <div>
                <div className="font-medium text-neutral-100">MCQ quizzes with instant feedback</div>
                <div className="text-sm text-neutral-400">Practice and see explanations immediately</div>
              </div>
            </li>
            <li className="flex gap-3">
              <span className="text-2xl">📊</span>
              <div>
                <div className="font-medium text-neutral-100">Flashcards and progress tracking</div>
                <div className="text-sm text-neutral-400">Track your streak and accuracy</div>
              </div>
            </li>
          </ul>
        </div>
      </div>
    </section>
  );
}
