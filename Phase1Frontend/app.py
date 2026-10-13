import json
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
 
LOG_FILE = "chat_log.txt"   # file where every chat message is saved
HOST_NAME = "patientchat"   # the name in the address bar (needs a one-time setup, see below)
PORT = 8001                 # the page will open at http://patientchat:8000

 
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
 
  /* style for the chat display box */
  #chat { height: 400px; overflow-y: auto; border: 1px solid #555;
          padding: 10px; white-space: pre-wrap; font-size: 15px; }
 
  /* style for the row holding the text box and Send button */
  #row { display: flex; gap: 6px; margin-top: 10px; }
 
  /* style for the text box */
  #msg { flex: 1; padding: 8px; font-size: 15px; }
 
  /* style for the Send button */
  button { padding: 8px 16px; font-size: 15px; }
</style>
</head>
<body>
 
  <!-- CHAT DISPLAY: shows all past messages (read only) -->
  <div id="chat"></div>
 
  <!-- INPUT ROW: the text box and the Send button -->
  <div id="row">
    <input id="msg" type="text" autofocus>   <!-- TEXT BOX -->
    <button id="send">Send</button>          <!-- SEND BUTTON -->
  </div>
 
<!-- JavaScript: controls what happens when you click or type -->
<script>
  // grab the chat display and the text box so we can use them below
  const chat = document.getElementById("chat");
  const msg = document.getElementById("msg");
 
  // LOAD HISTORY: asks the Python server for saved messages
  // and shows them in the chat display when the page opens
  async function load() {
    const r = await fetch("/history");
    chat.textContent = (await r.json()).text;
    chat.scrollTop = chat.scrollHeight;   // scroll to the newest message
  }
 
  // SEND MESSAGE: sends the typed text to the Python server,
  // then shows the updated chat in the display
  async function send() {
    const text = msg.value.trim();
    if (!text) return;                    // do nothing if the box is empty
    msg.value = "";                       // clear the text box
    const r = await fetch("/send", {
      method: "POST",
      body: JSON.stringify({ text: text })
    });
    chat.textContent = (await r.json()).text;
    chat.scrollTop = chat.scrollHeight;
  }
 
  // connect the Send button click and the Enter key to send()
  document.getElementById("send").onclick = send;
  msg.addEventListener("keydown", e => { if (e.key === "Enter") send(); });
 
  // run load() once when the page first opens
  load();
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
            return f.read()
    except FileNotFoundError:
        return ""   # no file yet means no messages yet
 
 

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
 
    # GET requests: the browser is asking for something
    def do_GET(self):
        if self.path == "/history":
            # the page wants the saved chat
            self.reply(json.dumps({"text": read_log()}), "application/json")
        else:
            # anything else means the page itself (the UI above)
            self.reply(PAGE, "text/html; charset=utf-8")
 
    # POST requests: the page is sending us a new message
    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        text = json.loads(self.rfile.read(length))["text"]   # the typed message
 
        # build the chat entry: your message plus the app's reply
        entry = "You: " + text + "\n\n" + generate_response(text) + "\n\n"
 
        # SAVE the entry to the file
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(entry)
 
        # send the full updated chat back so the display can refresh
        self.reply(json.dumps({"text": read_log()}), "application/json")
 
    def log_message(self, *args):
        pass  # keeps the terminal quiet
 

# PART 5: START THE APP
# Runs when you type: python3 chat_app_web.py

if __name__ == "__main__":
    print(f"Open http://{HOST_NAME}:{PORT} in your browser (Ctrl+C to stop)")
    webbrowser.open(f"http://{HOST_NAME}:{PORT}")         # open the browser
    HTTPServer(("127.0.0.1", PORT), Handler).serve_forever()   # start server