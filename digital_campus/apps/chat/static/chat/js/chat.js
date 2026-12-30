// Live chat for one room. The page sets window.CHAT.
(function () {
  const { roomId, userName, uploadUrl, csrfToken, defaultAvatar } = window.CHAT;
  const scheme = location.protocol === 'https:' ? 'wss' : 'ws';

  const messages = document.getElementById('messages-container');
  const input = document.getElementById('msg-input');
  const status = document.getElementById('chat-status');
  const typing = document.getElementById('typing-indicator');
  const typingUser = document.getElementById('typing-user');
  const fileInput = document.getElementById('file-input');

  const scrollBottom = () => { messages.scrollTop = messages.scrollHeight; };
  const showStatus = text => {
    status.textContent = text;
    status.style.display = text ? 'block' : 'none';
  };

  // Everything users write is set as text, so a message can't inject HTML
  const make = (tag, className, text) => {
    const el = document.createElement(tag);
    if (className) el.className = className;
    if (text) el.textContent = text;
    return el;
  };

  function renderMessage(data) {
    const row = make('div', 'media mb-3');
    const avatar = make('img', 'mr-3 rounded-circle');
    Object.assign(avatar, { src: data.profile_pic_url || defaultAvatar, width: 40, height: 40, alt: '' });

    const body = make('div', 'media-body');
    const heading = make('h6', 'mt-0 mb-1', data.username + ' ');
    heading.append(make('small', 'text-muted', new Date(data.timestamp).toLocaleString()));
    body.append(heading);
    if (data.message) body.append(make('p', 'mb-1 chat-text', data.message));

    (data.attachments || []).forEach(file => {
      const link = make('a', 'chat-file', file.image ? '' : file.name);
      Object.assign(link, { href: file.url, target: '_blank', rel: 'noopener' });
      if (file.image) {
        const image = make('img', 'img-fluid mb-1');
        Object.assign(image, { src: file.image, alt: file.name, onload: scrollBottom });
        image.style.maxWidth = '200px';
        link.append(image);
      }
      body.append(link);
    });

    row.append(avatar, body);
    messages.append(row);
    scrollBottom();
  }

  /* ---------- Connection ---------- */
  let socket;
  let retries = 0;
  let typingTimeout;

  function connect() {
    socket = new WebSocket(`${scheme}://${location.host}/ws/chat/${roomId}/`);

    socket.onopen = () => {
      // Reload after a dropped connection, to pick up anything missed
      if (retries && !input.value) return location.reload();
      retries = 0;
      showStatus('');
    };

    socket.onmessage = e => {
      const data = JSON.parse(e.data);
      if (data.type !== 'typing') {
        typing.style.display = 'none';
        return renderMessage(data);
      }
      if (data.user === userName) return;
      typingUser.textContent = data.user;
      typing.style.display = 'block';
      clearTimeout(typingTimeout);
      typingTimeout = setTimeout(() => { typing.style.display = 'none'; }, 1500);
    };

    socket.onclose = () => {
      retries += 1;
      showStatus('Connection lost. Reconnecting…');
      setTimeout(connect, Math.min(1000 * 2 ** retries, 30000));
    };
  }

  const send = data => {
    if (socket.readyState !== WebSocket.OPEN) return false;
    socket.send(JSON.stringify(data));
    return true;
  };

  /* ---------- Composer ---------- */
  document.getElementById('composer').addEventListener('submit', e => {
    e.preventDefault();
    const message = input.value.trim();
    if (message && send({ message })) input.value = '';  // keep the text if it couldn't be sent
  });

  let lastTyping = 0;
  input.addEventListener('input', () => {
    if (Date.now() - lastTyping > 1000 && send({ type: 'typing' })) lastTyping = Date.now();
  });

  fileInput.addEventListener('change', async () => {
    const file = fileInput.files[0];
    if (!file) return;
    const form = new FormData();
    form.append('file', file);
    fileInput.value = '';
    try {
      const response = await fetch(uploadUrl, { method: 'POST', headers: { 'X-CSRFToken': csrfToken }, body: form });
      if (!response.ok) throw new Error(response.status);
      showStatus('');
    } catch (error) {
      showStatus("That file couldn't be sent. Please try again.");
    }
  });

  // Dates in the page's own messages, in the reader's time zone
  messages.querySelectorAll('time').forEach(t => { t.textContent = new Date(t.dateTime).toLocaleString(); });
  scrollBottom();
  connect();
})();
