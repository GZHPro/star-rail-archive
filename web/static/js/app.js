// ===== HTMX 全局配置 =====

// 内容区加载完成后滚动到顶部
document.body.addEventListener('htmx:afterRequest', function(evt) {
    if (evt.detail.target && evt.detail.target.id === 'content') {
        window.scrollTo({ top: 0, behavior: 'smooth' });
    }
});

// 网关适配：当通过 Caddy 网关访问时（URL 含 XTransformPort），自动追加该查询参数
document.body.addEventListener('htmx:configRequest', function(evt) {
    try {
        var m = new URLSearchParams(window.location.search).get('XTransformPort');
        if (m && evt.detail.path && evt.detail.path.indexOf('XTransformPort=') === -1) {
            var sep = evt.detail.path.indexOf('?') === -1 ? '?' : '&';
            evt.detail.path = evt.detail.path + sep + 'XTransformPort=' + m;
        }
    } catch (e) {}
});

// ===== 侧栏交互 =====

// 侧栏 select 变化时触发任务列表过滤
function refreshMissionOptions() {
    var cat = document.querySelector('[name="sb-category"]');
    var reg = document.querySelector('[name="sb-region"]');
    var ver = document.querySelector('[name="sb-version"]');
    var sel = document.getElementById('mission-select');
    var selected = sel ? sel.value : '';
    var params = new URLSearchParams();
    if (cat && cat.value) params.set('category', cat.value);
    if (reg && reg.value) params.set('region', reg.value);
    if (ver && ver.value) params.set('version', ver.value);
    if (selected) params.set('selected', selected);
    htmx.ajax('GET', '/api/missions?' + params.toString(), { target: '#mission-select', swap: 'innerHTML' });
}

// 任务选择 → 加载任务详情
function onMissionSelect(sel) {
    var mid = sel.value;
    if (!mid) return;
    htmx.ajax('GET', '/mission/' + encodeURIComponent(mid), { target: '#content', swap: 'innerHTML' });
}

// 侧栏搜索框输入
function onSearchInput(input) {
    var q = input.value.trim();
    var box = document.getElementById('search-results');
    if (!q) {
        if (box) box.innerHTML = '<div class="sr-empty">输入关键词搜索任务或对白</div>';
        return;
    }
    var params = new URLSearchParams();
    params.set('q', q);
    htmx.ajax('GET', '/api/search?' + params.toString(), { target: '#search-results', swap: 'innerHTML' });
}

// 选项切换（任务详情页内的选项块）
function toggleChoice(choiceId, respId, evt) {
    var container = document.getElementById(choiceId);
    if (!container) return;
    var allChoices = container.querySelectorAll('.dialogue-choice');
    var allResps = container.querySelectorAll('.dialogue-choice-responses');
    var target = document.getElementById(respId);
    if (!target) return;
    var isShown = target.style.display !== 'none';
    allResps.forEach(function(r) { r.style.display = 'none'; });
    allChoices.forEach(function(c) { c.classList.remove('selected'); });
    if (!isShown) {
        target.style.display = 'block';
        if (evt && evt.currentTarget) evt.currentTarget.classList.add('selected');
    }
}

// 任务详情页内：切换视图（气泡/剧本）
function switchView(mid, view) {
    var sp = document.querySelector('[name="filter-speaker"]');
    var speaker = sp ? sp.value : '';
    var sq = document.getElementById('mission-search-input');
    var q = sq ? sq.value.trim() : '';
    var params = new URLSearchParams();
    params.set('view', view);
    if (speaker) params.set('speaker', speaker);
    if (q) params.set('q', q);
    htmx.ajax('GET', '/mission/' + encodeURIComponent(mid) + '?' + params.toString(), { target: '#content', swap: 'innerHTML' });
}

// 任务详情页内：角色筛选 / 搜索
function applyMissionFilter(mid) {
    var sp = document.querySelector('[name="filter-speaker"]');
    var sq = document.getElementById('mission-search-input');
    var viewBtn = document.querySelector('.view-segmented .seg-btn.active');
    var view = viewBtn ? viewBtn.getAttribute('data-view') : 'bubble';
    var speaker = sp ? sp.value : '';
    var q = sq ? sq.value.trim() : '';
    var params = new URLSearchParams();
    params.set('view', view);
    if (speaker) params.set('speaker', speaker);
    if (q) params.set('q', q);
    htmx.ajax('GET', '/mission/' + encodeURIComponent(mid) + '?' + params.toString(), { target: '#content', swap: 'innerHTML' });
}

// 书签切换：在书签按钮被 HTMX 替换后，更新侧栏的书签计数
document.body.addEventListener('htmx:afterRequest', function(evt) {
    if (evt.detail.pathInfo && evt.detail.pathInfo.requestPath &&
        evt.detail.pathInfo.requestPath.indexOf('/api/bookmark/') === 0) {
        // 刷新侧栏统计
        fetch('/api/visited_count').then(r => r.json()).then(d => {
            document.querySelectorAll('[data-stat="visited"]').forEach(function(el){ el.textContent = d.visited; });
            document.querySelectorAll('[data-stat="bookmarks"]').forEach(function(el){ el.textContent = d.bookmarks; });
        }).catch(function(){});
    }
});

// ===== 通用：导航到页面（refined multi-stage warp transition）=====
function navigateTo(url, event) {
    var content = document.getElementById('content');
    if (!content) { htmx.ajax('GET', url, { target: '#content', swap: 'innerHTML' }); return; }

    // Skip if already mid-transition
    if (content.classList.contains('fx-page-out')) return;

    // Capture click origin for radial effects
    var originX = 50, originY = 50;
    if (event && typeof event.clientX === 'number' && event.clientX !== 0) {
        originX = (event.clientX / window.innerWidth) * 100;
        originY = (event.clientY / window.innerHeight) * 100;
    }

    // Reduced motion: skip warp effects, just do plain swap
    var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    if (!reduceMotion) {
        // 1) Spawn starburst particle at click point
        spawnWarpBurst(event);
        // 2) Spawn warp veil overlay
        spawnWarpVeil(originX, originY);
    }

    // 3) Apply page-out class to start the exit animation
    content.classList.add('fx-page-out');
    content.classList.remove('fx-page-in', 'fx-settling');

    // 4) After exit animation (~320ms), do the HTMX swap
    var outDur = reduceMotion ? 0 : 320;
    setTimeout(function() {
        content.classList.remove('fx-page-out');
        htmx.ajax('GET', url, { target: '#content', swap: 'innerHTML' });
    }, outDur);
}

// Spawn a starburst particle at click coordinates
function spawnWarpBurst(event) {
    if (!event || typeof event.clientX !== 'number') return;
    var burst = document.createElement('div');
    burst.className = 'fx-warp-burst';
    burst.style.left = event.clientX + 'px';
    burst.style.top = event.clientY + 'px';
    document.body.appendChild(burst);
    setTimeout(function() { if (burst.parentNode) burst.remove(); }, 750);
}

// Spawn a brief gold/purple veil that flashes during transition
function spawnWarpVeil(xPct, yPct) {
    var veil = document.createElement('div');
    veil.className = 'fx-warp-veil';
    veil.style.setProperty('--warp-x', xPct + '%');
    veil.style.setProperty('--warp-y', yPct + '%');
    document.body.appendChild(veil);
    setTimeout(function() { if (veil.parentNode) veil.remove(); }, 600);
}

// HTMX 交换后：重新执行脚本 + 入场动画 + 初始化组件
document.body.addEventListener('htmx:afterSettle', function(evt) {
    if (evt.detail.target && evt.detail.target.id === 'content') {
        var content = evt.detail.target;
        content.querySelectorAll('script').forEach(function(oldScript) {
            var newScript = document.createElement('script');
            for (var i = 0; i < oldScript.attributes.length; i++) {
                newScript.setAttribute(oldScript.attributes[i].name, oldScript.attributes[i].value);
            }
            newScript.textContent = oldScript.textContent;
            if (oldScript.parentNode) oldScript.parentNode.replaceChild(newScript, oldScript);
        });
        // Reset animation state
        content.classList.remove('fx-page-in', 'fx-settling');
        // Force reflow to restart animations cleanly
        void content.offsetWidth;
        // Apply page-in (master fade) + settling (child stagger)
        content.classList.add('fx-page-in');
        // Small delay so master animation starts first
        setTimeout(function() {
            content.classList.add('fx-settling');
        }, 80);
        content.style.pointerEvents = 'auto';
        initCollapsible();
        initDropdowns();
        initStagger();
        initReveal();
        // Scroll to top smoothly — but only the content area, not the whole window
        var scroller = content;
        if (scroller) scroller.scrollTo({ top: 0, behavior: 'smooth' });
        // Clean up settling class after animation completes
        setTimeout(function() {
            content.classList.remove('fx-settling');
        }, 1200);
    }
});

// ===== 可折叠区块初始化 =====
function initCollapsible() {
    document.querySelectorAll('.fx-collapse-header:not([data-fx-bound])').forEach(function(h) {
        h.setAttribute('data-fx-bound', '1');
        h.addEventListener('click', function(e) {
            if (e.target.closest('a')) return;
            var c = h.closest('.fx-collapse');
            if (c) c.classList.toggle('open');
        });
    });
}

// ===== 自定义下拉菜单初始化 =====
function initDropdowns() {
    document.querySelectorAll('.fx-dropdown:not([data-fx-bound])').forEach(function(dd) {
        dd.setAttribute('data-fx-bound', '1');
        var trigger = dd.querySelector('.fx-dropdown-trigger');
        var menu = dd.querySelector('.fx-dropdown-menu');
        var hiddenInput = dd.querySelector('input[type="hidden"]');
        var label = dd.querySelector('.fx-dropdown-label');
        if (!trigger || !menu) return;
        trigger.addEventListener('click', function(e) {
            e.preventDefault(); e.stopPropagation();
            document.querySelectorAll('.fx-dropdown.open').forEach(function(o) { if (o !== dd) o.classList.remove('open'); });
            dd.classList.toggle('open');
        });
        menu.querySelectorAll('.fx-dropdown-item').forEach(function(item) {
            item.addEventListener('click', function(e) {
                e.stopPropagation();
                var value = item.getAttribute('data-value') || '';
                menu.querySelectorAll('.fx-dropdown-item').forEach(function(x) { x.classList.remove('active'); });
                item.classList.add('active');
                if (label) label.textContent = item.textContent;
                if (hiddenInput) { hiddenInput.value = value; hiddenInput.dispatchEvent(new Event('change', {bubbles: true})); }
                dd.classList.remove('open');
                var mid = dd.getAttribute('data-mid');
                if (mid && typeof applyMissionFilter === 'function') applyMissionFilter(mid);
            });
        });
    });
    if (!window.__fxDropdownOutsideBound) {
        window.__fxDropdownOutsideBound = true;
        document.addEventListener('click', function(e) {
            if (!e.target.closest('.fx-dropdown')) {
                document.querySelectorAll('.fx-dropdown.open').forEach(function(dd) { dd.classList.remove('open'); });
            }
        });
    }
}

// 初始化
document.addEventListener('DOMContentLoaded', function() { initCollapsible(); initDropdowns(); });
setTimeout(function() { initCollapsible(); initDropdowns(); }, 100);

// ===== 任务列表分页加载 =====
function loadMoreMissions(btn) {
    if (!btn || btn.classList.contains('loading')) return;
    btn.classList.add('loading');
    btn.textContent = '加载中...';
    var offset = parseInt(btn.getAttribute('data-offset') || '50', 10);
    var params = new URLSearchParams();
    var cat = document.querySelector('[name="sb-category"]');
    var reg = document.querySelector('[name="sb-region"]');
    var ver = document.querySelector('[name="sb-version"]');
    if (cat && cat.value) params.set('category', cat.value);
    if (reg && reg.value) params.set('region', reg.value);
    if (ver && ver.value) params.set('version', ver.value);
    params.set('offset', offset);
    params.set('limit', '50');
    fetch('/api/missions_html?' + params.toString())
        .then(function(r) { return r.text(); })
        .then(function(html) {
            btn.insertAdjacentHTML('beforebegin', html);
            btn.remove();
        })
        .catch(function() { btn.textContent = '加载失败'; btn.classList.remove('loading'); });
}

// ===== 桌面端侧栏折叠 =====
function collapseSidebar() {
    var shell = document.getElementById('app-shell');
    if (!shell) return;
    shell.classList.add('sb-collapsed');
    try { localStorage.setItem('hsr_sidebar_collapsed', '1'); } catch(e){}
}
function expandSidebar() {
    var shell = document.getElementById('app-shell');
    if (!shell) return;
    shell.classList.remove('sb-collapsed');
    try { localStorage.setItem('hsr_sidebar_collapsed', ''); } catch(e){}
}
(function(){
    try {
        if (localStorage.getItem('hsr_sidebar_collapsed') === '1') {
            var shell = document.getElementById('app-shell');
            if (shell) shell.classList.add('sb-collapsed');
        }
    } catch(e){}
})();

// ===== 移动端侧栏开关 =====
function toggleSidebar() {
    var sb = document.getElementById('sidebar');
    var overlay = document.getElementById('sidebar-overlay');
    if (!sb) return;
    sb.classList.toggle('open');
    if (overlay) overlay.classList.toggle('visible');
}
// 导航后自动关闭侧栏（移动端）
document.body.addEventListener('htmx:afterSettle', function(evt) {
    if (evt.detail.target && evt.detail.target.id === 'content') {
        var sb = document.getElementById('sidebar');
        var overlay = document.getElementById('sidebar-overlay');
        if (sb && sb.classList.contains('open')) {
            sb.classList.remove('open');
            if (overlay) overlay.classList.remove('visible');
        }
    }
});

// ===== 自定义 expander 切换 =====
function toggleExpander(id) {
    var el = document.getElementById(id);
    if (el) el.classList.toggle('open');
}

// ===== 入场交错动画 =====
function initStagger() {
    document.querySelectorAll('.fx-stagger').forEach(function(container) {
        var children = container.children;
        for (var i = 0; i < children.length; i++) {
            children[i].style.animationDelay = (i * 0.06) + 's';
        }
    });
    document.querySelectorAll('.fx-stagger-right').forEach(function(container) {
        var children = container.children;
        for (var i = 0; i < children.length; i++) {
            children[i].style.animationDelay = (i * 0.06) + 's';
        }
    });
}

// ===== IntersectionObserver：滚动入场 =====
function initReveal() {
    var reObs = new IntersectionObserver(function(entries) {
        entries.forEach(function(entry) {
            if (entry.isIntersecting) {
                entry.target.classList.add('is-visible');
                reObs.unobserve(entry.target);
            }
        });
    }, { threshold: 0.15, rootMargin: '0px 0px -30px 0px' });
    document.querySelectorAll('.reveal').forEach(function(el) { reObs.observe(el); });
}

// ===== 手势支持：任务页面滑动翻页 =====
(function initGestures() {
    var touchStartX = 0, touchStartY = 0, touchCurrentX = 0;
    var SWIPE_THRESHOLD = 80;

    function getSwipeTarget() {
        var prev = document.querySelector('.nav-btn:not(.disabled)');
        if (!prev) return null;
        var prevHref = prev.getAttribute('href') || prev.getAttribute('onclick');
        var next = prev.parentNode ? prev.parentNode.querySelectorAll('.nav-btn') : null;
        return { prevEl: prev, nextEl: next ? next[next.length - 1] : null };
    }

    document.addEventListener('touchstart', function(e) {
        if (e.touches.length === 1) {
            touchStartX = e.touches[0].clientX;
            touchStartY = e.touches[0].clientY;
            touchCurrentX = touchStartX;
        }
    }, { passive: true });

    document.addEventListener('touchmove', function(e) {
        if (e.touches.length === 1) {
            touchCurrentX = e.touches[0].clientX;
        }
    }, { passive: true });

    document.addEventListener('touchend', function() {
        var dx = touchCurrentX - touchStartX;
        var dy = Math.abs(touchCurrentY - touchStartY);
        if (Math.abs(dx) < SWIPE_THRESHOLD || dy > Math.abs(dx) * 1.2) return;
        var target = getSwipeTarget();
        if (!target) return;
        if (dx < -SWIPE_THRESHOLD && target.nextEl && !target.nextEl.classList.contains('disabled')) {
            target.nextEl.click();
        } else if (dx > SWIPE_THRESHOLD && target.prevEl && !target.prevEl.classList.contains('disabled')) {
            target.prevEl.click();
        }
    });

    // 手机端边缘滑出侧栏
    var edgeStartX = 0;
    document.addEventListener('touchstart', function(e) {
        if (window.innerWidth <= 900 && e.touches[0].clientX < 30) {
            edgeStartX = e.touches[0].clientX;
        }
    }, { passive: true });
    document.addEventListener('touchend', function(e) {
        if (window.innerWidth <= 900 && edgeStartX < 30) {
            var dx = (e.changedTouches[0] || {}).clientX - edgeStartX;
            if (dx > 50) toggleSidebar();
        }
        edgeStartX = 0;
    });
})();

// ===== StarCarousel: 3D 脊书轮（数据驱动 + 地区切换动画） =====
function StarCarousel(browserEl, data) {
    var self = this;
    this.el = browserEl;
    this.stage = browserEl.querySelector('.star-carousel-stage');
    this.track = browserEl.querySelector('.star-carousel-track');
    this.dotsEl = browserEl.querySelector('.carousel-nav-dots');
    this.posEl = browserEl.querySelector('.carousel-pos-text');
    this.data = data;
    this.categories = data.categories;
    this.switching = false;
    this.bookEls = [];
    this.dots = [];
    this.total = 0;
    this.segmentAngle = 360;
    this.radius = 140;
    this.currentAngle = 0;
    this.isDragging = false;
    this.startX = 0;
    this.startAngle = 0;
    this.lastX = 0;
    this.velocity = 0;
    this.dragDist = 0;
    this.animId = null;
    this._clickHandler = null;

    // Tab clicks
    var tabs = browserEl.querySelectorAll('.js-region-tab');
    tabs.forEach(function(t) {
        t.addEventListener('click', function(e) {
            if (self.switching) return;
            var cat = this.getAttribute('data-category');
            if (cat === self.currentCategory) return;
            tabs.forEach(function(x){x.classList.remove('active');});
            this.classList.add('active');
            self.switchCategory(cat);
        });
    });

    // Events
    function onDown(x) {
        if (self.switching || self._entering) return;
        self.isDragging = true;
        self.dragDist = 0;
        self.startX = x;
        self.lastX = x;
        self.startAngle = self.currentAngle;
        self.velocity = 0;
        if (self.animId) { cancelAnimationFrame(self.animId); self.animId = null; }
        self._trans(false);
    }
    function onMove(x) {
        if (!self.isDragging) return;
        var dx = x - self.lastX;
        self.lastX = x;
        self.dragDist += Math.abs(dx);
        self.velocity = dx * 0.3;
        self.currentAngle = self.startAngle + (x - self.startX) * 0.3;
        self._render();
        self._updateUI();
    }
    function onUp() {
        if (!self.isDragging) return;
        self.isDragging = false;
        if (self.dragDist < 5) return;
        self._inertia();
    }

    this.stage.addEventListener('mousedown',function(e){onDown(e.clientX);});
    document.addEventListener('mousemove',function(e){onMove(e.clientX);});
    document.addEventListener('mouseup',onUp);
    this.stage.addEventListener('touchstart',function(e){onDown(e.touches[0].clientX);},{passive:true});
    document.addEventListener('touchmove',function(e){if(self.isDragging)onMove(e.touches[0].clientX);},{passive:true});
    document.addEventListener('touchend',onUp);

    this._entering = false;

    // Init first category
    if (this.categories.length > 0) this._loadCategory(this.categories[0], true);
}

/* ---- Load / Switch ---- */
StarCarousel.prototype._loadCategory = function(cat, animate) {
    var self = this;
    this.currentCategory = cat;
    var books = this.data.books[cat] || [];
    this.total = books.length;
    this.segmentAngle = this.total > 0 ? 360 / this.total : 360;
    this.radius = 600;

    this.track.innerHTML = '';
    this.dotsEl.innerHTML = '';
    this.bookEls = [];
    this.dots = [];

    for (var i = 0; i < this.total; i++) {
        var b = books[i];
        var hue = (i * 37 + 15) % 360;
        var el = document.createElement('div');
        el.className = 'star-book';
        el.setAttribute('role','button');
        el.setAttribute('tabindex','0');
        el.setAttribute('data-url',b.url);
        el.innerHTML =
            '<div class="book-spine-band"></div>' +
            '<div class="book-spine-title">' + self._esc(b.title) + '</div>' +
            '<div class="book-spine-stars">✦✦✦</div>';
        el.style.setProperty('--h', hue.toString());
        this.track.appendChild(el);
        this.bookEls.push(el);
    }

    // Dots
    for (i = 0; i < this.total; i++) (function(idx){
        var dot = document.createElement('div');
        dot.className = 'carousel-dot' + (idx === 0 ? ' active' : '');
        dot.addEventListener('click',function(e){e.stopPropagation();self._goTo(idx);});
        self.dotsEl.appendChild(dot);
        self.dots.push(dot);
    })(i);

    // Click delegate
    if (this._clickHandler) this.track.removeEventListener('click',this._clickHandler);
    this._clickHandler = function(e) {
        if (self.dragDist > 5) return;
        var book = e.target.closest('.star-book');
        if (!book) return;
        var url = book.getAttribute('data-url');
        if (url) {
            e.preventDefault();
            if (typeof navigateTo === 'function') navigateTo(url);
            else window.location.href = url;
        }
    };
    this.track.addEventListener('click',this._clickHandler);

    this.currentAngle = 0;
    if (animate) {
        this._staggerEnter();
    } else {
        this._render();
        this._updateUI();
    }
};

StarCarousel.prototype.switchCategory = function(cat) {
    var self = this;
    if (self.switching) return;
    self.switching = true;
    self.isDragging = false;
    if (self.animId) { cancelAnimationFrame(self.animId); self.animId = null; }

    var startAngle = self.currentAngle;
    var t0 = performance.now();
    var dur = 350;

    function fadeOut(t) {
        var p = Math.min((t - t0) / dur, 1);
        var ease = 1 - Math.pow(1 - p, 3);
        self.stage.style.opacity = 1 - p;
        self.currentAngle = startAngle + 360 * ease;
        self._render();
        if (p < 1) { requestAnimationFrame(fadeOut); }
        else {
            self._loadCategory(cat);
            self.stage.style.opacity = 0;
            t0 = performance.now();
            requestAnimationFrame(fadeIn);
        }
    }
    function fadeIn(t) {
        var p = Math.min((t - t0) / dur, 1);
        var ease = 1 - Math.pow(1 - p, 3);
        self.stage.style.opacity = p;
        self.currentAngle = -360 * (1 - ease);
        self._render();
        if (p < 1) { requestAnimationFrame(fadeIn); }
        else {
            self.stage.style.opacity = '';
            self.currentAngle = 0;
            self._render();
            self._updateUI();
            self.switching = false;
        }
    }
    requestAnimationFrame(fadeOut);
};

/* ---- 3D Render ---- */
StarCarousel.prototype._render = function() {
    var total = this.total, radius = this.radius, angle = this.currentAngle;
    for (var i = 0; i < total; i++) {
        var el = this.bookEls[i];
        var a = i * this.segmentAngle + angle;
        var rad = (a % 360) * Math.PI / 180;
        var norm = ((a % 360) + 540) % 360 - 180;
        var abs = Math.abs(norm);
        var vis = Math.max(0, 1 - abs / 115);
        var x = Math.sin(rad) * radius;
        var z = Math.cos(rad) * radius;
        var tilt = -norm * 0.4;
        el.style.transform = 'translateX(' + x.toFixed(1) + 'px) translateZ(' + z.toFixed(1) + 'px) rotateY(' + tilt.toFixed(1) + 'deg)';
        el.style.opacity = vis > 0.01 ? vis.toFixed(3) : '0';
        el.style.zIndex = Math.round(200 - abs);
        el.style.pointerEvents = abs > 100 ? 'none' : '';
        el.classList.toggle('active', abs < this.segmentAngle / 2);
    }
};

StarCarousel.prototype._centerIndex = function() {
    var negMod = ((-this.currentAngle % 360) + 360) % 360;
    return Math.round(negMod / this.segmentAngle) % (this.total || 1);
};

StarCarousel.prototype._updateUI = function() {
    var idx = this._centerIndex();
    if (this.posEl) this.posEl.textContent = (idx + 1) + ' / ' + this.total;
    for (var i = 0; i < this.dots.length; i++) this.dots[i].className = 'carousel-dot' + (i === idx ? ' active' : '');
};

StarCarousel.prototype._trans = function(on) {
    var v = on ? 'transform 0.3s ease-out,opacity 0.3s ease-out' : 'none';
    for (var i = 0; i < this.total; i++) this.bookEls[i].style.transition = v;
};

StarCarousel.prototype._goTo = function(idx) {
    var targetNorm = ((-idx * this.segmentAngle) % 360 + 360) % 360;
    var curNorm = ((this.currentAngle % 360) + 360) % 360;
    var diff = targetNorm - curNorm;
    if (diff > 180) diff -= 360;
    if (diff < -180) diff += 360;
    this.currentAngle += diff;
    this._trans(true);
    this._render();
    this._updateUI();
    var self = this;
    setTimeout(function(){self._trans(false);}, 350);
};

StarCarousel.prototype._inertia = function() {
    var self = this;
    this.velocity *= 60;
    var lastT = null;
    function step(t) {
        if (!lastT) lastT = t;
        var dt = Math.min((t - lastT) / 1000, 0.05);
        lastT = t;
        self.velocity *= Math.exp(-2.5 * dt);
        if (Math.abs(self.velocity) < 2.5) {
            self.animId = null;
            self._snapSpring();
            return;
        }
        self.currentAngle += self.velocity * dt;
        self._render();
        self._updateUI();
        self.animId = requestAnimationFrame(step);
    }
    self.animId = requestAnimationFrame(step);
};

StarCarousel.prototype._snapSpring = function() {
    var self = this;
    var idx = this._centerIndex();
    var targetNorm = ((-idx * this.segmentAngle) % 360 + 360) % 360;
    var curNorm = ((this.currentAngle % 360) + 360) % 360;
    var diff = targetNorm - curNorm;
    if (diff > 180) diff -= 360;
    if (diff < -180) diff += 360;
    var target = this.currentAngle + diff;
    var pos = this.currentAngle;
    var vel = 0;
    var stiffness = 200;
    var damping = 14;
    var lastT = null;
    function step(t) {
        if (!lastT) lastT = t;
        var dt = Math.min((t - lastT) / 1000, 0.04);
        lastT = t;
        var d = target - pos;
        vel += (d * stiffness - vel * damping) * dt;
        pos += vel * dt;
        self.currentAngle = pos;
        self._render();
        self._updateUI();
        if (Math.abs(d) < 0.08 && Math.abs(vel) < 1.2) {
            self.currentAngle = target;
            self._render();
            self._updateUI();
            return;
        }
        self.animId = requestAnimationFrame(step);
    }
    self.animId = requestAnimationFrame(step);
};

StarCarousel.prototype._staggerEnter = function() {
    var self = this;
    self._entering = true;
    this._render();
    for (var i = 0; i < this.total; i++) {
        var el = this.bookEls[i];
        var finalT = el.style.transform;
        var finalO = el.style.opacity;
        el.style.transition = 'none';
        el.style.transform = 'scale(0.1) rotateY(20deg)';
        el.style.opacity = '0';
        (function(idx, ft, fo) {
            setTimeout(function() {
                var e = self.bookEls[idx];
                if (!e) return;
                e.style.transition = 'transform 0.55s cubic-bezier(0.34,1.56,0.64,1), opacity 0.4s ease-out';
                e.style.transform = ft;
                e.style.opacity = fo;
            }, idx * 18);
        })(i, finalT, finalO);
    }
    this._updateUI();
    setTimeout(function() {
        self._entering = false;
        for (var j = 0; j < self.total; j++) {
            if (self.bookEls[j]) self.bookEls[j].style.transition = '';
        }
    }, this.total * 18 + 600);
};

StarCarousel.prototype._esc = function(s) {
    var d = document.createElement('div');
    d.textContent = s;
    return d.innerHTML;
};

// ===== 流星动画（动态生成） =====
(function() {
    function spawnShootingStar() {
        var star = document.createElement('div');
        star.className = 'shooting-star';
        star.style.top = (Math.random() * 30) + '%';
        star.style.left = '-10%';
        star.style.animationDuration = (4 + Math.random() * 4) + 's';
        document.body.appendChild(star);
        setTimeout(function() { star.remove(); }, 8000);
    }
    setInterval(spawnShootingStar, 6000);
    setTimeout(spawnShootingStar, 2000);
})();

// ===== 鼠标光斑追踪（卡片发光效果） =====
document.addEventListener('mousemove', function(e) {
    document.querySelectorAll('.mission-card, .wiki-card').forEach(function(el) {
        var rect = el.getBoundingClientRect();
        if (e.clientX >= rect.left && e.clientX <= rect.right && 
            e.clientY >= rect.top && e.clientY <= rect.bottom) {
            var x = ((e.clientX - rect.left) / rect.width) * 100;
            var y = ((e.clientY - rect.top) / rect.height) * 100;
            el.style.setProperty('--mx', x + '%');
            el.style.setProperty('--my', y + '%');
        }
    });
});

// ===== 功能自检（启动时自动运行）=====
(function() {
    var STORAGE_KEY = 'hsr_selfcheck_done';
    // 每次刷新都运行自检（取消注释下面这行则只运行一次）
    if (sessionStorage.getItem(STORAGE_KEY)) return;
    
    var overlay = document.createElement('div');
    overlay.className = 'selfcheck-overlay';
    overlay.innerHTML = 
        '<div class="selfcheck-panel">' +
            '<div class="selfcheck-header">' +
                '<div class="selfcheck-icon" id="sc-icon">' +
                    '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 2v6h-6"/><path d="M3 12a9 9 0 0 1 15-6.7L21 8"/><path d="M3 22v-6h6"/><path d="M21 12a9 9 0 0 1-15 6.7L3 16"/></svg>' +
                '</div>' +
                '<div>' +
                    '<div class="selfcheck-title">系统自检中</div>' +
                    '<div class="selfcheck-subtitle" id="sc-subtitle">正在检查数据完整性...</div>' +
                '</div>' +
            '</div>' +
            '<div class="selfcheck-body" id="sc-body"></div>' +
            '<div class="selfcheck-footer" id="sc-footer" style="display:none;">' +
                '<div class="selfcheck-summary" id="sc-summary"></div>' +
                '<button class="selfcheck-btn" onclick="document.querySelector(\'.selfcheck-overlay\').remove();sessionStorage.setItem(\''+STORAGE_KEY+'\',\'1\')">进入系统</button>' +
            '</div>' +
        '</div>';
    document.body.appendChild(overlay);
    
    var body = document.getElementById('sc-body');
    var items = {};
    
    // 预显示所有检查项（pending 状态）
    var presetNames = ['剧情数据','角色索引','地区索引','版本时间线','角色统计','分类文件','缓存文件','星海纪闻','角色故事','书籍数据','纪闻数据','AI 助手','AI API Key','阅读进度','对话数据'];
    presetNames.forEach(function(name, i) {
        var div = document.createElement('div');
        div.className = 'selfcheck-item';
        div.style.animationDelay = (i * 0.05) + 's';
        div.innerHTML = '<div class="selfcheck-status pending"></div><div class="selfcheck-name">'+name+'</div><div class="selfcheck-detail">...</div>';
        body.appendChild(div);
        items[name] = div;
    });
    
    // 发起自检请求
    fetch('/api/selfcheck').then(function(r) { return r.json(); }).then(function(data) {
        // 更新每一项
        data.checks.forEach(function(c) {
            var item = items[c.name];
            if (!item) return;
            var status = item.querySelector('.selfcheck-status');
            var detail = item.querySelector('.selfcheck-detail');
            status.className = 'selfcheck-status ' + (c.ok ? 'pass' : 'fail');
            status.textContent = c.ok ? '✓' : '✗';
            detail.textContent = c.detail || (c.ok ? '正常' : '异常');
        });
        
        // 更新头部
        var icon = document.getElementById('sc-icon');
        var subtitle = document.getElementById('sc-subtitle');
        icon.classList.add('done');
        icon.innerHTML = data.ok 
            ? '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>'
            : '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>';
        
        var s = data.summary;
        subtitle.textContent = '自检完成 · 耗时 ' + data.elapsed_ms + 'ms';
        
        // 显示底部
        var footer = document.getElementById('sc-footer');
        var summary = document.getElementById('sc-summary');
        summary.className = 'selfcheck-summary ' + (data.ok ? 'all-pass' : 'has-fail');
        summary.textContent = data.ok 
            ? '✓ 全部通过 (' + s.passed + '/' + s.total + ')'
            : '⚠ ' + s.passed + ' 通过 · ' + s.failed + ' 异常';
        footer.style.display = 'flex';
        
        // 如果全部通过，3秒后自动关闭
        if (data.ok) {
            setTimeout(function() {
                if (overlay.parentNode) {
                    overlay.style.transition = 'opacity 0.4s ease-out';
                    overlay.style.opacity = '0';
                    setTimeout(function() { if (overlay.parentNode) overlay.remove(); }, 400);
                }
            }, 2500);
        }
    }).catch(function(err) {
        var icon = document.getElementById('sc-icon');
        var subtitle = document.getElementById('sc-subtitle');
        icon.classList.add('done');
        icon.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>';
        subtitle.textContent = '自检失败：' + err.message;
        subtitle.style.color = '#FF6B7A';
        var footer = document.getElementById('sc-footer');
        var summary = document.getElementById('sc-summary');
        summary.className = 'selfcheck-summary has-fail';
        summary.textContent = '✗ 自检请求失败';
        footer.style.display = 'flex';
    });
})();

// ===== AI Panel =====
var _aiPanelLoaded = false;
var _aiPanelIniting = false;

document.addEventListener('htmx:afterSettle', function(evt){
    if(evt.detail.target && evt.detail.target.id === 'ai-panel-body'){
        if(!_aiPanelIniting && document.getElementById('ai-app')){
            _aiPanelIniting = true;
            document.dispatchEvent(new CustomEvent('ai-chat-init', {detail:{containerId:'ai-app'}}));
        }
    }
});

window.openAIPanel = function(){
    var container = document.getElementById('ai-panel-container');
    var overlay = document.getElementById('ai-panel-overlay');
    if(!container) return;

    if(!_aiPanelLoaded){
        _aiPanelLoaded = true;
        _aiPanelIniting = false;
        var body = document.getElementById('ai-panel-body');
        if(!body) return;
        body.innerHTML = '<div style="flex:1;display:flex;align-items:center;justify-content:center;color:var(--hsr-text-muted);font-size:0.88rem;">加载中…</div>';

        var pageCtx = getPageContext();
        var params = '';
        if(pageCtx.mission_id) params += '&mission_id=' + encodeURIComponent(pageCtx.mission_id);
        if(pageCtx.character) params += '&character=' + encodeURIComponent(pageCtx.character);
        if(pageCtx.region) params += '&region=' + encodeURIComponent(pageCtx.region);
        var url = '/api/ai/panel?' + params.replace(/^&/, '');

        htmx.ajax('GET', url, {
            target: '#ai-panel-body',
            swap: 'innerHTML'
        });
    }

    container.classList.add('open');
    overlay.classList.add('visible');
    document.body.style.overflow = 'hidden';
};

window.closeAIPanel = function(){
    var container = document.getElementById('ai-panel-container');
    var overlay = document.getElementById('ai-panel-overlay');
    if(!container) return;
    container.classList.remove('open', 'fullscreen');
    overlay.classList.remove('visible');
    document.body.style.overflow = '';
};

window.toggleAIPanelFullscreen = function(){
    var container = document.getElementById('ai-panel-container');
    if(!container) return;
    container.classList.toggle('fullscreen');
};

function getPageContext(){
    var ctx = {};
    var page = document.body.getAttribute('data-page') || (document.querySelector('#content') ? document.querySelector('#content').getAttribute('data-page') : '') || '';
    ctx.page = page;
    // Mission page
    var midEl = document.querySelector('[data-mission-id]');
    if(midEl && midEl.getAttribute('data-mission-id')){
        ctx.mission_id = midEl.getAttribute('data-mission-id');
    }
    // Character page
    var charEl = document.querySelector('[data-character]');
    if(charEl && charEl.getAttribute('data-character')){
        ctx.character = charEl.getAttribute('data-character');
    }
    // Region page
    var regionEl = document.querySelector('[data-region]');
    if(regionEl && regionEl.getAttribute('data-region')){
        ctx.region = regionEl.getAttribute('data-region');
    }
    return ctx;
}

/* ============================================================================
   ★ Stellar Radiance v3.0 - Starfield + Enhanced Animations ★
   ============================================================================ */

// ===== Starfield generator =====
(function generateStarfield() {
    var sf = document.getElementById('starfield');
    if (!sf) return;

    // Skip on reduced motion preference
    if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

    // Generate ~80 static twinkling stars
    var starCount = 80;
    var frag = document.createDocumentFragment();
    for (var i = 0; i < starCount; i++) {
        var s = document.createElement('span');
        var size = Math.random() * 2 + 1;
        s.style.width = size + 'px';
        s.style.height = size + 'px';
        s.style.left = (Math.random() * 100) + '%';
        s.style.top = (Math.random() * 100) + '%';
        s.style.opacity = (Math.random() * 0.5 + 0.25).toString();
        s.style.animationDelay = (Math.random() * 4) + 's';
        s.style.animationDuration = (3 + Math.random() * 3) + 's';
        // Some stars get a gold/purple tint
        if (Math.random() > 0.7) {
            s.style.background = Math.random() > 0.5 ? '#E8C547' : '#A78BFA';
            s.style.boxShadow = '0 0 4px currentColor';
        }
        frag.appendChild(s);
    }
    // Add a few shooting stars
    for (var j = 0; j < 3; j++) {
        var sh = document.createElement('span');
        sh.className = 'shooting';
        sh.style.animationDelay = (j * 3 + Math.random() * 2) + 's';
        sh.style.animationDuration = (8 + Math.random() * 4) + 's';
        frag.appendChild(sh);
    }
    sf.appendChild(frag);
})();

// ===== Smooth page transition enhancement (deprecated — now handled in navigateTo) =====
// The new navigateTo() at the top of this file already includes:
//   - starburst particle at click point
//   - warp veil overlay
//   - refined multi-stage blur+scale exit/enter animation
//   - child settling stagger after HTMX swap
// Left as no-op for backward compatibility with any code that calls spawnStarBurst().
function spawnStarBurst(x, y) {
    if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    var burst = document.createElement('div');
    burst.style.cssText =
        'position:fixed;left:' + x + 'px;top:' + y + 'px;' +
        'width:6px;height:6px;border-radius:50%;' +
        'background:radial-gradient(circle,#E8C547 0%,transparent 70%);' +
        'transform:translate(-50%,-50%) scale(0);' +
        'pointer-events:none;z-index:9998;' +
        'animation:fxStarBurst 0.6s var(--ease-out-expo) forwards;';
    document.body.appendChild(burst);
    setTimeout(function() { if (burst.parentNode) burst.remove(); }, 700);
}

// ===== Magnetic 3D tilt on .magnetic cards =====
(function magneticTilt() {
    if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    document.addEventListener('mousemove', function(e) {
        document.querySelectorAll('.magnetic:not(.tilting)').forEach(function(card) {
            var rect = card.getBoundingClientRect();
            if (e.clientX < rect.left - 50 || e.clientX > rect.right + 50 ||
                e.clientY < rect.top - 50 || e.clientY > rect.bottom + 50) return;
            // Only tilt if directly hovering
            if (e.clientX < rect.left || e.clientX > rect.right ||
                e.clientY < rect.top || e.clientY > rect.bottom) return;
            var cx = rect.left + rect.width / 2;
            var cy = rect.top + rect.height / 2;
            var dx = (e.clientX - cx) / (rect.width / 2);
            var dy = (e.clientY - cy) / (rect.height / 2);
            var maxTilt = 6; // degrees
            card.style.transform = 'perspective(800px) rotateY(' + (dx * maxTilt) + 'deg) rotateX(' + (-dy * maxTilt) + 'deg) translateY(-3px)';
        });
    });
    document.addEventListener('mouseout', function(e) {
        if (e.target && e.target.classList && e.target.classList.contains('magnetic')) {
            e.target.style.transform = '';
        }
    });
})();

// ===== Counter animation (numbers ticking up) =====
window.animateCounters = function() {
    document.querySelectorAll('[data-count]').forEach(function(el) {
        var target = parseInt(el.getAttribute('data-count'), 10) || 0;
        if (target === 0 || el.getAttribute('data-counted') === '1') return;
        el.setAttribute('data-counted', '1');
        var dur = 1400;
        var start = performance.now();
        var startVal = 0;
        function step(now) {
            var t = Math.min((now - start) / dur, 1);
            var eased = 1 - Math.pow(1 - t, 3); // ease-out-cubic
            var v = Math.floor(startVal + (target - startVal) * eased);
            el.textContent = v.toLocaleString();
            if (t < 1) requestAnimationFrame(step);
            else el.textContent = target.toLocaleString();
        }
        requestAnimationFrame(step);
    });
};

// Auto-run counter animation when DOM is ready or after HTMX swap
document.addEventListener('DOMContentLoaded', function() {
    setTimeout(window.animateCounters, 300);
});
document.body.addEventListener('htmx:afterSettle', function() {
    setTimeout(window.animateCounters, 100);
});

// ===== Reveal on scroll (IntersectionObserver) =====
window.refreshReveals = function() {
    var reveals = document.querySelectorAll('.reveal:not(.is-visible)');
    if (!('IntersectionObserver' in window)) {
        reveals.forEach(function(el) { el.classList.add('is-visible'); });
        return;
    }
    var io = new IntersectionObserver(function(entries) {
        entries.forEach(function(entry) {
            if (entry.isIntersecting) {
                var delay = parseInt(entry.target.getAttribute('data-delay') || '0', 10);
                setTimeout(function() { entry.target.classList.add('is-visible'); }, delay);
                io.unobserve(entry.target);
            }
        });
    }, { threshold: 0.08, rootMargin: '0px 0px -40px 0px' });
    reveals.forEach(function(el) { io.observe(el); });
};
document.addEventListener('DOMContentLoaded', window.refreshReveals);
document.body.addEventListener('htmx:afterSettle', function() {
    setTimeout(window.refreshReveals, 50);
});

// ===== Animate progress bars / stat-bar-fill on appear =====
// Selector matches ANY element with data-w OR data-h (previously only matched data-w,
// which caused homepage version bars (data-h only) to stay at their initial 4px height).
// Skip .vb-fill elements on the homepage — they have their own px-based animation
// in index.html's initReveal (because flex column children don't honor % height reliably).
window.animateBars = function() {
    document.querySelectorAll('[data-w]:not([data-animated]), [data-h]:not([data-animated]):not(.vb-fill), .race-bar-fill:not([data-animated]), .stat-bar-fill:not([data-animated])').forEach(function(el) {
        var w = parseFloat(el.getAttribute('data-w')) || 0;
        var h = parseFloat(el.getAttribute('data-h')) || 0;
        // For elements without data-w/data-h but with inline style width, extract the percentage
        if (!w && !h && (el.classList.contains('race-bar-fill') || el.classList.contains('stat-bar-fill'))) {
            var inlineStyle = el.getAttribute('style') || '';
            var match = inlineStyle.match(/width:\s*([\d.]+)%/);
            if (match) {
                w = parseFloat(match[1]);
                el.setAttribute('data-w', w);
            }
        }
        if (!w && !h) return;
        el.setAttribute('data-animated', '1');
        // Start from 0
        if (w) el.style.width = '0';
        if (h) el.style.height = '0';
        var io = new IntersectionObserver(function(entries) {
            entries.forEach(function(entry) {
                if (entry.isIntersecting) {
                    setTimeout(function() {
                        if (w) el.style.width = w + '%';
                        if (h) el.style.height = h + '%';
                    }, 80);
                    io.unobserve(entry.target);
                }
            });
        }, { threshold: 0.1 });
        io.observe(el);
    });
};
document.addEventListener('DOMContentLoaded', function() { setTimeout(window.animateBars, 200); });
document.body.addEventListener('htmx:afterSettle', function() { setTimeout(window.animateBars, 80); });

// ===== Scroll progress bar =====
(function scrollProgress() {
    var fill = document.getElementById('fx-scroll-fill');
    var fab = document.getElementById('fx-fab');
    if (!fill && !fab) return;
    var ticking = false;
    function update() {
        var sc = window.scrollY || document.documentElement.scrollTop;
        var sh = (document.documentElement.scrollHeight - window.innerHeight);
        var pct = sh > 0 ? (sc / sh * 100) : 0;
        if (fill) fill.style.width = pct + '%';
        if (fab) {
            if (sc > 400) fab.classList.add('visible');
            else fab.classList.remove('visible');
        }
        ticking = false;
    }
    window.addEventListener('scroll', function() {
        if (!ticking) {
            window.requestAnimationFrame(update);
            ticking = true;
        }
    }, { passive: true });
    update();
})();

// ===== Scroll-to-top button visibility + AI FAB shift =====
(function scrollTopBtn() {
    var btn = document.getElementById('scroll-to-top');
    var fab = document.getElementById('ai-fab');
    if (!btn) return;
    var ticking = false;
    function update() {
        var content = document.getElementById('content');
        var sc = content ? content.scrollTop : window.scrollY;
        var visible = sc > 400;
        btn.classList.toggle('visible', visible);
        if (fab) fab.classList.toggle('shifted', visible);
        ticking = false;
    }
    var content = document.getElementById('content');
    if (content) {
        content.addEventListener('scroll', function() {
            if (!ticking) { window.requestAnimationFrame(update); ticking = true; }
        }, { passive: true });
    }
    window.addEventListener('scroll', function() {
        if (!ticking) { window.requestAnimationFrame(update); ticking = true; }
    }, { passive: true });
    btn.addEventListener('click', function() {
        if (content) content.scrollTo({ top: 0, behavior: 'smooth' });
        else window.scrollTo({ top: 0, behavior: 'smooth' });
    });
})();

// ===== Card ripple on click (for .fx-quick-card etc.) =====
document.addEventListener('click', function(e) {
    var card = e.target.closest('.fx-quick-card, .fx-stat-card, .bento-card, .wiki-card');
    if (!card) return;
    if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    var rect = card.getBoundingClientRect();
    var x = e.clientX - rect.left;
    var y = e.clientY - rect.top;
    var ripple = document.createElement('div');
    ripple.className = 'fx-card-ripple';
    ripple.style.left = x + 'px';
    ripple.style.top = y + 'px';
    card.appendChild(ripple);
    setTimeout(function() { if (ripple.parentNode) ripple.remove(); }, 700);
});

// ===== Smooth sidebar collapse/expand with spring =====
window.collapseSidebar = function() {
    var shell = document.getElementById('app-shell');
    if (shell) shell.classList.add('sb-collapsed');
};
window.expandSidebar = function() {
    var shell = document.getElementById('app-shell');
    if (shell) shell.classList.remove('sb-collapsed');
};
