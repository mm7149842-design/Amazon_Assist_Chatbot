const $ = id => document.getElementById(id);

const chat = $("chat");
const launcher = $("launcher");
const messages = $("messages");

let sessionId = localStorage.getItem("amazonAssistSession") || "";
let chosenPhoto = null;

function openChat() {
    chat.hidden = false;
    launcher.style.display = "none";
    loadSessions();
    $("messageInput").focus();
}

function closeChat() {
    chat.hidden = true;
    launcher.style.display = "grid";
}

$("launcher").onclick = openChat;
$("closeChat").onclick = closeChat;
$("heroChat").onclick = openChat;
$("newChat").onclick = newConversation;
$("historyNew").onclick = newConversation;

// Safely escape HTML
function safeText(text) {
    return String(text).replace(/[&<>"']/g, c => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    }[c]));
}

// Format bold text safely
function formatInline(text) {
    return safeText(text).replace(
        /\*\*(.*?)\*\*/g,
        "<strong>$1</strong>"
    );
}

// Convert Markdown headings, paragraphs and lists
function formatMessage(text) {
    const lines = String(text).split(/\r?\n/);
    let html = "";
    let listType = null;

    function closeList() {
        if (listType) {
            html += listType === "ul" ? "</ul>" : "</ol>";
            listType = null;
        }
    }

    for (const line of lines) {
        const trimmed = line.trim();

        // Empty line
        if (!trimmed) {
            closeList();
            html += '<div class="message-space"></div>';
            continue;
        }

        // Horizontal divider
        if (/^---+$/.test(trimmed)) {
            closeList();
            html += "<hr>";
            continue;
        }

        // Headings: #, ##, ###
        const heading = trimmed.match(/^(#{1,3})\s+(.+)$/);

        if (heading) {
            closeList();
            const level = heading[1].length;
            html += `<h${level}>${formatInline(heading[2])}</h${level}>`;
            continue;
        }

        // Numbered list
        const numbered = trimmed.match(/^\d+[.)]\s+(.+)$/);

        if (numbered) {
            if (listType !== "ol") {
                closeList();
                html += "<ol>";
                listType = "ol";
            }

            html += `<li>${formatInline(numbered[1])}</li>`;
            continue;
        }

        // Bullet list: *, -, or •
        const bullet = trimmed.match(/^[*-]\s+(.+)$/) ||
                       trimmed.match(/^•\s+(.+)$/);

        if (bullet) {
            if (listType !== "ul") {
                closeList();
                html += "<ul>";
                listType = "ul";
            }

            html += `<li>${formatInline(bullet[1])}</li>`;
            continue;
        }

        // Normal paragraph
        closeList();
        html += `<p>${formatInline(trimmed)}</p>`;
    }

    closeList();
    return html;
}

// Display chat message
function addMessage(sender, text, time = "Just now") {
    const item = document.createElement("div");
    item.className = "message " + sender;

    const who = document.createElement("div");
    who.className = "who";
    who.textContent = sender === "bot" ? "Amazon Assist" : "You";

    const bubble = document.createElement("div");
    bubble.className = "bubble";

    bubble.innerHTML = formatMessage(text);

    const stamp = document.createElement("div");
    stamp.className = "stamp";
    stamp.textContent = time;

    item.append(who, bubble, stamp);
    messages.append(item);
    messages.scrollTop = messages.scrollHeight;
}

function welcome() {
    messages.innerHTML = "";
    addMessage(
        "bot",
        "Hello! Welcome to Amazon Assist.\nI can help with Amazon questions and general questions. What can I help you with?"
    );
}

async function newConversation() {
    try {
        const r = await fetch("/api/sessions", { method: "POST" });
        if (!r.ok) throw new Error("Could not create conversation.");

        const data = await r.json();
        sessionId = data.id;
        localStorage.setItem("amazonAssistSession", sessionId);

        welcome();
        loadSessions();
    } catch (error) {
        addMessage("bot", error.message);
    }
}

async function loadSessions() {
    try {
        const r = await fetch("/api/sessions");
        if (!r.ok) return;

        const data = await r.json();
        const list = $("historyList");
        list.innerHTML = "";

        data.forEach(s => {
            const b = document.createElement("button");
            b.className = "history-item" + (s.id === sessionId ? " active" : "");
            b.textContent = s.title;
            b.title = s.title;
            b.onclick = () => openHistory(s.id);
            list.append(b);
        });
    } catch (error) {
        console.error("Session loading error:", error);
    }
}

async function openHistory(id) {
    try {
        sessionId = id;
        localStorage.setItem("amazonAssistSession", id);

        const r = await fetch("/api/history/" + encodeURIComponent(id));
        if (!r.ok) throw new Error("Could not load chat history.");

        const data = await r.json();
        messages.innerHTML = "";

        if (!data.length) welcome();

        data.forEach(m => {
            addMessage(
                m.sender,
                m.message,
                new Date(m.created_at).toLocaleTimeString([], {
                    hour: "2-digit",
                    minute: "2-digit"
                })
            );
        });

        loadSessions();
    } catch (error) {
        addMessage("bot", error.message);
    }
}

async function sendMessage(value) {
    const message = (value === undefined
        ? $("messageInput").value
        : value).trim();

    if (!message && !chosenPhoto) return;

    const sendButton = $("chatForm").querySelector('[type="submit"]');

    if (sendButton) sendButton.disabled = true;

    if (!sessionId) {
        try {
            const r = await fetch("/api/sessions", { method: "POST" });
            if (!r.ok) throw new Error("Could not create conversation.");

            const data = await r.json();
            sessionId = data.id;
            localStorage.setItem("amazonAssistSession", sessionId);
        } catch (error) {
            addMessage("bot", error.message);
            if (sendButton) sendButton.disabled = false;
            return;
        }
    }

    addMessage("user", message || "[Product photo attached]");

    const body = new FormData();
    body.append("message", message);
    body.append("session_id", sessionId);

    if (chosenPhoto) body.append("photo", chosenPhoto);

    $("messageInput").value = "";
    chosenPhoto = null;
    $("photo").value = "";
    $("preview").hidden = true;
    $("preview").innerHTML = "";

    const waiting = document.createElement("div");
    waiting.className = "message bot";

    const who = document.createElement("div");
    who.className = "who";
    who.textContent = "Amazon Assist";

    const bubble = document.createElement("div");
    bubble.className = "bubble";
    bubble.textContent = "Preparing your answer…";

    waiting.append(who, bubble);
    messages.append(waiting);
    messages.scrollTop = messages.scrollHeight;

    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 150000);

    try {
        const r = await fetch("/api/chat", {
            method: "POST",
            body,
            signal: controller.signal
        });

        const data = await r.json();
        waiting.remove();

        if (!r.ok) throw new Error(data.error || "Unable to send message.");

        addMessage("bot", data.reply);
        loadSessions();

    } catch (error) {
        waiting.remove();

        if (error.name === "AbortError") {
            addMessage("bot", "The response took too long. Please try again.");
        } else {
            addMessage("bot", "Sorry, I couldn't process that. " + error.message);
        }
    } finally {
        clearTimeout(timeout);
        if (sendButton) sendButton.disabled = false;
        $("messageInput").focus();
    }
}

$("chatForm").addEventListener("submit", e => {
    e.preventDefault();
    sendMessage();
});

document.querySelectorAll("[data-question]").forEach(b => {
    b.addEventListener("click", () => {
        openChat();
        sendMessage(b.dataset.question);
    });
});

$("photo").addEventListener("change", () => {
    chosenPhoto = $("photo").files[0] || null;

    const p = $("preview");
    p.hidden = !chosenPhoto;
    p.innerHTML = "";

    if (chosenPhoto) {
        const img = document.createElement("img");
        img.src = URL.createObjectURL(chosenPhoto);

        const label = document.createElement("span");
        label.textContent = chosenPhoto.name;

        p.append(img, label);
    }
});

const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;

if (Speech) {
    const recognition = new Speech();
    recognition.lang = "en-IN";
    recognition.interimResults = false;

    $("voice").onclick = () => {
        $("hint").textContent = "Listening… Speak now.";

        try {
            recognition.start();
        } catch (error) {
            $("hint").textContent = "Microphone is already active.";
        }
    };

    recognition.onresult = e => {
        $("messageInput").value = e.results[0][0].transcript;
        $("hint").textContent = "Speech converted to text. Press Send to submit.";
    };

    recognition.onerror = e => {
        $("hint").textContent = "Voice input issue: " + e.error;
    };

    recognition.onend = () => {
        if ($("hint").textContent === "Listening… Speak now.") {
            $("hint").textContent = "Voice input stopped.";
        }
    };
} else {
    $("voice").disabled = true;
    $("voice").title = "Speech recognition is not supported in this browser.";
}

(async () => {
    if (sessionId) {
        await openHistory(sessionId);
    } else {
        await newConversation();
    }
})();
