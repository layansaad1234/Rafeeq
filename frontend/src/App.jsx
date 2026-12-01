import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion, MotionConfig } from "framer-motion";

const COPY = {
  en: {
    brand: "Rafeeq",
    arabic: "رفيق",
    eyebrow: "YOUR GUIDE THROUGH IMPORTANT MOMENTS",
    title: "A little guidance,",
    titleAccent: "when it matters most.",
    intro: "Understand the steps, find the right government service, and know where to go next.",
    prompt: "What would you like help with?",
    placeholder: "Tell Rafeeq what happened...",
    send: "Send",
    suggestionsTitle: "You can start with",
    suggestions: [
      "A family member has passed away. What should I do?",
      "How do I issue a death certificate?",
      "What documents do I need for heirs documentation?",
    ],
    note: "Rafeeq provides guidance based on available official sources. Always verify requirements with the relevant authority.",
    sources: "Official sources",
    searching: "Checking the available information",
    error: "Something went wrong: ",
    newChat: "New conversation",
    assistant: "Rafeeq",
    language: "العربية",
  },
  ar: {
    brand: "رفيق",
    arabic: "Rafeeq",
    eyebrow: "دليلك في المواقف المهمة",
    title: "خطوة بخطوة،",
    titleAccent: "نعينك تعرف وش تسوي.",
    intro: "افهم الإجراءات، واعرف الخدمات الحكومية المناسبة، والخطوة التالية لك.",
    prompt: "كيف نقدر نساعدك؟",
    placeholder: "اشرح لرفيق وضعك...",
    send: "إرسال",
    suggestionsTitle: "تقدر تبدأ بأحد هالأسئلة",
    suggestions: [
      "توفى أحد أفراد عائلتي، وش الإجراءات؟",
      "كيف أطلع شهادة وفاة؟",
      "وش المستندات المطلوبة لحصر الورثة؟",
    ],
    note: "يقدم رفيق إرشادات بالاستناد إلى المصادر الرسمية المتاحة. تأكد دائماً من المتطلبات لدى الجهة المختصة.",
    sources: "المصادر الرسمية",
    searching: "جارٍ البحث في المعلومات المتاحة",
    error: "حدث خطأ: ",
    newChat: "محادثة جديدة",
    assistant: "رفيق",
    language: "English",
  },
};

const spring = { type: "spring", stiffness: 300, damping: 28, mass: 0.85 };

function Mark() {
  return (
    <div className="brand-mark" aria-hidden="true">
      <span />
      <span />
      <span />
    </div>
  );
}

export default function App() {
  const [lang, setLang] = useState("en");
  const t = COPY[lang];
  const [messages, setMessages] = useState([]);
  const [history, setHistory] = useState([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const endRef = useRef(null);
  const inputRef = useRef(null);
  const chatting = messages.length > 0;
  const isArabic = lang === "ar";

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, busy]);

  async function ask(question) {
    if (!question.trim() || busy) return;
    setInput("");
    setMessages((current) => [
      ...current,
      { id: crypto.randomUUID(), role: "user", text: question },
    ]);
    setBusy(true);

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, history }),
      });
      const responseText = await res.text();

let data;

try {
  data = JSON.parse(responseText);
} catch {
  throw new Error(
    `Invalid server response (${res.status}). Please check the backend.`
  );
}

if (!res.ok) {
  throw new Error(data.error || res.statusText);
}
      setHistory(data.history || []);
      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "bot",
          text: data.answer,
          sources: data.sources || [],
          seconds: data.seconds,
          tools: data.tools || [],
        },
      ]);
    } catch (error) {
      setMessages((current) => [
        ...current,
        { id: crypto.randomUUID(), role: "bot", text: t.error + error.message, error: true },
      ]);
    } finally {
      setBusy(false);
      inputRef.current?.focus();
    }
  }

  function resetChat() {
    setMessages([]);
    setHistory([]);
    setInput("");
    inputRef.current?.focus();
  }

  return (
    <MotionConfig reducedMotion="user">
      <div className={`app ${isArabic ? "rtl" : ""}`} dir={isArabic ? "rtl" : "ltr"}>
        <div className="ambient ambient-one" />
        <div className="ambient ambient-two" />

        <header className="topbar">
          <button className="brand-lockup" onClick={resetChat} aria-label={t.newChat}>
            <Mark />
            <span className="brand-name">{t.brand}</span>
            <span className="brand-divider" />
            <span className="brand-arabic">{isArabic ? "مساعدك" : "رفيقك"}</span>
          </button>

          <div className="header-actions">
            {chatting && (
              <button className="new-chat" onClick={resetChat}>
                <span aria-hidden="true">＋</span> {t.newChat}
              </button>
            )}
            <button className="language-toggle" onClick={() => setLang(isArabic ? "en" : "ar")}>
              <span aria-hidden="true">◎</span> {t.language}
            </button>
          </div>
        </header>

        <main className={`chat-shell ${chatting ? "has-chat" : ""}`}>
          <AnimatePresence mode="wait">
            {!chatting && (
              <motion.section
                className="welcome"
                key={`welcome-${lang}`}
                initial={{ opacity: 0, y: 16 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -12 }}
                transition={spring}
              >
                <div className="welcome-symbol"><Mark /></div>
                <p className="eyebrow">{t.eyebrow}</p>
                <h1>{t.title}<br /><em>{t.titleAccent}</em></h1>
                <p className="intro">{t.intro}</p>

                <div className="suggestion-area">
                  <p className="suggestion-label">{t.suggestionsTitle}</p>
                  <div className="suggestions">
                    {t.suggestions.map((suggestion, index) => (
                      <motion.button
                        key={`${lang}-${suggestion}`}
                        className="suggestion"
                        onClick={() => ask(suggestion)}
                        whileHover={{ y: -2 }}
                        whileTap={{ scale: 0.985 }}
                        transition={spring}
                      >
                        <span className="suggestion-number">0{index + 1}</span>
                        <span>{suggestion}</span>
                        <span className="suggestion-arrow" aria-hidden="true">↗</span>
                      </motion.button>
                    ))}
                  </div>
                </div>
                <p className="disclaimer">{t.note}</p>
              </motion.section>
            )}
          </AnimatePresence>

          {chatting && (
            <div className="conversation-heading">
              <span className="conversation-dot" />
              {t.assistant}
            </div>
          )}

          <div className="messages">
            <AnimatePresence initial={false}>
              {messages.map((message) => (
                <Message key={message.id} msg={message} t={t} />
              ))}
              {busy && <Typing key="typing" label={t.searching} />}
            </AnimatePresence>
            <div ref={endRef} />
          </div>
        </main>

        <footer className="footer">
          <motion.form
            className="composer"
            onSubmit={(event) => { event.preventDefault(); ask(input); }}
            initial={{ y: 16, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            transition={{ ...spring, delay: 0.1 }}
          >
            <input
              ref={inputRef}
              value={input}
              onChange={(event) => setInput(event.target.value)}
              placeholder={t.placeholder}
              dir="auto"
              aria-label={t.placeholder}
            />
            <button type="submit" disabled={busy || !input.trim()}>
              {busy ? <span className="button-loader" /> : <>{t.send}<span aria-hidden="true"> ↗</span></>}
            </button>
          </motion.form>
          <p className="footer-note">{t.note}</p>
        </footer>
      </div>
    </MotionConfig>
  );
}

function Message({ msg, t }) {
  const [open, setOpen] = useState(false);
  const isUser = msg.role === "user";
  return (
    <motion.article
      layout
      className={`message-row ${isUser ? "user-row" : "bot-row"} ${msg.error ? "message-error" : ""}`}
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={spring}
    >
      {!isUser && <div className="message-avatar"><Mark /></div>}
      <div className={`message-bubble ${isUser ? "user-bubble" : "bot-bubble"}`}>
        <div className="message-text" dir="auto">{msg.text}</div>
        {msg.sources?.length > 0 && (
          <div className="sources">
            <button className="sources-toggle" onClick={() => setOpen((value) => !value)}>
              <span>{t.sources} ({msg.sources.length})</span>
              <span className={`source-chevron ${open ? "opened" : ""}`}>⌄</span>
            </button>
            <AnimatePresence initial={false}>
              {open && (
                <motion.div
                  className="source-list"
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: "auto", opacity: 1 }}
                  exit={{ height: 0, opacity: 0 }}
                >
                  {msg.sources.map((source, index) => (
                    <div className="source-item" key={source.id || index}>
                      <strong>{source.id || `Source ${index + 1}`}</strong>
                      <span dir="auto">{source.text}</span>
                    </div>
                  ))}
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        )}
        {msg.seconds !== undefined && (
          <div className="message-meta">
            {msg.seconds}s{msg.tools?.length ? ` · ${msg.tools.join(", ")}` : ""}
          </div>
        )}
      </div>
    </motion.article>
  );
}

function Typing({ label }) {
  return (
    <motion.div className="message-row bot-row" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
      <div className="message-avatar"><Mark /></div>
      <div className="typing-bubble" role="status" aria-label={label}>
        <span /><span /><span />
      </div>
    </motion.div>
  );
}
