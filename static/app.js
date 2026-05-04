// ── State ──
let state = {
    mode: 'login',       // 'login' | 'main'
    isRegister: false,
    token: null,
    user: null,
    conversations: [],
    currentConvId: null,
    isLoading: false,
};

// ── DOM refs ──
const $ = id => document.getElementById(id);
const authPage = $('auth-page');
const mainPage = $('main-page');
const authForm = $('auth-form');
const authUsername = $('auth-username');
const authPassword = $('auth-password');
const authSubmit = $('auth-submit');
const authToggleLink = $('auth-toggle-link');
const authToggleText = $('auth-toggle-text');
const authAlert = $('auth-alert');
const sidebarUsername = $('sidebar-username');
const conversationList = $('conversation-list');
const chatTitle = $('chat-title');
const messagesContainer = $('messages-container');
const emptyState = $('empty-state');
const questionInput = $('question-input');
const sendBtn = $('send-btn');
const newConvBtn = $('new-conv-btn');
const kbManageBtn = $('kb-manage-btn');
const logoutBtn = $('logout-btn');
const uploadZone = $('upload-zone');
const fileInput = $('file-input');
const uploadStatus = $('upload-status');
const rebuildKbBtn = $('rebuild-kb-btn');
const rebuildStatus = $('rebuild-status');
const kbChunkCount = $('kb-chunk-count');

let kbModal = null;

// ── API Client ──
const api = {
    async request(method, path, body) {
        const headers = { 'Content-Type': 'application/json' };
        if (state.token) headers['Authorization'] = `Bearer ${state.token}`;
        const opts = { method, headers };
        if (body) opts.body = JSON.stringify(body);
        try {
            const res = await fetch(path, opts);
            if (res.status === 401) { logout(); throw new Error('登录已过期'); }
            const data = await res.json();
            if (!res.ok) throw new Error(data.detail || '请求失败');
            return data;
        } catch (e) {
            if (e.message !== '登录已过期') throw e;
            return null;
        }
    },
    get(path) { return this.request('GET', path); },
    post(path, body) { return this.request('POST', path, body); },
    del(path) { return this.request('DELETE', path); },

    async upload(file) {
        const form = new FormData();
        form.append('file', file);
        const res = await fetch('/api/kb/upload', {
            method: 'POST',
            headers: { 'Authorization': `Bearer ${state.token}` },
            body: form,
        });
        if (!res.ok) {
            const err = await res.json();
            throw new Error(err.detail || '上传失败');
        }
        return res.json();
    }
};

// ── Auth ──
function checkAuth() {
    const token = localStorage.getItem('mem_qa_token');
    const user = localStorage.getItem('mem_qa_user');
    if (token && user) {
        state.token = token;
        state.user = JSON.parse(user);
        showMain();
        return true;
    }
    showLogin();
    return false;
}

function resetChatArea() {
    messagesContainer.innerHTML = '';
    chatTitle.innerHTML = '<i class="far fa-comment-dots me-2"></i>选择或新建对话';
    state.currentConvId = null;
    state.conversations = [];
    showEmpty(true);
}

function showLogin() {
    state.mode = 'login';
    resetChatArea();
    authPage.style.display = 'flex';
    mainPage.style.display = 'none';
}

function showMain() {
    state.mode = 'main';
    state.currentConvId = null;
    messagesContainer.innerHTML = '';
    showEmpty(true);
    chatTitle.innerHTML = '<i class="far fa-comment-dots me-2"></i>选择或新建对话';
    authPage.style.display = 'none';
    mainPage.style.display = 'flex';
    sidebarUsername.textContent = state.user.username;
    loadConversations();
}

function login() {
    const username = authUsername.value.trim();
    const password = authPassword.value.trim();
    if (!username || !password) { showAuthError('请填写用户名和密码'); return; }

    api.post('/api/auth/login', { username, password })
        .then(data => {
            state.token = data.access_token;
            state.user = { id: data.id, username: data.username };
            localStorage.setItem('mem_qa_token', data.access_token);
            localStorage.setItem('mem_qa_user', JSON.stringify(state.user));
            showMain();
        })
        .catch(err => showAuthError(err.message));
}

function register() {
    const username = authUsername.value.trim();
    const password = authPassword.value.trim();
    if (!username || !password) { showAuthError('请填写用户名和密码'); return; }
    if (password.length < 4) { showAuthError('密码至少4位'); return; }

    api.post('/api/auth/register', { username, password })
        .then(data => {
            state.token = data.access_token;
            state.user = { id: data.id, username: data.username };
            localStorage.setItem('mem_qa_token', data.access_token);
            localStorage.setItem('mem_qa_user', JSON.stringify(state.user));
            showMain();
        })
        .catch(err => showAuthError(err.message));
}

function logout() {
    state.token = null;
    state.user = null;
    state.currentConvId = null;
    state.conversations = [];
    localStorage.removeItem('mem_qa_token');
    localStorage.removeItem('mem_qa_user');
    showLogin();
}

function showAuthError(msg) {
    authAlert.textContent = msg;
    authAlert.style.display = 'block';
    setTimeout(() => authAlert.style.display = 'none', 4000);
}

// ── Conversations ──
function loadConversations() {
    api.get('/api/conversations')
        .then(list => {
            state.conversations = list || [];
            renderConversations();
        })
        .catch(err => console.error('加载会话失败:', err));
}

function renderConversations() {
    conversationList.innerHTML = '';
    if (state.conversations.length === 0) {
        conversationList.innerHTML = '<div style="text-align:center;padding:24px;color:#727386;font-size:13px;">暂无对话</div>';
        return;
    }
    state.conversations.forEach(conv => {
        const div = document.createElement('div');
        div.className = `conv-item ${conv.id === state.currentConvId ? 'active' : ''}`;
        div.innerHTML = `
            <span class="conv-title">${conv.title || '新对话'}</span>
            <span class="conv-time">${conv.message_count || 0}条</span>
            <span class="conv-del" data-id="${conv.id}"><i class="fas fa-trash-alt"></i></span>
        `;
        div.addEventListener('click', (e) => {
            if (e.target.closest('.conv-del')) return;
            selectConversation(conv.id);
        });
        div.querySelector('.conv-del').addEventListener('click', (e) => {
            e.stopPropagation();
            deleteConversation(conv.id);
        });
        conversationList.appendChild(div);
    });
}

function selectConversation(convId) {
    if (state.isLoading) return;
    state.currentConvId = convId;
    renderConversations();

    const conv = state.conversations.find(c => c.id === convId);
    chatTitle.innerHTML = `<i class="far fa-comment-dots me-2"></i>${conv ? conv.title : '对话'}`;

    showEmpty(false);
    messagesContainer.innerHTML = '<div style="text-align:center;padding:24px;color:#999;"><i class="fas fa-spinner fa-spin me-2"></i>加载中...</div>';

    api.get(`/api/conversations/${convId}/messages`)
        .then(msgs => {
            messagesContainer.innerHTML = '';
            if (!msgs || msgs.length === 0) {
                showEmpty(true);
                return;
            }
            msgs.forEach(m => appendMessage(m.role, m.content, m.sources));
            scrollToBottom();
        })
        .catch(err => {
            messagesContainer.innerHTML = `<div style="text-align:center;padding:24px;color:#f44336;">加载失败: ${err.message}</div>`;
        });
}

function createConversation(title) {
    api.post('/api/conversations', { title: title || '新对话' })
        .then(conv => {
            loadConversations();
            selectConversation(conv.id);
        })
        .catch(err => console.error('创建会话失败:', err));
}

function deleteConversation(convId) {
    api.del(`/api/conversations/${convId}`)
        .then(() => {
            if (state.currentConvId === convId) {
                state.currentConvId = null;
                chatTitle.innerHTML = '<i class="far fa-comment-dots me-2"></i>选择或新建对话';
                messagesContainer.innerHTML = '';
                showEmpty(true);
            }
            loadConversations();
        })
        .catch(err => console.error('删除会话失败:', err));
}

// ── Messages ──
function appendMessage(role, content, sources) {
    const div = document.createElement('div');
    div.className = `message ${role === 'user' ? 'user-msg' : 'assistant-msg'}`;

    let sourcesHtml = '';
    if (sources && sources.length > 0) {
        sourcesHtml = '<div class="msg-sources"><details><summary>📎 查看来源 (' + sources.length + ')</summary>';
        sources.forEach((s, i) => {
            const scoreText = s.score ? ` (相关度: ${(s.score * 100).toFixed(0)}%)` : '';
            sourcesHtml += `<div class="source-item"><span class="source-label">[${i + 1}] ${s.source}</span>${scoreText}<br>${s.content}</div>`;
        });
        sourcesHtml += '</details></div>';
    }

    div.innerHTML = `<div class="bubble">${escapeHtml(content)}${sourcesHtml}</div>`;
    messagesContainer.appendChild(div);
    scrollToBottom();
}

function appendTyping() {
    const div = document.createElement('div');
    div.className = 'message assistant-msg';
    div.id = 'typing-indicator';
    div.innerHTML = '<div class="bubble"><div class="typing-indicator"><span></span><span></span><span></span></div></div>';
    messagesContainer.appendChild(div);
    scrollToBottom();
}

function removeTyping() {
    const el = $('typing-indicator');
    if (el) el.remove();
}

function scrollToBottom() {
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

function showEmpty(show) {
    emptyState.style.display = show ? 'block' : 'none';
}

// ── Ask ──
function sendMessage() {
    const question = questionInput.value.trim();
    if (!question || state.isLoading) return;
    if (!state.currentConvId) {
        createConversation(question.slice(0, 30) + (question.length > 30 ? '...' : ''));
        // will be handled after creation
        return;
    }

    state.isLoading = true;
    sendBtn.disabled = true;
    questionInput.value = '';
    questionInput.style.height = 'auto';

    showEmpty(false);
    appendMessage('user', question);
    appendTyping();

    api.post('/api/ask', { question, conversation_id: state.currentConvId })
        .then(result => {
            removeTyping();
            appendMessage('assistant', result.answer, result.sources);
            loadConversations(); // refresh title/message count
        })
        .catch(err => {
            removeTyping();
            appendMessage('assistant', '❌ 抱歉，回答时出现错误: ' + err.message);
        })
        .finally(() => {
            state.isLoading = false;
            sendBtn.disabled = false;
            questionInput.focus();
        });
}

// ── KB Management ──
function loadKbStats() {
    api.get('/api/kb/stats')
        .then(stats => {
            kbChunkCount.textContent = stats.chunk_count || 0;
        })
        .catch(() => { kbChunkCount.textContent = '?'; });
}

function uploadFile(file) {
    uploadStatus.innerHTML = '<span class="text-info"><i class="fas fa-spinner fa-spin me-1"></i>正在处理...</span>';
    api.upload(file)
        .then(result => {
            uploadStatus.innerHTML = `<span class="text-success"><i class="fas fa-check-circle me-1"></i>${result.filename} 处理成功，共 ${result.chunks} 个片段</span>`;
            loadKbStats();
        })
        .catch(err => {
            uploadStatus.innerHTML = `<span class="text-danger"><i class="fas fa-times-circle me-1"></i>${err.message}</span>`;
        });
}

function rebuildKb() {
    rebuildStatus.innerHTML = '<span class="text-info"><i class="fas fa-spinner fa-spin me-1"></i>正在重建知识库...</span>';
    rebuildKbBtn.disabled = true;
    api.post('/api/kb/build')
        .then(result => {
            rebuildStatus.innerHTML = `<span class="text-success"><i class="fas fa-check-circle me-1"></i>重建成功，共 ${result.document_count} 个片段</span>`;
            loadKbStats();
        })
        .catch(err => {
            rebuildStatus.innerHTML = `<span class="text-danger"><i class="fas fa-times-circle me-1"></i>${err.message}</span>`;
        })
        .finally(() => { rebuildKbBtn.disabled = false; });
}

// ── Utils ──
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML.replace(/\n/g, '<br>');
}

// ── Event Listeners ──

// Auth toggle
authToggleLink.addEventListener('click', () => {
    state.isRegister = !state.isRegister;
    authSubmit.textContent = state.isRegister ? '注 册' : '登 录';
    authToggleText.textContent = state.isRegister ? '已有账号？' : '还没有账号？';
    authToggleLink.textContent = state.isRegister ? '立即登录' : '立即注册';
    authAlert.style.display = 'none';
});

// Auth form submit
authForm.addEventListener('submit', (e) => {
    e.preventDefault();
    state.isRegister ? register() : login();
});

// Send message
sendBtn.addEventListener('click', sendMessage);

// Enter to send, Shift+Enter for newline
questionInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
    }
});

// Auto-resize textarea
questionInput.addEventListener('input', () => {
    questionInput.style.height = 'auto';
    questionInput.style.height = Math.min(questionInput.scrollHeight, 120) + 'px';
});

// New conversation
newConvBtn.addEventListener('click', () => {
    createConversation();
});

// KB manage
kbManageBtn.addEventListener('click', () => {
    if (!kbModal) kbModal = new bootstrap.Modal($('kb-modal'));
    loadKbStats();
    uploadStatus.innerHTML = '';
    rebuildStatus.innerHTML = '';
    kbModal.show();
});

// Upload zone
uploadZone.addEventListener('click', () => fileInput.click());
fileInput.addEventListener('change', () => {
    Array.from(fileInput.files).forEach(f => uploadFile(f));
    fileInput.value = '';
});
uploadZone.addEventListener('dragover', (e) => { e.preventDefault(); uploadZone.style.borderColor = '#1a73e8'; });
uploadZone.addEventListener('dragleave', () => { uploadZone.style.borderColor = '#d0d5dd'; });
uploadZone.addEventListener('drop', (e) => {
    e.preventDefault();
    uploadZone.style.borderColor = '#d0d5dd';
    Array.from(e.dataTransfer.files).forEach(f => uploadFile(f));
});

// Rebuild KB
rebuildKbBtn.addEventListener('click', rebuildKb);

// Logout
logoutBtn.addEventListener('click', logout);

// ── Init ──
checkAuth();
