import json
import uuid
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
 
LOG_FILE = "chat_log.json"   # file where every chat message is saved
HOST_NAME = "localhost"     # the name in the address bar
PORT = 8080                 # the page will open at http://localhost:8080 (8000 is the backend's port)

 
# PART 1: THE PAGE (HTML, CSS, JavaScript)
# Everything the user sees in the browser is defined in this string.

PAGE = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>Chat</title>
 
<!-- CSS: controls how things look -->
<style>
  body { font-family: sans-serif; max-width: 600px; margin: 20px auto; }

  /* the two tab buttons at the top */
  #tabs { display: flex; gap: 6px; margin-bottom: 12px; }
  .tab { padding: 8px 16px; font-size: 15px; cursor: pointer; }
  .tab.active { font-weight: bold; border-bottom: 3px solid #333; }
 
  /* style for the chat display box and the history results box */
  .box { height: 400px; overflow-y: auto; border: 1px solid #555;
         padding: 10px; font-size: 15px; }

  /* one saved message (your text plus the reply) */
  .item { padding: 8px 0; border-bottom: 1px solid #ddd; white-space: pre-wrap; }
  .meta { display: flex; justify-content: space-between; align-items: center;
          font-size: 12px; color: #777; margin-bottom: 4px; }
  .del { padding: 2px 8px; font-size: 12px; }
  .empty { color: #777; }
 
  /* style for the row holding the text box and Send button */
  #row { display: flex; gap: 6px; margin-top: 10px; }
  #msg { flex: 1; padding: 8px; font-size: 15px; }
  button { padding: 8px 16px; font-size: 15px; }
 
  /* search controls on the history tab */
  #filters { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }
  #filters input { padding: 8px; font-size: 15px; }
  #q { flex: 1 1 100%; }
  label { font-size: 13px; color: #555; display: flex; align-items: center; gap: 4px; }
  #count { font-size: 13px; color: #777; margin-bottom: 6px; }

  #clearRow { margin-top: 10px; text-align: right; }
</style>
</head>
<body>

  <!-- TABS: switch between the chat and the saved history -->
  <div id="tabs">
    <button class="tab active" id="tabChat">Chat</button>
    <button class="tab" id="tabHistory">History</button>
  </div>

  <!-- CHAT TAB -->
  <div id="chatTab">
    <div id="chat" class="box"></div>
    <div id="row">
      <input id="msg" type="text" autofocus>
      <button id="send">Send</button>
    </div>
    <div id="clearRow">
      <button id="clearAll">Delete entire chat</button>
    </div>
  </div>
 
  <!-- HISTORY TAB: search by keyword and/or date range -->
  <div id="historyTab" style="display:none">
    <div id="filters">
      <input id="q" type="text" placeholder="Search by keyword">
      <label>From <input id="start" type="date"></label>
      <label>To <input id="end" type="date"></label>
      <button id="reset">Reset</button>
    </div>
    <div id="count"></div>
    <div id="results" class="box"></div>
  </div>
 
<!-- JavaScript: controls what happens when you click or type -->
<script>
  const chat = document.getElementById("chat");
  const results = document.getElementById("results");
  const msg = document.getElementById("msg");

  // SHOW A LIST OF MESSAGES inside a box (used by both tabs)
  // textContent is used so anything typed is shown as plain text, never as HTML
  function render(box, messages, emptyText) {
    box.textContent = "";
    if (messages.length === 0) {
      const p = document.createElement("div");
      p.className = "empty";
      p.textContent = emptyText;
      box.appendChild(p);
      return;
    }
    for (const m of messages) {
      const item = document.createElement("div");
      item.className = "item";
 
      const meta = document.createElement("div");
      meta.className = "meta";
      const when = document.createElement("span");
      when.textContent = m.date + " " + m.time;
      const del = document.createElement("button");
      del.className = "del";
      del.textContent = "Delete";
      del.onclick = () => deleteOne(m.id);
      meta.append(when, del);
 
      const you = document.createElement("div");
      you.textContent = "You: " + m.text;
      const bot = document.createElement("div");
      bot.textContent = m.reply;
 
      item.append(meta, you, bot);
      box.appendChild(item);
    }
  }

  // helper to send data to the Python server
  async function post(path, data) {
    const r = await fetch(path, { method: "POST", body: JSON.stringify(data || {}) });
    return (await r.json()).messages;
  }

  // CHAT TAB: load and show every saved message
  async function loadChat() {
    const r = await fetch("/history");
    render(chat, (await r.json()).messages, "No messages yet.");
    chat.scrollTop = chat.scrollHeight;   // scroll to the newest message
  }

  // HISTORY TAB: ask the server for messages matching the search boxes
  async function runSearch() {
    const params = new URLSearchParams({
      q: document.getElementById("q").value,
      start: document.getElementById("start").value,
      end: document.getElementById("end").value
    });
    const r = await fetch("/search?" + params.toString());
    const found = (await r.json()).messages;
    render(results, found, "No messages match your search.");
    document.getElementById("count").textContent = found.length + " message(s) found";
  }
 
  // reload both tabs (used after a delete)
  async function refreshAll() {
    await loadChat();
    await runSearch();
  }
 
  // SEND MESSAGE: sends the typed text to the Python server,
  async function send() {
    const text = msg.value.trim();
    if (!text) return;
    msg.value = "";
    render(chat, await post("/send", { text: text }), "No messages yet.");
    chat.scrollTop = chat.scrollHeight;
    runSearch();
  }

  // DELETE ONE MESSAGE
  async function deleteOne(id) {
    if (!confirm("Delete this message?")) return;
    await post("/delete", { id: id });
    refreshAll();
  }
 
  // DELETE THE WHOLE CHAT
  async function deleteAll() {
    if (!confirm("Delete the entire chat history? This cannot be undone.")) return;
    await post("/clear");
    refreshAll();
  }

  // SWITCH TABS
  function showTab(name) {
    document.getElementById("chatTab").style.display = name === "chat" ? "" : "none";
    document.getElementById("historyTab").style.display = name === "history" ? "" : "none";
    document.getElementById("tabChat").classList.toggle("active", name === "chat");
    document.getElementById("tabHistory").classList.toggle("active", name === "history");
    if (name === "history") runSearch();
  }
 
  // connect buttons and keys to their functions
  document.getElementById("send").onclick = send;
  msg.addEventListener("keydown", e => { if (e.key === "Enter") send(); });
  document.getElementById("clearAll").onclick = deleteAll;
  document.getElementById("tabChat").onclick = () => showTab("chat");
  document.getElementById("tabHistory").onclick = () => showTab("history");
  document.getElementById("q").addEventListener("input", runSearch);
  document.getElementById("start").addEventListener("change", runSearch);
  document.getElementById("end").addEventListener("change", runSearch);
  document.getElementById("reset").onclick = () => {
    document.getElementById("q").value = "";
    document.getElementById("start").value = "";
    document.getElementById("end").value = "";
    runSearch();
  };
 
  // run once when the page first opens
  loadChat();
</script>
</body>
</html>
"""
 
 
# PART 2: THE REPLY
# Decides what the app says back after each message.

def generate_response(text):
    # Placeholder reply. Swap this out for your own logic later.
    return "Saved: " + text
 
 

# PART 3: SAVING AND LOADING
# Reads the saved chat from the file.

def read_log():
    try:
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []   # no file (or an unreadable one) means no messages yet

def write_log(messages):
    with open(LOG_FILE, "w", encoding="utf-8") as f:
        json.dump(messages, f, indent=2)

def search_log(messages, keyword, start, end):
    keyword = keyword.strip().lower()
    found = []
    for m in messages:
        # keyword must appear in what you typed or in the reply
        if keyword and keyword not in (m["text"] + " " + m["reply"]).lower():
            continue
        # dates are stored as YYYY-MM-DD, so plain string comparison works
        if start and m["date"] < start:
            continue
        if end and m["date"] > end:
            continue
        found.append(m)
    return found
 

# PART 4: THE SERVER
# Python listens for requests from the page and answers them.

class Handler(BaseHTTPRequestHandler):
 
    # helper that sends a response back to the browser
    def reply(self, body, content_type):
        data = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    # helper that sends a list of messages as JSON
    def reply_messages(self, messages):
        self.reply(json.dumps({"messages": messages}), "application/json")
 
    # GET requests: the browser is asking for something
    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/history":
            # the page wants every saved message
            self.reply_messages(read_log())
        elif url.path == "/search":
            # the page wants messages matching a keyword and/or date range
            p = parse_qs(url.query)
            found = search_log(
                read_log(),
                p.get("q", [""])[0],
                p.get("start", [""])[0],
                p.get("end", [""])[0],
            )
            self.reply_messages(found)
        else:
            # anything else means the page itself (the UI above)
            self.reply(PAGE, "text/html; charset=utf-8")
 
    # POST requests: the page is sending us something to change
    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        data = json.loads(self.rfile.read(length) or "{}")
        messages = read_log()
 
        if self.path == "/send":
            # add a new message with the current date and time
            now = datetime.now()
            text = data["text"]
            messages.append({
                "id": uuid.uuid4().hex,
                "date": now.strftime("%Y-%m-%d"),
                "time": now.strftime("%H:%M"),
                "text": text,
                "reply": generate_response(text),
            })
            write_log(messages)
 
        elif self.path == "/delete":
            # remove the one message with this id
            messages = [m for m in messages if m["id"] != data.get("id")]
            write_log(messages)
 
        elif self.path == "/clear":
            # remove everything
            messages = []
            write_log(messages)
 
        # send the updated chat back so the display can refresh
        self.reply_messages(messages)
 
    def log_message(self, *args):
        pass  # keeps the terminal quiet
 

# PART 5: START THE APP
# Runs when you type: python Phase1Frontend/app.py

if __name__ == "__main__":
    print(f"Open http://{HOST_NAME}:{PORT} in your browser (Ctrl+C to stop)")
    webbrowser.open(f"http://{HOST_NAME}:{PORT}")         # open the browser
    HTTPServer(("127.0.0.1", PORT), Handler).serve_forever()   # start server
