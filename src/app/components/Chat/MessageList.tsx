export default function MessageList({
  messages,
}: {
  messages: { role: "user" | "assistant"; text: string }[];
}) {
  return (
    <div className="min-h-[50vh] space-y-3">
      {messages.map((m, i) => (
        <div key={i} className={m.role === "user" ? "text-right" : ""}>
          <div
            className={`inline-block max-w-[80%] rounded px-3 py-2 ${
              m.role === "user"
                ? "bg-blue-500 text-neutral-950"
                : "bg-neutral-800 text-neutral-100"
            }`}
          >
            {m.text}
          </div>
        </div>
      ))}
    </div>
  );
}
