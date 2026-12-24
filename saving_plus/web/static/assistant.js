(function () {
  var box = document.getElementById("chat");
  if (!box) return;
  var log = document.getElementById("chat-log"), form = document.getElementById("chat-form");
  var input = document.getElementById("chat-input"), sendBtn = document.getElementById("chat-send");
  var left = document.getElementById("chat-left");
  var csrf = box.getAttribute("data-csrf"), history = [], busy = false;

  function bubble(text, who) {
    var el = document.createElement("div");
    el.className = "bubble " + who;
    el.textContent = text;
    log.appendChild(el);
    scroll();
    return el;
  }
  function scroll() { log.scrollTop = log.scrollHeight; window.scrollTo(0, document.body.scrollHeight); }

  function post(url, body) {
    return fetch(url, {
      method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
      body: JSON.stringify(body || {})
    }).then(function (r) { return r.json().then(function (j) { j.status = r.status; return j; }); });
  }

  function changesCard(changes, canUndo) {
    if (!changes || !changes.length) return;
    var card = document.createElement("div");
    card.className = "changes";
    var title = document.createElement("b");
    title.textContent = "Changes made";
    card.appendChild(title);
    changes.forEach(function (c) {
      var row = document.createElement(c.url ? "a" : "div");
      row.className = "change " + c.op;
      if (c.url) row.href = c.url;
      row.textContent = (c.op === "added" ? "＋ " : c.op === "updated" ? "✎ " : c.op === "deleted" ? "✕ " : "• ") + c.text;
      card.appendChild(row);
    });
    if (canUndo) {
      var undo = document.createElement("button");
      undo.type = "button"; undo.className = "btn small-btn"; undo.textContent = "Undo these changes";
      undo.onclick = function () {
        undo.disabled = true;
        post(box.getAttribute("data-undo")).then(function (j) {
          if (j.error) { bubble(j.error, "bot err"); return; }
          card.classList.add("undone"); undo.remove();
          bubble("Undone.", "bot");
        });
      };
      card.appendChild(undo);
    }
    log.appendChild(card);
    scroll();
  }

  function pendingCard(p) {
    var card = document.createElement("div");
    card.className = "changes danger";
    var t = document.createElement("b");
    t.textContent = "Delete " + p.ids.length + " record" + (p.ids.length > 1 ? "s" : "") + "?";
    card.appendChild(t);
    p.lines.forEach(function (l) { var d = document.createElement("div"); d.className = "change deleted"; d.textContent = l; card.appendChild(d); });
    var yes = document.createElement("button"); yes.type = "button"; yes.className = "btn danger-btn"; yes.textContent = "Confirm delete";
    var no = document.createElement("button"); no.type = "button"; no.className = "btn small-btn"; no.textContent = "Cancel";
    yes.onclick = function () {
      yes.disabled = no.disabled = true;
      post(box.getAttribute("data-confirm")).then(function (j) {
        card.remove();
        if (j.error) { bubble(j.error, "bot err"); return; }
        changesCard(j.changes, true);
      });
    };
    no.onclick = function () { post(box.getAttribute("data-cancel")); card.remove(); bubble("Okay, nothing was deleted.", "bot"); };
    card.appendChild(yes); card.appendChild(no);
    log.appendChild(card);
    scroll();
  }

  function send(text) {
    if (busy || !text) return;
    busy = true; sendBtn.disabled = true;
    log.querySelectorAll(".chips").forEach(function (c) { c.remove(); });
    log.querySelectorAll(".changes .small-btn").forEach(function (b) { if (b.textContent.indexOf("Undo") === 0) b.remove(); });
    bubble(text, "me");
    var wait = bubble("Thinking…", "bot wait");
    post(box.getAttribute("data-send"), { message: text, history: history }).then(function (j) {
      wait.remove();
      if (j.error) {
        bubble(j.error, "bot err");
        changesCard(j.changes, !!(j.changes && j.changes.length));
        return;
      }
      history.push({ role: "user", text: text }, { role: "assistant", text: j.reply });
      history = history.slice(-10);
      bubble(j.reply, "bot");
      changesCard(j.changes, true);
      if (j.pending) pendingCard(j.pending);
      if (typeof j.left === "number") left.textContent = left.textContent.replace(/^\d+/, j.left);
    }).catch(function () {
      wait.remove(); bubble("Could not reach the server. Check your connection.", "bot err");
    }).then(function () { busy = false; sendBtn.disabled = false; input.focus(); });
  }

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    var t = input.value.trim(); input.value = ""; send(t);
  });
  log.addEventListener("click", function (e) {
    var chip = e.target.closest && e.target.closest(".chip");
    if (chip) send(chip.getAttribute("data-say"));
  });
})();
