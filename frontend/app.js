/* ── CONFIG ──────────────────────────────────────────────────────────────── */
const API = 'http://localhost:8000';

/* ── STATE ───────────────────────────────────────────────────────────────── */
let chatHistory = [];   // [{role, content}]
let isLoading   = false;

/* ── PAGE NAVIGATION ─────────────────────────────────────────────────────── */
function showPage(name) {
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
  document.getElementById('page-' + name).classList.add('active');
  document.getElementById('nav-'  + name).classList.add('active');
}

/* ── STATUS BAR ──────────────────────────────────────────────────────────── */
async function refreshStatus() {
  const dot  = document.querySelector('.status-dot');
  const text = document.getElementById('status-text');
  const chip = document.getElementById('model-chip');
  const hint = document.getElementById('hint-model');

  try {
    const res  = await fetch(`${API}/api/config`);
    const data = await res.json();

    if (data.configured) {
      dot.className  = 'status-dot online';
      text.textContent = 'Connected';
      const label = data.model;
      chip.textContent = label;
      hint.textContent = label;
    } else {
      dot.className  = 'status-dot offline';
      text.textContent = 'Not configured';
      chip.textContent = 'No model set';
      hint.textContent = 'not configured';
    }
  } catch {
    dot.className  = 'status-dot offline';
    text.textContent = 'Backend offline';
    chip.textContent = '—';
    hint.textContent = 'backend offline';
  }
}

/* ── SETTINGS — load ─────────────────────────────────────────────────────── */
async function loadConfig() {
  try {
    const res  = await fetch(`${API}/api/config`);
    const data = await res.json();

    document.getElementById('key-preview').innerHTML =
      `Current: <em>${data.api_key_preview || 'not set'}</em>`;
    document.getElementById('model-input').value    = data.model    === 'Not set' ? '' : (data.model    || '');
    document.getElementById('fallback-input').value = data.fallback_model || '';
    document.getElementById('system-prompt-input').value = data.system_prompt || '';
  } catch {
    // backend not ready yet — ignore
  }
}

/* ── SETTINGS — save ─────────────────────────────────────────────────────── */
async function saveConfig() {
  const btn    = document.getElementById('save-btn');
  const apiKey = document.getElementById('api-key-input').value.trim();
  const model  = document.getElementById('model-input').value.trim();
  const fb     = document.getElementById('fallback-input').value.trim();
  const sys    = document.getElementById('system-prompt-input').value.trim();

  if (!apiKey) { showToast('API key cannot be empty.', 'error'); return; }
  if (!model)  { showToast('Model ID cannot be empty.', 'error'); return; }

  btn.disabled = true;
  btn.textContent = 'Saving…';

  try {
    const res = await fetch(`${API}/api/config`, {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify({ api_key: apiKey, model, fallback_model: fb, system_prompt: sys }),
    });

    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'Save failed');

    document.getElementById('api-key-input').value = '';
    document.getElementById('key-preview').innerHTML =
      `Current: <em>saved (hidden)</em>`;
    showToast('✓ Settings saved successfully!', 'success');
    await refreshStatus();
  } catch (err) {
    showToast('Error: ' + err.message, 'error');
  } finally {
    btn.disabled = false;
    btn.innerHTML = `
      <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"></path><polyline points="17 21 17 13 7 13 7 21"></polyline><polyline points="7 3 7 8 15 8"></polyline></svg>
      Save Settings`;
  }
}

/* ── SETTINGS — helpers ──────────────────────────────────────────────────── */
function setModel(id) {
  document.getElementById('model-input').value = id;
}

function toggleKeyVisibility() {
  const inp  = document.getElementById('api-key-input');
  inp.type   = inp.type === 'password' ? 'text' : 'password';
}

/* ── CHAT — send ─────────────────────────────────────────────────────────── */
async function sendMessage() {
  if (isLoading) return;
  const input = document.getElementById('chat-input');
  const text  = input.value.trim();
  if (!text) return;

  // Hide welcome
  const welcome = document.getElementById('welcome-state');
  if (welcome) welcome.remove();

  // Add user bubble
  appendBubble('user', text);
  chatHistory.push({ role: 'user', content: text });
  input.value = '';
  autoResize(input);

  // Typing indicator
  const typingId = appendTyping();
  isLoading = true;
  setInputDisabled(true);

  try {
    const res  = await fetch(`${API}/api/chat`, {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify({ message: text, history: chatHistory.slice(0, -1) }),
    });

    const data = await res.json();
    removeTyping(typingId);

    if (!res.ok) throw new Error(data.detail || 'Request failed');

    const reply = data.reply;
    appendBubble('assistant', reply, data.model, data.fallback_used);
    chatHistory.push({ role: 'assistant', content: reply });
  } catch (err) {
    removeTyping(typingId);
    appendBubble('assistant', '⚠ ' + err.message, null, false, true);
    chatHistory.pop(); // remove failed user message from history
  } finally {
    isLoading = false;
    setInputDisabled(false);
    document.getElementById('chat-input').focus();
  }
}

/* ── CHAT — load history ─────────────────────────────────────────────────── */
async function loadChatHistory() {
  try {
    const res = await fetch(`${API}/api/chats`);
    const data = await res.json();
    
    if (data.length > 0) {
      const welcome = document.getElementById('welcome-state');
      if (welcome) welcome.remove();
      
      data.forEach(msg => {
        appendBubble(msg.role, msg.content, msg.model, msg.fallback);
        chatHistory.push({ role: msg.role, content: msg.content });
      });
    }
  } catch (err) {
    console.error('Failed to load chat history:', err);
  }
}

/* ── CHAT — clear ────────────────────────────────────────────────────────── */
function clearChat() {
  chatHistory = [];
  const msgs = document.getElementById('chat-messages');
  msgs.innerHTML = `
    <div class="welcome-state" id="welcome-state">
      <div class="welcome-icon">✦</div>
      <h2>Chat cleared</h2>
      <p>Start a new conversation below.</p>
    </div>`;
}

/* ── DOM helpers ─────────────────────────────────────────────────────────── */
function appendBubble(role, text, model, fallbackUsed, isError) {
  const msgs = document.getElementById('chat-messages');

  const wrap = document.createElement('div');
  wrap.className = `message ${role}`;

  const avatar = document.createElement('div');
  avatar.className = 'avatar';
  avatar.textContent = role === 'user' ? '🧑' : '✦';

  const col = document.createElement('div');
  col.style.display = 'flex';
  col.style.flexDirection = 'column';
  col.style.gap = '4px';

  const bubble = document.createElement('div');
  bubble.className = 'bubble' + (isError ? ' error-bubble' : '');
  bubble.innerHTML = formatText(text);

  col.appendChild(bubble);

  if (role === 'assistant' && model && !isError) {
    const meta = document.createElement('div');
    meta.className = 'meta-tag';
    meta.textContent = model;
    col.appendChild(meta);
  }

  if (fallbackUsed) {
    const badge = document.createElement('div');
    badge.className = 'fallback-badge';
    badge.textContent = '⚡ fallback model used';
    col.appendChild(badge);
  }

  wrap.appendChild(avatar);
  wrap.appendChild(col);
  msgs.appendChild(wrap);
  msgs.scrollTop = msgs.scrollHeight;
}

function appendTyping() {
  const msgs = document.getElementById('chat-messages');
  const id   = 'typing-' + Date.now();

  const wrap = document.createElement('div');
  wrap.className = 'message assistant';
  wrap.id = id;

  const avatar = document.createElement('div');
  avatar.className = 'avatar';
  avatar.textContent = '✦';

  const bubble = document.createElement('div');
  bubble.className = 'bubble';
  bubble.innerHTML = `<div class="typing-dots"><span></span><span></span><span></span></div>`;

  wrap.appendChild(avatar);
  wrap.appendChild(bubble);
  msgs.appendChild(wrap);
  msgs.scrollTop = msgs.scrollHeight;
  return id;
}

function removeTyping(id) {
  const el = document.getElementById(id);
  if (el) el.remove();
}

function setInputDisabled(val) {
  document.getElementById('chat-input').disabled = val;
  document.getElementById('send-btn').disabled   = val;
}

/* ── Text formatting (basic markdown) ───────────────────────────────────── */
function formatText(raw) {
  // Escape HTML
  let text = raw
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');

  // Fenced code blocks ```lang\n...\n```
  text = text.replace(/```(\w*)\n([\s\S]*?)```/g, (_, lang, code) =>
    `<pre><code class="lang-${lang}">${code.trimEnd()}</code></pre>`);

  // Inline code
  text = text.replace(/`([^`\n]+)`/g, '<code>$1</code>');

  // Bold
  text = text.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');

  // Italic
  text = text.replace(/\*(.+?)\*/g, '<em>$1</em>');

  // Newlines → <br> (outside code blocks, but good enough for chat)
  text = text.replace(/\n/g, '<br>');

  return text;
}

/* ── Input UX ────────────────────────────────────────────────────────────── */
function handleKey(e) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    sendMessage();
  }
}

function autoResize(el) {
  el.style.height = 'auto';
  el.style.height = Math.min(el.scrollHeight, 180) + 'px';
}

/* ── Toast ───────────────────────────────────────────────────────────────── */
let toastTimer = null;
function showToast(msg, type = 'success') {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.className   = `toast ${type} show`;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { t.classList.remove('show'); }, 3000);
}

/* ── INIT ────────────────────────────────────────────────────────────────── */
document.addEventListener('DOMContentLoaded', () => {
  refreshStatus();
  loadConfig();
  loadChatHistory();
  setInterval(refreshStatus, 15000); // poll every 15s
});
