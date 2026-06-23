const textInput = document.getElementById('textInput');
const sendBtn = document.getElementById('sendBtn');
const micBtn = document.getElementById('micBtn');
const chatArea = document.getElementById('chatArea');
const urlStatus = document.getElementById("urlStatus");

textInput.addEventListener('input', () => {
  sendBtn.classList.toggle('hidden', textInput.value.trim() === '');
});

sendBtn.addEventListener('click', sendMessage);
textInput.addEventListener('keydown', e => {
  if (e.key === 'Enter') sendMessage();
});

function sendMessage() {
  const message = textInput.value.trim();
  if (!message) return;
  addMessage(message, 'user');
  textInput.value = '';
  sendBtn.classList.add('hidden');

  const botTyping = document.createElement('div');
  botTyping.className = 'bot-msg';
  botTyping.innerHTML = '<span class="typing-indicator">...</span>';
  chatArea.appendChild(botTyping);
  chatArea.scrollTop = chatArea.scrollHeight;

  fetch('/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message })
  })
    .then(res => res.json())
    .then(data => {
      chatArea.removeChild(botTyping);
      addBotMessage(data.reply);
    });
}

micBtn.addEventListener('click', () => {
  if (!('webkitSpeechRecognition' in window)) {
    alert("Voice recognition not supported");
    return;
  }
  const recognition = new webkitSpeechRecognition();
  recognition.lang = 'en-US';
  recognition.interimResults = false;
  recognition.maxAlternatives = 1;
  recognition.start();
  recognition.onresult = event => {
    textInput.value = event.results[0][0].transcript;
    sendBtn.classList.remove('hidden');
  };
  recognition.onerror = event => alert('Error: ' + event.error);
});

function sendURL() {
  const url = document.getElementById("urlInput").value;
  urlStatus.innerText = "⏳ Please wait, scraping...";

  fetch('/scrape', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url })
  })
    .then(res => res.json())
    .then(data => {
      urlStatus.innerText = "✅ Scraping completed!";
      addBotMessage(data.message);
    });
}

function addMessage(text, type) {
  const div = document.createElement('div');
  div.className = type + '-msg';
  div.textContent = text;
  chatArea.appendChild(div);
  chatArea.scrollTop = chatArea.scrollHeight;
}

function addBotMessage(text) {
  const container = document.createElement('div');
  container.className = 'bot-msg';
  container.innerHTML = text;

  const actions = document.createElement('div');
  actions.className = 'msg-actions';

  const copy = document.createElement('img');
  copy.src = copyIcon;
  copy.onclick = () => {
    navigator.clipboard.writeText(container.textContent);
    copy.src = tickIcon;
    setTimeout(() => copy.src = copyIcon, 1000);
  };

  const translate = document.createElement('img');
  translate.src = translateIcon;
  translate.classList.add('translate-btn');

  const langMenu = document.createElement('div');
  langMenu.className = 'lang-menu';

  const languages = [
    { lang: 'en', icon: 'eng.png' },
    { lang: 'hi', icon: 'hi.png' },
    { lang: 'ta', icon: 'ta.png' },
    { lang: 'te', icon: 'te.png' }
  ];

  languages.forEach(({ lang, icon }) => {
    const opt = document.createElement('img');
    opt.src = `/static/icons/${icon}`;
    opt.alt = lang;
    opt.className = 'lang-icon';
    opt.onclick = () => {
      fetch('/translate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: container.textContent, target_lang: lang })
      })
      .then(res => res.json())
      .then(data => {
        container.innerHTML = data.translated
        .replace(/\n/g, "<br>")
        .replace(/•/g, "🔹")
        .replace(/^- /gm, "🔸 ")
        .trim();

        container.appendChild(actions);
        container.classList.add("fade-translate");

        translate.src = `/static/icons/${icon}`;
        langMenu.remove();
      });
    };
    langMenu.appendChild(opt);
  });

  // Toggle the language menu on click
  translate.onclick = () => {
    if (actions.querySelector('.lang-menu')) {
      langMenu.remove();
    } else {
      actions.appendChild(langMenu);
    }
  };

  actions.appendChild(copy);
  actions.appendChild(translate);
  container.appendChild(actions);
  chatArea.appendChild(container);
  chatArea.scrollTop = chatArea.scrollHeight;
}