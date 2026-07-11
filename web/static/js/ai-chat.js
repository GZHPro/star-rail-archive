(function(){
    'use strict';

    /* ====================================================================
       AI Chat — ChatGPT 风格前端（IIFE，所有公共方法挂载到 window.AIChat）
       依赖：浏览器原生 fetch / ReadableStream / localStorage
       后端契约：
         POST /api/ai/ask_stream  (SSE: event: thinking|tool_call|tool_result|delta|done|error)
         POST /api/ai/config      (JSON: {provider, api_key, model, base_url, temperature})
         GET  /api/ai/test        (JSON: {ok, error?})
         GET  /api/ai/suggestions (JSON: {suggestions:[{icon,category,color,q}]})
       ==================================================================== */

    var STORAGE_KEY = 'hsr_ai_chats_v1';
    var MAX_CHATS = 50;
    var PRESETS = {
        openai:   {name:'OpenAI',       base_url:'https://api.openai.com/v1',       models:['gpt-4o','gpt-4o-mini','gpt-4-turbo','gpt-3.5-turbo'], docs:'https://platform.openai.com/api-keys'},
        zhipu:    {name:'智谱 GLM',      base_url:'https://open.bigmodel.cn/api/paas/v4', models:['glm-4-plus','glm-4','glm-4-flash','glm-4-air'], docs:'https://open.bigmodel.cn/usercenter/apikeys'},
        deepseek: {name:'DeepSeek',     base_url:'https://api.deepseek.com/v1',     models:['deepseek-chat','deepseek-reasoner'], docs:'https://platform.deepseek.com/api-keys'},
        moonshot: {name:'Moonshot Kimi', base_url:'https://api.moonshot.cn/v1',      models:['moonshot-v1-8k','moonshot-v1-32k','moonshot-v1-128k'], docs:'https://platform.moonshot.cn/console/api-keys'},
        custom:   {name:'自定义端点',    base_url:'', models:[], docs:''}
    };

    // ----- state -----
    var state = {
        chats: [],              // [{id, title, messages:[{role,content,tools,ts}], ts}]
        currentId: null,
        streaming: false,
        abortCtl: null,
        pendingAssistantEl: null,
        pendingAssistantText: '',
        pendingTools: []
    };

    // ----- tiny DOM helpers -----
    function $(id){ return document.getElementById(id); }
    function el(tag, cls, html){
        var e = document.createElement(tag);
        if(cls) e.className = cls;
        if(html != null) e.innerHTML = html;
        return e;
    }
    function esc(s){
        s = (s==null?'':String(s));
        return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');
    }
    function fmtTime(ts){
        var d = new Date(ts), now = new Date();
        var sameDay = d.toDateString() === now.toDateString();
        function pad(n){ return n<10?'0'+n:''+n; }
        if(sameDay) return pad(d.getHours())+':'+pad(d.getMinutes());
        return (d.getMonth()+1)+'/'+d.getDate()+' '+pad(d.getHours())+':'+pad(d.getMinutes());
    }
    function uuid(){ return 'c'+Date.now().toString(36)+Math.random().toString(36).slice(2,7); }

    /* ====================================================================
       Markdown 渲染（轻量、安全：先 escape，再用占位符替换块级元素）
       支持: ### 标题 / **粗体** / *斜体* / `代码` / ```代码块``` /
             > 引用 / - * 列表 / 1. 列表 / [text](url) / | 表格 | / --- 分隔线
       ==================================================================== */
    function renderMarkdown(src){
        if(!src) return '';
        src = String(src).replace(/\r\n/g,'\n');

        // 1. 抽取代码块（用占位符），保护内部内容
        var codeBlocks = [];
        src = src.replace(/```(\w*)\n?([\s\S]*?)```/g, function(m, lang, code){
            var idx = codeBlocks.length;
            codeBlocks.push('<pre><code class="lang-'+esc(lang||'')+'">'+esc(code.replace(/\n$/,''))+'</code></pre>');
            return '\u0000CB'+idx+'\u0000';
        });

        // 2. 转义剩余内容
        src = esc(src);

        // 3. 表格（必须含 | 分隔行 + 分隔线行）
        src = src.replace(/(^\|.+\|\n\|[\s:|-]+\|.+\n(?:\|.+\|\n?)+)/gm, function(block){
            var lines = block.trim().split('\n');
            if(lines.length < 2) return block;
            var header = lines[0].split('|').slice(1,-1);
            var rows = lines.slice(2);
            var html = '<table><thead><tr>';
            header.forEach(function(h){ html += '<th>'+h.trim()+'</th>'; });
            html += '</tr></thead><tbody>';
            rows.forEach(function(r){
                var cells = r.split('|').slice(1,-1);
                if(cells.length){
                    html += '<tr>';
                    cells.forEach(function(c){ html += '<td>'+c.trim()+'</td>'; });
                    html += '</tr>';
                }
            });
            html += '</tbody></table>';
            return html;
        });

        // 4. 标题
        src = src.replace(/^######\s+(.+)$/gm, '<h4>$1</h4>')
                 .replace(/^#####\s+(.+)$/gm, '<h4>$1</h4>')
                 .replace(/^####\s+(.+)$/gm, '<h4>$1</h4>')
                 .replace(/^###\s+(.+)$/gm, '<h3>$1</h3>')
                 .replace(/^##\s+(.+)$/gm, '<h2>$1</h2>')
                 .replace(/^#\s+(.+)$/gm, '<h1>$1</h1>');

        // 5. 分隔线
        src = src.replace(/^(?:---|\*\*\*|___)\s*$/gm, '<hr>');

        // 6. 引用块（在结尾补 \n\n，避免吞掉段落分隔的空行）
        src = src.replace(/^(?:&gt;\s?.+\n?)+/gm, function(block){
            var lines = block.trim().split('\n').map(function(l){ return l.replace(/^&gt;\s?/, ''); });
            return '<blockquote>'+lines.join('<br>')+'</blockquote>\n\n';
        });

        // 7. 列表（先合并连续的列表项；结尾补 \n\n 以恢复段落分隔）
        // 无序列表
        src = src.replace(/(?:^[\s]*[-*+]\s+.+\n?)+/gm, function(block){
            var items = block.trim().split('\n').map(function(l){
                return '<li>'+l.replace(/^[\s]*[-*+]\s+/, '')+'</li>';
            });
            return '<ul>'+items.join('')+'</ul>\n\n';
        });
        // 有序列表
        src = src.replace(/(?:^[\s]*\d+\.\s+.+\n?)+/gm, function(block){
            var items = block.trim().split('\n').map(function(l){
                return '<li>'+l.replace(/^[\s]*\d+\.\s+/, '')+'</li>';
            });
            return '<ol>'+items.join('')+'</ol>\n\n';
        });

        // 8. 段落 + 换行：按双换行切分段落，跳过块级元素
        var blocks = src.split(/\n{2,}/);
        var out = [];
        for(var i=0;i<blocks.length;i++){
            var b = blocks[i].trim();
            if(!b) continue;
            if(/^\u0000CB\d+\u0000$/.test(b) || /^<(h\d|ul|ol|pre|blockquote|table|hr)/.test(b)){
                out.push(b);
            } else {
                // 单换行转 <br>
                out.push('<p>'+b.replace(/\n/g,'<br>')+'</p>');
            }
        }
        src = out.join('\n');

        // 9. 行内：链接 / 粗斜体 / 粗体 / 斜体 / 行内代码
        src = src.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
        src = src.replace(/\*\*\*([^\*]+)\*\*\*/g, '<strong><em>$1</em></strong>');
        src = src.replace(/\*\*([^\*]+)\*\*/g, '<strong>$1</strong>');
        src = src.replace(/(^|[^*])\*([^\*\n]+)\*/g, '$1<em>$2</em>');
        src = src.replace(/`([^`]+)`/g, '<code>$1</code>');

        // 10. 还原代码块
        src = src.replace(/\u0000CB(\d+)\u0000/g, function(m, idx){ return codeBlocks[+idx]; });

        return src;
    }

    /* ====================================================================
       Storage: chat history (localStorage, max 50)
       ==================================================================== */
    function loadChats(){
        try{
            var raw = localStorage.getItem(STORAGE_KEY);
            if(!raw){ state.chats = []; return; }
            var arr = JSON.parse(raw);
            if(!Array.isArray(arr)){ state.chats = []; return; }
            state.chats = arr.slice(0, MAX_CHATS);
        }catch(e){ state.chats = []; }
    }
    function saveChats(){
        try{
            state.chats = state.chats.slice(0, MAX_CHATS);
            localStorage.setItem(STORAGE_KEY, JSON.stringify(state.chats));
        }catch(e){}
    }
    function getChat(id){
        for(var i=0;i<state.chats.length;i++){ if(state.chats[i].id===id) return state.chats[i]; }
        return null;
    }
    function newChat(){
        var c = { id: uuid(), title: '新会话', messages: [], ts: Date.now() };
        state.chats.unshift(c);
        state.chats = state.chats.slice(0, MAX_CHATS);
        saveChats();
        state.currentId = c.id;
        renderHistory();
        renderMessages();
        return c;
    }
    function deleteChat(id){
        state.chats = state.chats.filter(function(c){ return c.id !== id; });
        saveChats();
        if(state.currentId === id){
            state.currentId = state.chats.length ? state.chats[0].id : null;
            renderMessages();
        }
        renderHistory();
    }
    function clearAllChats(){
        state.chats = [];
        state.currentId = null;
        saveChats();
        renderHistory();
        renderMessages();
    }
    function ensureChat(){
        if(!state.currentId || !getChat(state.currentId)){
            newChat();
        }
        return getChat(state.currentId);
    }
    function appendMessage(role, content, tools){
        var c = ensureChat();
        var msg = { role: role, content: content||'', tools: tools||[], ts: Date.now() };
        c.messages.push(msg);
        c.ts = Date.now();
        // 自动用首条用户消息作为标题
        if(role === 'user' && (c.title === '新会话' || !c.title)){
            c.title = content.slice(0, 24) + (content.length > 24 ? '…' : '');
        }
        saveChats();
        renderHistory();
        return msg;
    }

    /* ====================================================================
       Render: messages
       ==================================================================== */
    function renderMessages(){
        var box = $('ai-messages');
        var welcome = $('ai-welcome');
        var c = state.currentId ? getChat(state.currentId) : null;
        if(!c || c.messages.length === 0){
            box.hidden = true;
            welcome.classList.remove('hidden');
            box.innerHTML = '';
            return;
        }
        welcome.classList.add('hidden');
        box.hidden = false;
        box.innerHTML = '';
        for(var i=0;i<c.messages.length;i++){
            box.appendChild(buildMsgEl(c.messages[i], i));
        }
        scrollToBottom();
    }
    function buildMsgEl(msg, idx){
        var isUser = msg.role === 'user';
        var wrap = el('div', 'ai-msg');
        var row = el('div', 'ai-msg-row ' + (isUser ? 'user' : 'assistant'));
        var avatar = el('div', 'ai-msg-avatar', isUser ? '你' : '✦');
        var body = el('div', 'ai-msg-body');
        var role = el('div', 'ai-msg-role', isUser ? '你' : '星穹剧情助手');
        var bubble = el('div', 'ai-msg-bubble');

        if(isUser){
            bubble.textContent = msg.content;
        } else {
            // tool calls first
            if(msg.tools && msg.tools.length){
                for(var t=0;t<msg.tools.length;t++){
                    bubble.appendChild(buildToolCard(msg.tools[t], true));
                }
            }
            if(msg.content){
                var md = el('div', 'ai-md');
                md.innerHTML = renderMarkdown(msg.content);
                bubble.appendChild(md);
            } else if(!msg.tools || !msg.tools.length){
                bubble.innerHTML = '<span class="ai-thinking-label">（无内容）</span>';
            }
            if(msg.error){ bubble.classList.add('error'); }
        }
        body.appendChild(role);
        body.appendChild(bubble);

        // actions
        if(!isUser && msg.content && !msg.error){
            body.appendChild(buildActions(idx));
        }
        row.appendChild(avatar);
        row.appendChild(body);
        wrap.appendChild(row);
        return wrap;
    }
    function buildActions(idx){
        var acts = el('div', 'ai-msg-actions');
        acts.appendChild(actBtn('复制', '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>', function(){ copyMessage(idx); }));
        acts.appendChild(actBtn('重新生成', '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M23 4v6h-6"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>', function(){ regenerate(idx); }));
        acts.appendChild(actBtn('赞', '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 9V5a3 3 0 0 0-3-3l-4 9v11h11.28a2 2 0 0 0 2-1.7l1.38-9a2 2 0 0 0-2-2.3zM7 22H4a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2h3"/></svg>', 'like', function(){ toggleFeedback(idx, 'like', this); }));
        acts.appendChild(actBtn('踩', '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10 15v4a3 3 0 0 0 3 3l4-9V2H5.72a2 2 0 0 0-2 1.7l-1.38 9a2 2 0 0 0 2 2.3zm7-13h2.67A2.31 2.31 0 0 1 22 4v7a2.31 2.31 0 0 1-2.33 2H17"/></svg>', 'dislike', function(){ toggleFeedback(idx, 'dislike', this); }));
        return acts;
    }
    function actBtn(title, iconHtml, extraCls, handler){
        var b = el('button', 'ai-action-btn' + (extraCls ? ' ' + extraCls : ''), iconHtml);
        b.title = title;
        b.setAttribute('aria-label', title);
        b.onclick = handler;
        return b;
    }
    function copyMessage(idx){
        var c = getChat(state.currentId); if(!c) return;
        var msg = c.messages[idx]; if(!msg) return;
        var text = msg.content || '';
        if(navigator.clipboard && navigator.clipboard.writeText){
            navigator.clipboard.writeText(text).then(function(){ toast('已复制','ok'); }, function(){ fallbackCopy(text); });
        } else { fallbackCopy(text); }
    }
    function fallbackCopy(text){
        var ta = document.createElement('textarea');
        ta.value = text; ta.style.position='fixed'; ta.style.opacity='0';
        document.body.appendChild(ta); ta.select();
        try{ document.execCommand('copy'); toast('已复制','ok'); }catch(e){ toast('复制失败','err'); }
        document.body.removeChild(ta);
    }
    function regenerate(idx){
        var c = getChat(state.currentId); if(!c) return;
        // 找到上一条用户消息
        var userMsg = null, cutIdx = idx;
        for(var i=idx-1;i>=0;i--){
            if(c.messages[i].role === 'user'){ userMsg = c.messages[i]; cutIdx = i; break; }
        }
        if(!userMsg){ toast('没有可重新生成的提问','err'); return; }
        // 截断到该用户消息（不含）之后
        c.messages = c.messages.slice(0, cutIdx + 1);
        saveChats();
        renderMessages();
        sendToAI(userMsg.content, true);
    }
    function toggleFeedback(idx, type, btn){
        var c = getChat(state.currentId); if(!c) return;
        var msg = c.messages[idx]; if(!msg) return;
        msg.feedback = (msg.feedback === type) ? null : type;
        saveChats();
        // 更新视觉
        var acts = btn.parentNode;
        var likeBtn = acts.querySelector('.like');
        var dislikeBtn = acts.querySelector('.dislike');
        likeBtn.classList.toggle('liked', msg.feedback === 'like');
        dislikeBtn.classList.toggle('disliked', msg.feedback === 'dislike');
        toast(msg.feedback === 'like' ? '感谢反馈' : (msg.feedback === 'dislike' ? '已记录反馈' : '已取消'), 'info');
    }

    /* ===== Tool call card ===== */
    function buildToolCard(tool, done){
        var card = el('div', 'ai-tool-card ' + (done ? 'done' : 'running'));
        var head = el('div', 'ai-tool-head');
        head.appendChild(el('span', 'ai-tool-arrow', '▶'));
        head.appendChild(el('span', 'ai-tool-icon', '🔧'));
        head.appendChild(el('span', 'ai-tool-name', esc(tool.name || 'tool')));
        var status = el('span', 'ai-tool-status');
        if(done){
            status.innerHTML = '<span>✓ 完成</span>';
        } else {
            status.innerHTML = '<span class="mini-spin"></span><span>执行中…</span>';
        }
        head.appendChild(status);
        var body = el('div', 'ai-tool-body');
        body.appendChild(toolSection('参数', tool.args != null ? (typeof tool.args === 'string' ? tool.args : JSON.stringify(tool.args, null, 2)) : '{}'));
        if(done && tool.result != null){
            body.appendChild(toolSection('结果', String(tool.result).slice(0, 2000)));
        }
        head.onclick = function(){ card.classList.toggle('open'); };
        card.appendChild(head);
        card.appendChild(body);
        return card;
    }
    function toolSection(label, text){
        var s = el('div', 'ai-tool-section');
        s.appendChild(el('div', 'ai-tool-section-label', label));
        s.appendChild(el('div', label === '参数' ? 'ai-tool-args' : 'ai-tool-result', esc(text)));
        return s;
    }

    /* ====================================================================
       Render: history list
       ==================================================================== */
    function renderHistory(){
        var list = $('ai-history-list');
        if(!list) return;
        list.innerHTML = '';
        if(!state.chats.length){
            list.innerHTML = '<div class="ai-history-empty">尚无历史会话<br>开始一个新对话吧 ✦</div>';
            return;
        }
        for(var i=0;i<state.chats.length;i++){
            (function(c){
                var item = el('div', 'ai-history-item' + (c.id === state.currentId ? ' active' : ''));
                item.appendChild(el('div', 'ai-history-title', esc(c.title || '新会话')));
                var meta = el('div', 'ai-history-meta');
                meta.innerHTML = '<span>'+fmtTime(c.ts)+'</span><span>·</span><span>'+(c.messages||[]).length+' 条</span>';
                item.appendChild(meta);
                var del = el('button', 'ai-history-del', '✕');
                del.title = '删除';
                del.onclick = function(e){ e.stopPropagation(); deleteChat(c.id); };
                item.appendChild(del);
                item.onclick = function(){ state.currentId = c.id; renderHistory(); renderMessages(); toggleHistory(false); };
                list.appendChild(item);
            })(state.chats[i]);
        }
        var clearBtn = el('button', 'ai-history-clear', '🗑 清空全部历史');
        clearBtn.onclick = function(){
            if(confirm('确定清空所有历史会话？此操作不可撤销。')) clearAllChats();
        };
        list.appendChild(clearBtn);
    }

    /* ====================================================================
       Render: suggestion cards
       ==================================================================== */
    function loadSuggestions(){
        var box = $('ai-suggestions');
        box.innerHTML = '<div class="ai-suggest-card" style="text-align:center;color:var(--hsr-text-muted);padding:14px;">加载中...</div>';
        fetch('/api/ai/suggestions', {headers:{'Accept':'application/json'}})
            .then(function(r){ return r.json(); })
            .then(function(d){
                var items = (d && d.suggestions) || [];
                if(!items.length){
                    box.innerHTML = '<div class="ai-suggest-card" style="text-align:center;color:var(--hsr-text-muted);padding:14px;">暂无建议问题</div>';
                    return;
                }
                box.innerHTML = '';
                items.forEach(function(s, i){
                    var card = el('div', 'ai-suggest-card');
                    card.style.animationDelay = (i*0.04)+'s';
                    var icon = el('div', 'ai-suggest-icon', esc(s.icon || '✦'));
                    if(s.color){ icon.style.background = s.color+'22'; icon.style.color = s.color; }
                    card.appendChild(icon);
                    card.appendChild(el('div', 'ai-suggest-cat', esc(s.category || '')));
                    card.appendChild(el('div', 'ai-suggest-q', esc(s.q || '')));
                    card.onclick = function(){
                        var inp = $('ai-input');
                        inp.value = s.q;
                        autoGrow(inp);
                        inp.focus();
                        send();
                    };
                    box.appendChild(card);
                });
            })
            .catch(function(){
                box.innerHTML = '<div class="ai-suggest-card" style="text-align:center;color:var(--hsr-text-muted);padding:14px;">建议加载失败</div>';
            });
    }

    /* ====================================================================
       Input handling
       ==================================================================== */
    function autoGrow(ta){
        ta.style.height = 'auto';
        ta.style.height = Math.min(ta.scrollHeight, 160) + 'px';
    }
    function onInputKey(e){
        if(e.key === 'Enter' && !e.shiftKey && !e.isComposing){
            e.preventDefault();
            send();
        }
    }
    function onSendClick(){
        if(state.streaming){
            stopGeneration();
        } else {
            send();
        }
    }
    function send(){
        if(state.streaming){ toast('正在生成中，请稍候或点击停止','info'); return; }
        var inp = $('ai-input');
        var q = (inp.value || '').trim();
        if(!q) return;
        var app = $('ai-app');
        if(app.getAttribute('data-configured') !== '1'){
            toast('请先在设置中配置 API Key','err');
            toggleSettings(true);
            return;
        }
        inp.value = '';
        autoGrow(inp);
        // 追加用户消息
        appendMessage('user', q);
        renderMessages();
        // 发送给 AI
        sendToAI(q, false);
    }

    /* ====================================================================
       SSE streaming
       ==================================================================== */
    function buildHistoryForAPI(){
        var c = getChat(state.currentId);
        if(!c) return [];
        // 只取最近的 user/assistant 文本对（不含当前未完成的 assistant）
        var hist = [];
        for(var i=0;i<c.messages.length;i++){
            var m = c.messages[i];
            if(m.role === 'user' || (m.role === 'assistant' && m.content && !m.error)){
                hist.push({ role: m.role, content: m.content });
            }
        }
        // 去掉最后一条 user（即将作为本次 question）
        while(hist.length && hist[hist.length-1].role === 'user'){ hist.pop(); }
        return hist.slice(-10); // 最近 10 轮
    }

    function sendToAI(question, isRegen){
        var c = ensureChat();
        state.streaming = true;
        state.pendingTools = [];
        state.pendingAssistantText = '';
        setStreamingUI(true);

        // 创建 pending assistant 消息 DOM
        var box = $('ai-messages');
        var wrap = el('div', 'ai-msg');
        var row = el('div', 'ai-msg-row assistant');
        row.appendChild(el('div', 'ai-msg-avatar', '✦'));
        var body = el('div', 'ai-msg-body');
        body.appendChild(el('div', 'ai-msg-role', '星穹剧情助手'));
        var bubble = el('div', 'ai-msg-bubble');
        var thinking = el('div', 'ai-thinking-dots-wrap');
        thinking.innerHTML = '<span class="ai-thinking-dots"><span></span><span></span><span></span></span><span class="ai-thinking-label">思考中…</span>';
        bubble.appendChild(thinking);
        body.appendChild(bubble);
        row.appendChild(body);
        wrap.appendChild(row);
        box.appendChild(wrap);
        state.pendingAssistantEl = { wrap: wrap, bubble: bubble, thinking: thinking, md: null, toolHolder: null };
        scrollToBottom();

        var ctrl = new AbortController();
        state.abortCtl = ctrl;

        var payload = { question: question, history: buildHistoryForAPI() };
        fetch('/api/ai/ask_stream', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'Accept': 'text/event-stream' },
            body: JSON.stringify(payload),
            signal: ctrl.signal
        }).then(function(resp){
            if(!resp.ok){
                return resp.text().then(function(t){
                    throw new Error('HTTP '+resp.status+(t?': '+t:''));
                });
            }
            var ct = resp.headers.get('content-type') || '';
            // 兼容：如果后端没有真正的 SSE 端点，而是返回 JSON
            if(ct.indexOf('application/json') !== -1){
                return resp.json().then(function(d){
                    if(d.error){ throw new Error(d.error); }
                    handleStreamEvent('delta', { content: d.answer || '' });
                    if(d.context_count){ handleStreamEvent('tool_result', { name: '内置检索', result: '引用 '+d.context_count+' 条剧情片段' }); }
                    handleStreamEvent('done', { content: d.answer || '' });
                });
            }
            // SSE: 解析 text/event-stream
            var reader = resp.body.getReader();
            var decoder = new TextDecoder('utf-8');
            var buffer = '';
            function pump(){
                return reader.read().then(function(chunk){
                    if(chunk.done){
                        if(buffer.trim()) parseSSEChunk(buffer);
                        return;
                    }
                    buffer += decoder.decode(chunk.value, { stream: true });
                    var parts = buffer.split('\n\n');
                    buffer = parts.pop() || '';
                    for(var i=0;i<parts.length;i++){
                        parseSSEChunk(parts[i]);
                    }
                    return pump();
                });
            }
            return pump();
        }).then(function(){
            // 流结束（如果还没收到 done 事件，兜底 finalize）
            if(state.streaming) finalizeAssistant(false);
        }).catch(function(err){
            if(err && err.name === 'AbortError'){
                // 用户主动停止
                finalizeAssistant(true);
            } else {
                var msg = (err && err.message) ? err.message : '请求失败';
                showError(msg);
                finalizeAssistant(false, true, msg);
            }
        });
    }

    function parseSSEChunk(chunk){
        // chunk 形如 "event: delta\ndata: {...}\n"
        var lines = chunk.split('\n');
        var eventName = 'message';
        var dataLines = [];
        for(var i=0;i<lines.length;i++){
            var line = lines[i];
            if(line.indexOf('event:') === 0){ eventName = line.slice(6).trim(); }
            else if(line.indexOf('data:') === 0){ dataLines.push(line.slice(5).replace(/^\s/, '')); }
            else if(line.indexOf(':') === 0){ /* comment, ignore */ }
        }
        if(!dataLines.length) return;
        var dataStr = dataLines.join('\n');
        var data;
        try{ data = JSON.parse(dataStr); }catch(e){ data = { raw: dataStr }; }
        handleStreamEvent(eventName, data);
    }

    function handleStreamEvent(name, data){
        data = data || {};
        switch(name){
            case 'thinking':
                setThinkingLabel('第 ' + (data.round || 1) + ' 轮思考…');
                break;
            case 'tool_call':
                setThinkingLabel('调用工具检索剧情…');
                addPendingTool({ name: data.name, args: data.arguments || data.args || {}, result: null, done: false });
                break;
            case 'tool_result':
                setThinkingLabel('处理工具结果…');
                completePendingTool(data.name, data.result);
                break;
            case 'delta':
            case 'delta_start':
                if(name === 'delta_start'){ setThinkingLabel('生成回答…'); break; }
                hideThinking();
                ensureMd();
                state.pendingAssistantText += (data.content || data.text || data.delta || '');
                if(state.pendingAssistantEl.md){
                    state.pendingAssistantEl.md.innerHTML = renderMarkdown(state.pendingAssistantText);
                }
                scrollToBottom();
                break;
            case 'done':
                if(data.content){ state.pendingAssistantText = data.content; }
                finalizeAssistant(false);
                break;
            case 'error':
                showError(data.error || '生成失败');
                finalizeAssistant(false, true, data.error);
                break;
            default:
                // 忽略未知事件
                break;
        }
    }

    function setThinkingLabel(text){
        if(!state.pendingAssistantEl) return;
        var t = state.pendingAssistantEl.thinking;
        if(!t) return;
        var label = t.querySelector('.ai-thinking-label');
        if(label) label.textContent = text;
        var dots = t.querySelector('.ai-thinking-dots');
        if(dots) dots.style.display = '';
    }
    function hideThinking(){
        if(!state.pendingAssistantEl) return;
        var t = state.pendingAssistantEl.thinking;
        if(t && t.parentNode) t.parentNode.removeChild(t);
        state.pendingAssistantEl.thinking = null;
    }
    function ensureMd(){
        if(!state.pendingAssistantEl) return;
        if(!state.pendingAssistantEl.md){
            var md = el('div', 'ai-md');
            state.pendingAssistantEl.bubble.appendChild(md);
            state.pendingAssistantEl.md = md;
        }
    }
    function ensureToolHolder(){
        if(!state.pendingAssistantEl) return null;
        if(!state.pendingAssistantEl.toolHolder){
            // 在 bubble 最前面插入一个工具容器
            var holder = el('div', 'ai-tool-holder');
            if(state.pendingAssistantEl.bubble.firstChild){
                state.pendingAssistantEl.bubble.insertBefore(holder, state.pendingAssistantEl.bubble.firstChild);
            } else {
                state.pendingAssistantEl.bubble.appendChild(holder);
            }
            state.pendingAssistantEl.toolHolder = holder;
        }
        return state.pendingAssistantEl.toolHolder;
    }
    function addPendingTool(tool){
        // 添加到 state.pendingTools 和 DOM
        var holder = ensureToolHolder();
        var card = buildToolCard(tool, false);
        tool._el = card;
        state.pendingTools.push(tool);
        holder.appendChild(card);
        scrollToBottom();
    }
    function completePendingTool(name, result){
        // 找到对应的 running tool（同名）
        for(var i=state.pendingTools.length-1;i>=0;i--){
            var t = state.pendingTools[i];
            if(t.name === name && !t.done){
                t.done = true;
                t.result = result;
                // 重建卡片
                var newCard = buildToolCard(t, true);
                if(t._el && t._el.parentNode){
                    t._el.parentNode.replaceChild(newCard, t._el);
                }
                t._el = newCard;
                break;
            }
        }
    }
    function finalizeAssistant(aborted, isError, errMsg){
        if(!state.streaming) return;
        state.streaming = false;
        setStreamingUI(false);
        hideThinking();

        var content = state.pendingAssistantText || '';
        var tools = state.pendingTools.map(function(t){
            return { name: t.name, args: t.args, result: t.result };
        });

        // 保存到 chat history
        var c = getChat(state.currentId);
        if(c){
            if(isError){
                c.messages.push({ role: 'assistant', content: errMsg || '生成失败', tools: tools, error: true, ts: Date.now() });
            } else if(content || tools.length){
                c.messages.push({ role: 'assistant', content: content, tools: tools, ts: Date.now() });
            }
            if(aborted && content){
                // 标记为被截断
                c.messages[c.messages.length-1].aborted = true;
            }
            c.ts = Date.now();
            saveChats();
        }
        // 重新渲染（替换 pending 元素为正式元素）
        state.pendingAssistantEl = null;
        state.pendingTools = [];
        state.pendingAssistantText = '';
        state.abortCtl = null;
        renderMessages();
        renderHistory();
    }
    function showError(msg){
        if(state.pendingAssistantEl && state.pendingAssistantEl.bubble){
            state.pendingAssistantEl.bubble.classList.add('error');
            hideThinking();
            ensureMd();
            if(state.pendingAssistantEl.md){
                state.pendingAssistantEl.md.innerHTML = '<strong>⚠ 错误</strong><br>'+esc(msg);
            }
        }
    }
    function stopGeneration(){
        if(!state.streaming) return;
        try{ if(state.abortCtl) state.abortCtl.abort(); }catch(e){}
        // finalizeAssistant 会在 catch 中被调用
    }
    function setStreamingUI(on){
        var btn = $('ai-send-btn');
        var sendIcon = $('ai-send-icon');
        var stopIcon = $('ai-stop-icon');
        if(on){
            btn.classList.add('streaming');
            btn.title = '停止生成';
            btn.setAttribute('aria-label', '停止生成');
            sendIcon.style.display = 'none';
            stopIcon.style.display = '';
        } else {
            btn.classList.remove('streaming');
            btn.title = '发送';
            btn.setAttribute('aria-label', '发送');
            sendIcon.style.display = '';
            stopIcon.style.display = 'none';
        }
    }

    function scrollToBottom(){
        var box = $('ai-messages');
        if(box){
            requestAnimationFrame(function(){
                box.scrollTop = box.scrollHeight;
            });
        }
    }

    /* ====================================================================
       Drawers: settings & history
       ==================================================================== */
    function toggleSettings(force){
        var drawer = $('ai-settings-drawer');
        var overlay = $('ai-settings-overlay');
        var open = (force === undefined) ? !drawer.classList.contains('open') : !!force;
        drawer.classList.toggle('open', open);
        overlay.classList.toggle('visible', open);
        if(open){
            loadConfigIntoForm();
            var setup = $('ai-setup-overlay');
            if(setup) setup.style.display = 'none';
        } else {
            var app = $('ai-app');
            if(app && app.getAttribute('data-configured') !== '1'){
                var setup = $('ai-setup-overlay');
                if(setup) setup.style.display = '';
            }
        }
    }
    function toggleHistory(force){
        var drawer = $('ai-history-drawer');
        var overlay = $('ai-history-overlay');
        var open = (force === undefined) ? !drawer.classList.contains('open') : !!force;
        drawer.classList.toggle('open', open);
        overlay.classList.toggle('visible', open);
        if(open) renderHistory();
    }

    /* ====================================================================
       Settings form
       ==================================================================== */
    var currentProvider = (function(){
        var app = document.getElementById('ai-app');
        if(app){ return app.getAttribute('data-provider') || 'openai'; }
        return 'openai';
    })();

    function renderProviderGrid(){
        var grid = $('ai-provider-grid');
        grid.innerHTML = '';
        Object.keys(PRESETS).forEach(function(key){
            var p = PRESETS[key];
            var card = el('div', 'ai-provider-card' + (currentProvider === key ? ' active' : ''));
            card.appendChild(el('div', 'ai-pv-name', p.name));
            card.appendChild(el('div', 'ai-pv-models', p.models.length ? p.models[0] : '自定义'));
            card.onclick = function(){
                currentProvider = key;
                renderProviderGrid();
                // 自动填充 base_url 和模型
                $('ai-cfg-base').value = p.base_url;
                $('ai-cfg-base').placeholder = p.base_url || 'https://...';
                if(p.models.length){
                    $('ai-cfg-model').value = $('ai-cfg-model').value || p.models[0];
                }
                // 更新模型 datalist
                var dl = $('ai-cfg-model-list');
                dl.innerHTML = '';
                p.models.forEach(function(m){
                    var o = document.createElement('option');
                    o.value = m;
                    dl.appendChild(o);
                });
            };
            grid.appendChild(card);
        });
    }
    function loadConfigIntoForm(){
        // 从服务端渲染的 data-* 或隐藏字段读取（已经在 Jinja 中渲染到 DOM）
        var app = $('ai-app');
        var model = (function(){
            var app = document.getElementById('ai-app');
            return app ? (app.getAttribute('data-model') || '') : '';
        })();
        var key = (function(){
            var app = document.getElementById('ai-app');
            return app ? (app.getAttribute('data-api-key') || '') : '';
        })();
        var base = (function(){
            var app = document.getElementById('ai-app');
            return app ? (app.getAttribute('data-base-url') || '') : '';
        })();
        var temp = (function(){
            var app = document.getElementById('ai-app');
            return app ? (app.getAttribute('data-temperature') || '0.7') : '0.7';
        })();
        currentProvider = (function(){
            var app = document.getElementById('ai-app');
            return app ? (app.getAttribute('data-provider') || 'openai') : 'openai';
        })();
        $('ai-cfg-model').value = model;
        $('ai-cfg-key').value = key;
        $('ai-cfg-base').value = base;
        $('ai-cfg-base').placeholder = PRESETS[currentProvider] ? PRESETS[currentProvider].base_url : 'https://...';
        $('ai-cfg-temp').value = temp;
        $('ai-cfg-temp-val').textContent = temp;
        renderProviderGrid();
        // 更新 model datalist
        var dl = $('ai-cfg-model-list');
        dl.innerHTML = '';
        var p = PRESETS[currentProvider];
        if(p && p.models.length){
            p.models.forEach(function(m){
                var o = document.createElement('option');
                o.value = m;
                dl.appendChild(o);
            });
        }
    }
    function saveConfig(){
        var data = {
            provider: currentProvider,
            api_key: $('ai-cfg-key').value,
            model: $('ai-cfg-model').value.trim() || 'gpt-4o-mini',
            base_url: $('ai-cfg-base').value.trim(),
            temperature: parseFloat($('ai-cfg-temp').value) || 0.7
        };
        var res = $('ai-cfg-result');
        res.innerHTML = '<span style="color:var(--hsr-text-muted);">保存中…</span>';
        fetch('/api/ai/config', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        }).then(function(r){ return r.json(); }).then(function(d){
            if(d.ok){
                res.innerHTML = '<span style="color:var(--hsr-green);">✓ 已保存</span>';
                // 更新顶栏状态
                var app = $('ai-app');
                app.setAttribute('data-configured', data.api_key ? '1' : '0');
                var badge = $('ai-model-badge');
                badge.textContent = data.model;
                badge.title = data.model;
                var status = $('ai-status');
                status.classList.toggle('offline', !data.api_key);
                status.querySelector('.ai-status-text').textContent = data.api_key ? '在线' : '未配置';
                toast('配置已保存','ok');
                // 隐藏 setup overlay
                var setup = $('ai-setup-overlay');
                if(setup && data.api_key) setup.style.display = 'none';
            } else {
                res.innerHTML = '<span style="color:var(--hsr-red);">✗ ' + esc(d.error || '保存失败') + '</span>';
                toast(d.error || '保存失败','err');
            }
        }).catch(function(e){
            res.innerHTML = '<span style="color:var(--hsr-red);">✗ 请求失败</span>';
            toast('请求失败','err');
        });
    }
    function testConfig(){
        var res = $('ai-cfg-result');
        res.innerHTML = '<span style="color:var(--hsr-text-muted);">测试中…</span>';
        fetch('/api/ai/test').then(function(r){ return r.json(); }).then(function(d){
            if(d.ok){
                res.innerHTML = '<span style="color:var(--hsr-green);">✓ 连接成功</span>';
                toast('连接成功','ok');
            } else {
                res.innerHTML = '<span style="color:var(--hsr-red);">✗ ' + esc(d.error || '连接失败') + '</span>';
                toast(d.error || '连接失败','err');
            }
        }).catch(function(e){
            res.innerHTML = '<span style="color:var(--hsr-red);">✗ 请求失败</span>';
            toast('请求失败','err');
        });
    }

    /* ====================================================================
       Toast
       ==================================================================== */
    function toast(text, type){
        var container = $('ai-toast-container');
        if(!container) return;
        type = type || 'info';
        var icons = { ok:'✓', err:'✕', info:'ℹ' };
        var t = el('div', 'ai-toast ' + type);
        t.innerHTML = '<span class="ai-toast-icon">'+(icons[type]||'ℹ')+'</span><span>'+esc(text)+'</span>';
        container.appendChild(t);
        setTimeout(function(){
            t.classList.add('fade-out');
            setTimeout(function(){ if(t.parentNode) t.parentNode.removeChild(t); }, 280);
        }, 2400);
    }

    /* ====================================================================
       Init
       ==================================================================== */
    function init(){
        loadChats();
        if(!state.chats.length){
            // 没有历史，不自动创建（让 welcome 显示）
            state.currentId = null;
        } else {
            state.currentId = state.chats[0].id;
        }
        renderHistory();
        renderMessages();
        renderProviderGrid();
        loadSuggestions();
        // 输入框初始聚焦
        var inp = $('ai-input');
        if(inp){
            inp.addEventListener('input', function(){ autoGrow(this); });
            autoGrow(inp);
        }
        // ESC 关闭抽屉
        document.addEventListener('keydown', function(e){
            if(e.key === 'Escape'){
                toggleSettings(false);
                toggleHistory(false);
            }
        });
        // 点击外部关闭抽屉（在抽屉内点击不会触发，因为有 overlay 拦截）
    }

    /* ===== expose to window ===== */
    window.AIChat = {
        init: init,
        send: send,
        onSendClick: onSendClick,
        onInputKey: onInputKey,
        autoGrow: autoGrow,
        newChat: function(){
            if(state.streaming){ toast('请先停止当前生成','info'); return; }
            newChat();
            toast('已新建会话','ok');
            var inp = $('ai-input'); if(inp) inp.focus();
        },
        toggleSettings: toggleSettings,
        toggleHistory: toggleHistory,
        saveConfig: saveConfig,
        testConfig: testConfig,
        stopGeneration: stopGeneration
    };

    // 支持通过 DOM 事件触发初始化（HTMX / 手动注入后调用）
    document.addEventListener('ai-chat-init', function(e){
        var containerId = (e.detail && e.detail.containerId) || 'ai-app';
        if(document.getElementById(containerId)){
            init();
        }
    });

})();