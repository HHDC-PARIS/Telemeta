/**
 * Telemeta 2.0 — Global Persistent Streaming Player Dock
 * Plays any archive recording immediately via /api/items/<code>/audio/?format=mp3&blob=1
 * (fetch -> Blob -> URL.createObjectURL) for 100% proxy-safe cross-browser playback.
 */
(function () {
  'use strict';

  var ICON_PLAY = '<svg width="17" height="17" viewBox="0 0 24 24" fill="currentColor"><path d="M8 5.14v14l11-7-11-7z"/></svg>';
  var ICON_PAUSE = '<svg width="17" height="17" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/></svg>';
  var ICON_VOL = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/></svg>';
  var ICON_MUTE = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><line x1="23" y1="9" x2="17" y2="15"/><line x1="17" y1="9" x2="23" y2="15"/></svg>';

  function fmt(sec) {
    if (!isFinite(sec) || sec < 0) return '0:00';
    var m = Math.floor(sec / 60);
    var s = Math.floor(sec % 60);
    return m + ':' + String(s).padStart(2, '0');
  }

  // Proxy-safe image loader (mirrors the audio blob loader):
  // After PJAX innerHTML swaps inside a proxied Preview iframe, raw <img src="/static/...">
  // can bypass the proxy's HTML rewriter. Fetching via window.fetch() tunnels straight
  // to Django and caches Blob object URLs in memory for instant reuse.
  var blobImageCache = new Map();
  var inFlightImages = new Map();

  function isLocalAssetPath(raw) {
    return !!raw && (raw.indexOf('/static/') === 0 || raw.indexOf('/media/') === 0);
  }

  function fetchImageBlob(rawUrl) {
    if (!isLocalAssetPath(rawUrl) || !window.fetch || !window.URL || !URL.createObjectURL) {
      return Promise.resolve(rawUrl);
    }
    if (blobImageCache.has(rawUrl)) {
      return Promise.resolve(blobImageCache.get(rawUrl));
    }
    if (inFlightImages.has(rawUrl)) {
      return inFlightImages.get(rawUrl);
    }
    var p = fetch(rawUrl, { credentials: 'same-origin' })
      .then(function (res) {
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.blob();
      })
      .then(function (blob) {
        var objUrl = URL.createObjectURL(blob);
        blobImageCache.set(rawUrl, objUrl);
        return objUrl;
      })
      .finally(function () {
        inFlightImages.delete(rawUrl);
      });
    inFlightImages.set(rawUrl, p);
    return p;
  }

  function hydrateImageEl(img, explicitUrl) {
    if (!img) return;
    img.removeAttribute('loading');
    img.decoding = 'async';
    var raw = explicitUrl || img.getAttribute('data-tm-src') || img.getAttribute('src') || '';
    if (!isLocalAssetPath(raw)) {
      if (explicitUrl) img.src = explicitUrl;
      return;
    }
    img.setAttribute('data-tm-src', raw);
    if (blobImageCache.has(raw)) {
      img.src = blobImageCache.get(raw);
      return;
    }
    fetchImageBlob(raw)
      .then(function (bUrl) {
        if (bUrl && img.isConnected && img.getAttribute('data-tm-src') === raw) {
          img.src = bUrl;
        }
      })
      .catch(function () {});
  }

  function hydrateImages(container) {
    if (!container) return;
    container.querySelectorAll('img').forEach(function (img) {
      hydrateImageEl(img);
    });
  }

  window.tmHydrateImage = hydrateImageEl;
  window.tmHydrateImages = hydrateImages;

  document.addEventListener('DOMContentLoaded', function () {
    var dock = document.getElementById('tm-stream-dock');
    if (!dock) return;

    var audio = new Audio();
    audio.preload = 'auto';

    var coverEl = dock.querySelector('[data-dock-cover]');
    var titleEl = dock.querySelector('[data-dock-title]');
    var subEl = dock.querySelector('[data-dock-sub]');
    var miniCoverEl = document.querySelector('[data-mini-cover]');
    var miniTitleEl = document.querySelector('[data-mini-title]');
    var workbenchLink = dock.querySelector('[data-dock-workbench]');
    var playBtns = document.querySelectorAll('[data-dock-play]');
    var prevBtns = document.querySelectorAll('[data-dock-prev]');
    var nextBtns = document.querySelectorAll('[data-dock-next]');
    var seekEl = dock.querySelector('[data-dock-seek]');
    var curEl = dock.querySelector('[data-dock-cur]');
    var durEl = dock.querySelector('[data-dock-dur]');
    var muteBtn = dock.querySelector('[data-dock-mute]');
    var volEl = dock.querySelector('[data-dock-vol]');
    var statusEl = dock.querySelector('[data-dock-status]');

    var queue = [];
    var currentIndex = -1;
    var currentCode = null;
    var blobUrl = null;
    var pendingPlay = null;
    var wantPause = false;
    var seeking = false;

    var fallbackQueueFetched = false;
    var DEFAULT_COVER = '/static/telemeta/images/covers/fonds.jpg';

    function buildQueue() {
      var pageQueue = [];
      var seen = {};
      document.querySelectorAll('[data-stream-play]').forEach(function (el) {
        var code = el.dataset.code;
        if (!code || seen[code]) return;
        seen[code] = true;
        pageQueue.push({
          code: code,
          title: el.dataset.title || code,
          sub: el.dataset.sub || '',
          cover: el.dataset.cover || DEFAULT_COVER,
          url: el.dataset.url || ('/archives/items/' + code + '/')
        });
      });

      if (pageQueue.length) {
        queue = pageQueue;
        try { sessionStorage.setItem('tm_last_queue', JSON.stringify(queue.slice(0, 30))); } catch (e) {}
        return;
      }

      try {
        var stored = JSON.parse(sessionStorage.getItem('tm_last_queue') || '[]');
        if (Array.isArray(stored) && stored.length) {
          queue = stored.map(function (t) {
            return {
              code: t.code,
              title: t.title || t.code,
              sub: t.sub || '',
              cover: t.cover || DEFAULT_COVER,
              url: t.url || ('/archives/items/' + t.code + '/')
            };
          });
          return;
        }
      } catch (e) {}

      if (!fallbackQueueFetched) {
        fallbackQueueFetched = true;
        fetch('/api/items/?limit=15')
          .then(function (r) { return r.ok ? r.json() : null; })
          .then(function (data) {
            var rows = Array.isArray(data) ? data : (data && data.results ? data.results : []);
            if (!rows.length) return;
            queue = rows.map(function (it) {
              var code = it.code || it.public_id;
              return {
                code: code,
                title: it.title || code,
                sub: it.location || '',
                cover: it.cover || it.cover_image || DEFAULT_COVER,
                url: '/archives/items/' + (it.public_id || code) + '/'
              };
            });
            try { sessionStorage.setItem('tm_last_queue', JSON.stringify(queue.slice(0, 30))); } catch (e) {}
            renderQueue();
          })
          .catch(function () {});
      }
    }

    function updatePlayingIndicators() {
      var isPlaying = !audio.paused && !!currentCode;
      playBtns.forEach(function (btn) {
        btn.innerHTML = isPlaying ? ICON_PAUSE : ICON_PLAY;
      });
      document.querySelectorAll('[data-stream-play]').forEach(function (el) {
        var active = el.dataset.code === currentCode && isPlaying;
        el.classList.toggle('is-playing', active);
        var card = el.closest('.tm-poster-card, .tm-album-card, .tm-track-row, .tm-card');
        if (card) card.classList.toggle('is-playing', active);
      });
    }

    function renderMeta(track) {
      if (!track) return;
      var coverSrc = track.cover || '/static/telemeta/images/covers/fonds.jpg';
      if (coverEl) {
        coverEl.src = coverSrc;
        coverEl.style.display = 'block';
      }
      if (miniCoverEl) {
        miniCoverEl.src = coverSrc;
      }
      if (titleEl) {
        titleEl.textContent = track.title;
        titleEl.href = track.url;
      }
      if (miniTitleEl) {
        miniTitleEl.textContent = track.title;
        miniTitleEl.href = track.url;
      }
      if (subEl) subEl.textContent = track.sub || track.code;
      if (workbenchLink) {
        workbenchLink.href = track.url;
        workbenchLink.style.display = 'inline-flex';
      }
      try { sessionStorage.setItem('tm_last_track', JSON.stringify(track)); } catch (e) {}
    }

    function playSafe() {
      wantPause = false;
      if (pendingPlay) return;
      var p = audio.play();
      if (p && typeof p.then === 'function') {
        pendingPlay = p;
        p.then(function () {
          pendingPlay = null;
          if (wantPause) { wantPause = false; audio.pause(); return; }
          if (statusEl) statusEl.textContent = '';
          updatePlayingIndicators();
        }).catch(function (err) {
          pendingPlay = null;
          if (err && err.name === 'AbortError' && wantPause) { wantPause = false; return; }
          if (statusEl) statusEl.textContent = 'Ready — click Play';
        });
      }
    }

    function pauseSafe() {
      if (pendingPlay) wantPause = true;
      else audio.pause();
    }

    function loadAndPlay(track, autoPlay) {
      if (!track || !track.code) return;
      if (currentCode === track.code && blobUrl) {
        if (autoPlay) {
          if (audio.paused) playSafe();
          else pauseSafe();
        }
        return;
      }
      currentCode = track.code;
      currentIndex = queue.findIndex(function (t) { return t.code === track.code; });
      renderMeta(track);
      dock.classList.add('is-active');
      if (typeof renderQueue === 'function') renderQueue();
      if (statusEl) statusEl.textContent = 'Buffering…';
      pauseSafe();

      var mp3Url = '/api/items/' + encodeURIComponent(track.code) + '/audio/?format=mp3&blob=1';
      var wavUrl = '/api/items/' + encodeURIComponent(track.code) + '/audio/?format=wav&blob=1';

      function fetchBuf(u, mime) {
        return fetch(u, { credentials: 'same-origin' })
          .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.arrayBuffer(); })
          .then(function (buf) { return new Blob([buf], { type: mime }); });
      }

      fetchBuf(mp3Url, 'audio/mpeg')
        .catch(function () { return fetchBuf(wavUrl, 'audio/wav'); })
        .then(function (blob) {
          if (currentCode !== track.code) return;
          if (blobUrl) { try { URL.revokeObjectURL(blobUrl); } catch (e) {} }
          blobUrl = URL.createObjectURL(blob);
          audio.src = blobUrl;
          audio.load();
          if (statusEl) statusEl.textContent = '';
          if (autoPlay) playSafe();
        })
        .catch(function () {
          if (statusEl) statusEl.textContent = 'Stream unavailable';
        });
    }

    // Bind global click delegation for any [data-stream-play] button
    document.addEventListener('click', function (ev) {
      var btn = ev.target.closest('[data-stream-play]');
      if (!btn) return;
      ev.preventDefault();
      ev.stopPropagation();
      buildQueue();
      var track = {
        code: btn.dataset.code,
        title: btn.dataset.title || btn.dataset.code,
        sub: btn.dataset.sub || '',
        cover: btn.dataset.cover || '',
        url: btn.dataset.url || ('/archives/items/' + btn.dataset.code + '/')
      };
      loadAndPlay(track, true);
    });

    playBtns.forEach(function (btn) {
      btn.addEventListener('click', function () {
        if (!currentCode) {
          buildQueue();
          if (queue.length) loadAndPlay(queue[0], true);
          return;
        }
        if (audio.paused && !pendingPlay) playSafe();
        else pauseSafe();
      });
    });
    prevBtns.forEach(function (btn) {
      btn.addEventListener('click', function () {
        buildQueue();
        if (!queue.length) return;
        var idx = currentIndex > 0 ? currentIndex - 1 : queue.length - 1;
        loadAndPlay(queue[idx], true);
      });
    });
    nextBtns.forEach(function (btn) {
      btn.addEventListener('click', function () {
        buildQueue();
        if (!queue.length) return;
        var idx = (currentIndex >= 0 && currentIndex < queue.length - 1) ? currentIndex + 1 : 0;
        loadAndPlay(queue[idx], true);
      });
    });

    if (seekEl) {
      seekEl.addEventListener('input', function () { seeking = true; });
      seekEl.addEventListener('change', function () {
        if (isFinite(audio.duration) && audio.duration > 0) {
          audio.currentTime = (parseFloat(seekEl.value) / 1000) * audio.duration;
        }
        seeking = false;
      });
    }
    if (volEl) {
      volEl.addEventListener('input', function () {
        audio.volume = parseFloat(volEl.value);
        audio.muted = false;
        if (muteBtn) muteBtn.innerHTML = ICON_VOL;
      });
    }
    if (muteBtn) {
      muteBtn.addEventListener('click', function () {
        audio.muted = !audio.muted;
        muteBtn.innerHTML = audio.muted ? ICON_MUTE : ICON_VOL;
      });
    }

    // Concept B Floating Studio Waveform Canvas (interactive golden waveform scrubber)
    var waveCanvas = document.getElementById('tm-dock-waveform');
    var waveBars = [];
    for (var wb = 0; wb < 76; wb++) {
      // Deterministic acoustic envelope shape (natural studio waveform profile)
      var env = Math.sin((wb / 75) * Math.PI);
      var h = 0.16 + 0.78 * env * (0.35 + 0.65 * Math.abs(Math.sin(wb * 0.73) * Math.cos(wb * 0.31) + 0.35 * Math.sin(wb * 1.9)));
      waveBars.push(Math.min(1, Math.max(0.12, h)));
    }
    function drawDockWaveform(progress) {
      if (!waveCanvas) return;
      var ctx = waveCanvas.getContext('2d');
      var w = waveCanvas.width;
      var h = waveCanvas.height;
      ctx.clearRect(0, 0, w, h);
      var n = waveBars.length;
      var step = w / n;
      var barW = Math.max(1.5, step - 1.6);
      var mid = h / 2;
      var p = Math.max(0, Math.min(1, isFinite(progress) ? progress : 0));
      var playX = p * w;

      for (var i = 0; i < n; i++) {
        var x = i * step + 0.5;
        var bh = Math.max(3, waveBars[i] * (h - 4));
        var played = x <= playX;
        ctx.fillStyle = played ? '#e8b04f' : 'rgba(148, 163, 184, 0.32)';
        ctx.fillRect(x, mid - bh / 2, barW, bh);
      }
      if (p > 0) {
        ctx.fillStyle = '#ffffff';
        ctx.fillRect(Math.max(0, playX - 1), 2, 2, h - 4);
      }
    }
    drawDockWaveform(0);

    if (waveCanvas) {
      waveCanvas.addEventListener('click', function (ev) {
        var rect = waveCanvas.getBoundingClientRect();
        var frac = Math.max(0, Math.min(1, (ev.clientX - rect.left) / rect.width));
        if (isFinite(audio.duration) && audio.duration > 0) {
          audio.currentTime = frac * audio.duration;
          drawDockWaveform(frac);
        }
      });
    }

    audio.addEventListener('timeupdate', function () {
      if (curEl) curEl.textContent = fmt(audio.currentTime);
      if (durEl && isFinite(audio.duration)) durEl.textContent = fmt(audio.duration);
      if (isFinite(audio.duration) && audio.duration > 0) {
        var frac = audio.currentTime / audio.duration;
        drawDockWaveform(frac);
        if (seekEl && !seeking) seekEl.value = Math.round(frac * 1000);
      }
    });
    audio.addEventListener('loadedmetadata', function () {
      if (durEl && isFinite(audio.duration)) durEl.textContent = fmt(audio.duration);
      drawDockWaveform(0);
    });
    audio.addEventListener('play', updatePlayingIndicators);
    audio.addEventListener('pause', updatePlayingIndicators);
    audio.addEventListener('ended', function () {
      updatePlayingIndicators();
      buildQueue();
      if (queue.length > 1 && currentIndex >= 0 && currentIndex < queue.length - 1) {
        loadAndPlay(queue[currentIndex + 1], true);
      }
    });

    var queueDrawer = document.getElementById('tm-queue-drawer');
    var queueListEl = document.querySelector('[data-queue-list]');
    var queueCountEl = document.querySelector('[data-queue-count]');

    function escapeHtml(s) {
      return String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    }

    function renderQueue() {
      if (queueCountEl) queueCountEl.textContent = String(queue.length);
      if (!queueListEl) return;
      if (!queue.length) {
        queueListEl.innerHTML = '<div style="padding:1.25rem; font-size:0.82rem; color:#94a3b8;">No playable tracks on this page yet.</div>';
        return;
      }
      var html = '';
      queue.forEach(function (t, i) {
        var active = t.code === currentCode ? ' is-active' : '';
        var idxStr = String(i + 1).padStart(2, '0') + ' /';
        var cover = t.cover || DEFAULT_COVER;
        html += '<button type="button" class="tm-queue-item' + active + '" data-queue-idx="' + i + '">' +
          '<span class="tm-cb-idx" style="font-size:0.75rem; min-width:1.65rem; flex-shrink:0;">' + idxStr + '</span>' +
          '<img class="tm-queue-thumb" data-tm-src="' + escapeHtml(cover) + '" alt="">' +
          '<div style="min-width:0; flex:1;">' +
            '<div style="font-size:0.82rem; font-weight:650; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">' + escapeHtml(t.title) + '</div>' +
            '<div style="font-size:0.71rem; color:#94a3b8; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">' + escapeHtml(t.sub || t.code) + '</div>' +
          '</div>' +
          (t.code === currentCode ? '<span style="font-size:0.68rem; color:#efb954; font-weight:700; flex-shrink:0;">NOW</span>' : '') +
        '</button>';
      });
      queueListEl.innerHTML = html;
      hydrateImages(queueListEl);
      queueListEl.querySelectorAll('[data-queue-idx]').forEach(function (btn) {
        btn.addEventListener('click', function () {
          var idx = parseInt(btn.dataset.queueIdx, 10);
          if (queue[idx]) loadAndPlay(queue[idx], true);
        });
      });
    }

    // Bind Player Dock Hide / Show toggle (delegated so swapped DOM always works)
    try {
      if (localStorage.getItem('tm_dock_hidden') === '1') {
        document.body.classList.add('tm-dock-hidden');
      }
    } catch (e) {}

    document.addEventListener('click', function (ev) {
      if (ev.target.closest('[data-dock-toggle]')) {
        var hidden = document.body.classList.toggle('tm-dock-hidden');
        if (hidden && queueDrawer) queueDrawer.classList.remove('is-open');
        try { localStorage.setItem('tm_dock_hidden', hidden ? '1' : '0'); } catch (e) {}
        return;
      }
      if (ev.target.closest('[data-queue-toggle]')) {
        buildQueue();
        renderQueue();
        if (queueDrawer) queueDrawer.classList.toggle('is-open');
      }
    });

    // Expose queue/player refresh hooks for PJAX soft navigation
    window.__tmAfterPjax = function () {
      buildQueue();
      renderQueue();
      updatePlayingIndicators();
    };

    // Restore last played track metadata into the dock on page load (idle)
    buildQueue();
    try {
      var saved = JSON.parse(sessionStorage.getItem('tm_last_track') || 'null');
      if (saved && saved.code) {
        renderMeta(saved);
        currentCode = saved.code;
        dock.classList.add('is-active');
      }
    } catch (e) {}
    renderQueue();
  });
})();


/* Hamburger Sidebar Hide/Show, Theme Toggle, Idempotent Page Widgets & Zero-Flash PJAX Navigation */
(function () {
  'use strict';

  function syncThemeLabels() {
    var isLight = document.body.classList.contains('tm-theme-light');
    document.querySelectorAll('[data-theme-label]').forEach(function (el) {
      el.textContent = isLight ? 'Switch to Midnight Studio' : 'Switch to Light Gallery';
    });
  }

  function initPageWidgets() {
    // 1. Featured Hero Slider (Continuous smooth cross-fade + progress bar)
    document.querySelectorAll('[data-hero-slider]').forEach(function (slider) {
      if (slider.dataset.tmBound === '1') return;
      slider.dataset.tmBound = '1';
      var slides = Array.prototype.slice.call(slider.querySelectorAll('[data-hero-slide]'));
      var dots = Array.prototype.slice.call(slider.querySelectorAll('[data-hero-dot]'));
      var prevBtn = slider.querySelector('[data-hero-prev]');
      var nextBtn = slider.querySelector('[data-hero-next]');
      if (slides.length <= 1) return;

      var idx = 0;
      var timer = null;
      var INTERVAL_MS = 5500;

      function restartDotProgress(activeDot) {
        dots.forEach(function (d) { d.classList.remove('is-progressing'); });
        if (activeDot) {
          void activeDot.offsetWidth;
          activeDot.classList.add('is-progressing');
        }
      }

      function goTo(n) {
        idx = (n + slides.length) % slides.length;
        slides.forEach(function (s, i) { s.classList.toggle('is-active', i === idx); });
        dots.forEach(function (d, i) { d.classList.toggle('is-active', i === idx); });
        restartDotProgress(dots[idx]);
      }

      function startAuto() {
        stopAuto();
        restartDotProgress(dots[idx]);
        timer = window.setInterval(function () {
          if (!document.body.contains(slider)) { stopAuto(); return; }
          goTo(idx + 1);
        }, INTERVAL_MS);
      }

      function stopAuto() {
        if (timer) { window.clearInterval(timer); timer = null; }
      }

      if (prevBtn) prevBtn.addEventListener('click', function () { goTo(idx - 1); startAuto(); });
      if (nextBtn) nextBtn.addEventListener('click', function () { goTo(idx + 1); startAuto(); });
      dots.forEach(function (d, i) {
        d.addEventListener('click', function () { goTo(i); startAuto(); });
      });

      document.addEventListener('visibilitychange', function () {
        if (document.hidden) stopAuto();
        else if (document.body.contains(slider)) startAuto();
      });

      startAuto();
    });

    // 2. Left / Right Scrolling on Collections & Archive Shelves
    document.querySelectorAll('[data-shelf-wrap]').forEach(function (wrap) {
      if (wrap.dataset.tmBound === '1') return;
      wrap.dataset.tmBound = '1';
      var shelf = wrap.querySelector('[data-shelf]');
      var prev = wrap.querySelector('[data-shelf-prev]');
      var next = wrap.querySelector('[data-shelf-next]');
      if (!shelf) return;

      function scrollShelf(dir) {
        var step = Math.max(260, Math.floor(shelf.clientWidth * 0.78));
        shelf.scrollBy({ left: dir * step, behavior: 'smooth' });
      }

      if (prev) prev.addEventListener('click', function () { scrollShelf(-1); });
      if (next) next.addEventListener('click', function () { scrollShelf(1); });
    });

    // 3. Interactive Tab Containers (Item Inspector, Profile, Ethnomusicology Wiki)
    document.querySelectorAll('[data-ui-tabs]').forEach(function (tabBar) {
      if (tabBar.dataset.tmBound === '1') return;
      tabBar.dataset.tmBound = '1';
      var btns = Array.prototype.slice.call(tabBar.querySelectorAll('[data-tab-btn]'));
      var switchTimer = null;
      btns.forEach(function (btn) {
        btn.addEventListener('click', function () {
          if (btn.classList.contains('is-active')) return;
          var target = btn.dataset.tabBtn;
          btns.forEach(function (b) { b.classList.toggle('is-active', b === btn); });
          var parent = tabBar.parentElement || document;
          var panes = Array.prototype.slice.call(parent.querySelectorAll('[data-tab-pane]'));
          var current = panes.find(function (p) { return p.classList.contains('is-active'); });
          var next = panes.find(function (p) { return p.dataset.tabPane === target; });
          if (switchTimer) {
            window.clearTimeout(switchTimer);
            switchTimer = null;
          }
          if (!current || !next) {
            panes.forEach(function (p) {
              p.classList.remove('is-tab-leaving');
              p.classList.toggle('is-active', p.dataset.tabPane === target);
            });
            return;
          }
          panes.forEach(function (p) {
            if (p !== current) p.classList.remove('is-tab-leaving', 'is-active');
          });
          current.classList.remove('is-active');
          current.classList.add('is-tab-leaving');
          switchTimer = window.setTimeout(function () {
            current.classList.remove('is-tab-leaving');
            next.classList.add('is-active');
            switchTimer = null;
          }, 220);
        });
      });
    });
  }

  function boot() {
    // 1. Theme initialization + delegated toggle listener
    try {
      if (localStorage.getItem('tm_ui_theme') === 'light') {
        document.body.classList.add('tm-theme-light');
        document.documentElement.classList.add('tm-light-init');
      }
    } catch (e) {}
    syncThemeLabels();

    document.addEventListener('click', function (ev) {
      if (ev.target.closest('[data-theme-toggle]')) {
        var isLight = document.body.classList.toggle('tm-theme-light');
        document.documentElement.classList.toggle('tm-light-init', isLight);
        try { localStorage.setItem('tm_ui_theme', isLight ? 'light' : 'dark'); } catch (e) {}
        syncThemeLabels();
      }
    });

    // 2. Left Sidebar Hamburger Hide / Show
    var toggleBtn = document.querySelector('[data-sidebar-toggle]');
    var backdrop = document.querySelector('[data-sidebar-backdrop]');
    var isMobile = function () { return window.innerWidth <= 960; };

    try {
      if (!isMobile() && localStorage.getItem('tm_sidebar_collapsed') === '1') {
        document.body.classList.add('tm-sidebar-collapsed');
        if (toggleBtn) toggleBtn.setAttribute('aria-expanded', 'false');
      }
    } catch (e) {}

    if (toggleBtn) {
      toggleBtn.addEventListener('click', function () {
        if (isMobile()) {
          var open = document.body.classList.toggle('tm-sidebar-open');
          toggleBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
        } else {
          var collapsed = document.body.classList.toggle('tm-sidebar-collapsed');
          toggleBtn.setAttribute('aria-expanded', collapsed ? 'false' : 'true');
          try { localStorage.setItem('tm_sidebar_collapsed', collapsed ? '1' : '0'); } catch (e) {}
        }
      });
    }

    if (backdrop) {
      backdrop.addEventListener('click', function () {
        document.body.classList.remove('tm-sidebar-open');
        if (toggleBtn) toggleBtn.setAttribute('aria-expanded', 'false');
      });
    }

    document.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape' && document.body.classList.contains('tm-sidebar-open')) {
        document.body.classList.remove('tm-sidebar-open');
      }
    });

    initPageWidgets();

    // 3. Zero-Flash PJAX Soft Navigation + 2-Stage Crossfade + Hover Prefetch + Inline Scripts
    var SKIP_PREFIXES = ['/admin', '/login', '/logout', '/accounts', '/oai'];
    function isSkippedPath(path) {
      if (!path) return false;
      if (path.indexOf('/admin/instruments/') === 0) return false;
      return SKIP_PREFIXES.some(function (p) { return path.indexOf(p) === 0; });
    }
    var pjaxAbort = null;
    var prefetchCache = new Map();
    var PREFETCH_TTL = 30000;
    var PREFETCH_MAX = 20;
    var hoverTimer = null;

    function normalizeKey(href) {
      try {
        var u = new URL(href, window.location.href);
        return u.pathname + u.search;
      } catch (e) {
        return href;
      }
    }

    var inFlight = new Map();

    function shouldIntercept(anchor) {
      if (!anchor || anchor.hasAttribute('download') || anchor.hasAttribute('data-no-pjax')) return null;
      if (anchor.target && anchor.target !== '_self') return null;
      var rawHref = anchor.getAttribute('href') || '';
      if (!rawHref || rawHref.charAt(0) === '#' || rawHref.indexOf('mailto:') === 0 || rawHref.indexOf('javascript:') === 0 || rawHref.indexOf('tel:') === 0) return null;

      // Root-relative links (/wiki/, /geo/, /archives/items/, etc.): never rely on window.location.origin
      // because sandboxed/proxied preview iframes may expose mismatched or opaque origins.
      if (rawHref.charAt(0) === '/' && rawHref.charAt(1) !== '/') {
        var pathPart = rawHref.split('#')[0].split('?')[0];
        if (isSkippedPath(pathPart)) return null;
        if (pathPart === window.location.pathname && rawHref.indexOf('#') !== -1 && rawHref.split('?')[0] === rawHref.split('#')[0]) return null;
        return rawHref;
      }

      var url;
      try { url = new URL(anchor.href, window.location.href); } catch (e) { return null; }
      if (url.origin !== window.location.origin) return null;
      if (isSkippedPath(url.pathname)) return null;
      if (url.pathname === window.location.pathname && url.search === window.location.search && url.hash) return null;
      return url.pathname + url.search + url.hash;
    }

    function runInlineScripts(container) {
      var scripts = Array.prototype.slice.call(container.querySelectorAll('script'));
      scripts.forEach(function (oldScript) {
        var stype = (oldScript.getAttribute('type') || '').toLowerCase();
        if (stype && stype !== 'text/javascript' && stype !== 'application/javascript' && stype !== 'module') {
          return;
        }
        var fresh = document.createElement('script');
        Array.prototype.slice.call(oldScript.attributes).forEach(function (attr) {
          fresh.setAttribute(attr.name, attr.value);
        });
        fresh.textContent = oldScript.textContent;
        if (oldScript.parentNode) {
          oldScript.parentNode.replaceChild(fresh, oldScript);
        }
      });
    }

    function storePrefetch(key, html, finalUrl) {
      if (prefetchCache.size >= PREFETCH_MAX) {
        var oldestKey = prefetchCache.keys().next().value;
        if (oldestKey !== undefined) prefetchCache.delete(oldestKey);
      }
      prefetchCache.set(key, { html: html, finalUrl: finalUrl, ts: Date.now() });
    }

    function isHtmlResponse(res) {
      var ct = (res.headers.get('content-type') || '').toLowerCase();
      return !ct || ct.indexOf('text/html') !== -1;
    }

    function applyPjaxPayload(payload, push, main) {
      var doc = new DOMParser().parseFromString(payload.html, 'text/html');
      var newMain = doc.querySelector('.tm-main');
      if (!newMain) {
        window.location.href = payload.url;
        return;
      }

      var parsedFinal;
      try { parsedFinal = new URL(payload.url, window.location.href); } catch (e) { parsedFinal = null; }
      if (parsedFinal && isSkippedPath(parsedFinal.pathname)) {
        window.location.href = payload.url;
        return;
      }

      main.classList.remove('is-leaving');
      main.classList.add('is-entering');
      main.innerHTML = newMain.innerHTML;
      if (window.tmHydrateImages) window.tmHydrateImages(main);
      if (doc.title) document.title = doc.title;

      var curNav = document.querySelector('.tm-side-nav');
      var newNav = doc.querySelector('.tm-side-nav');
      if (curNav && newNav) curNav.innerHTML = newNav.innerHTML;

      var curProf = document.querySelector('.tm-side-profile');
      var newProf = doc.querySelector('.tm-side-profile');
      if (curProf && newProf) {
        curProf.replaceWith(newProf);
        if (window.tmHydrateImages) window.tmHydrateImages(document.querySelector('.tm-side-profile'));
      }

      var curTopR = document.querySelector('.tm-topbar-right');
      var newTopR = doc.querySelector('.tm-topbar-right');
      if (curTopR && newTopR) {
        curTopR.innerHTML = newTopR.innerHTML;
        if (window.tmHydrateImages) window.tmHydrateImages(curTopR);
        syncThemeLabels();
      }

      if (push) {
        var relUrl = parsedFinal ? (parsedFinal.pathname + parsedFinal.search + parsedFinal.hash) : payload.url;
        try {
          window.history.pushState({ pjax: true }, '', relUrl);
        } catch (e) {}
      }

      document.body.classList.remove('tm-sidebar-open');
      window.scrollTo(0, 0);

      // Re-run inline scripts (e.g. Geo Atlas Natural Earth map & API JSON inspector)
      runInlineScripts(main);
      initPageWidgets();
      if (window.__tmAfterPjax) window.__tmAfterPjax();
      document.dispatchEvent(new CustomEvent('telemeta:pjax-loaded', { detail: { url: payload.url } }));

      void main.offsetWidth;
      window.requestAnimationFrame(function () {
        window.requestAnimationFrame(function () {
          main.classList.remove('is-entering');
        });
      });
    }

    function fetchHtml(targetHref, cacheKey, signal) {
      var opts = {
        credentials: 'same-origin',
        headers: { 'X-Requested-With': 'TelemetaPJAX', 'Accept': 'text/html,application/xhtml+xml' }
      };
      if (signal) opts.signal = signal;
      var p = fetch(targetHref, opts)
        .then(function (res) {
          if (!res.ok || !isHtmlResponse(res)) {
            return { redirect: res.url || targetHref };
          }
          var finalUrl = res.url || targetHref;
          var parsedFinal = null;
          try { parsedFinal = new URL(finalUrl, window.location.href); } catch (e) {}
          if (parsedFinal && isSkippedPath(parsedFinal.pathname)) {
            return { redirect: finalUrl };
          }
          return res.text().then(function (html) {
            storePrefetch(cacheKey, html, finalUrl);
            return { html: html, url: finalUrl };
          });
        })
        .finally(function () {
          inFlight.delete(cacheKey);
        });
      inFlight.set(cacheKey, p);
      return p;
    }

    function pjaxNavigate(href, push) {
      var main = document.querySelector('.tm-main');
      if (!main || !window.fetch || !window.DOMParser) {
        window.location.href = href;
        return;
      }

      if (pjaxAbort) { try { pjaxAbort.abort(); } catch (e) {} }
      var cacheKey = normalizeKey(href);
      var skipCache = href.indexOf('refresh=1') !== -1;
      var cached = prefetchCache.get(cacheKey);

      main.classList.remove('is-entering');
      main.classList.add('is-leaving');
      var fadeWait = new Promise(function (resolve) { window.setTimeout(resolve, 370); });

      var dataPromise;
      if (!skipCache && cached && (Date.now() - cached.ts) < PREFETCH_TTL) {
        dataPromise = Promise.resolve({ html: cached.html, url: cached.finalUrl });
      } else {
        var pending = (!skipCache && inFlight.get(cacheKey)) || null;
        if (pending) {
          dataPromise = pending;
        } else {
          pjaxAbort = window.AbortController ? new AbortController() : null;
          dataPromise = fetchHtml(href, cacheKey, pjaxAbort ? pjaxAbort.signal : null);
        }
      }

      Promise.all([fadeWait, dataPromise])
        .then(function (results) {
          var payload = results[1];
          if (!payload) {
            main.classList.remove('is-leaving', 'is-entering');
            return;
          }
          if (payload.redirect) {
            window.location.href = payload.redirect;
            return;
          }
          applyPjaxPayload(payload, push, main);
        })
        .catch(function (err) {
          if (err && err.name === 'AbortError') return;
          main.classList.remove('is-leaving', 'is-entering');
          window.location.href = href;
        });
    }

    // Expose globally so interactive SVG widgets (e.g. Geo Atlas map) navigate smoothly
    window.tmPjaxNavigate = function (href) { pjaxNavigate(href, true); };

    // Hover prefetching (debounced 60ms) with in-flight deduplication
    document.addEventListener('pointerover', function (ev) {
      var anchor = ev.target.closest('a[href]');
      if (!anchor || anchor.hasAttribute('data-no-prefetch')) return;
      var targetHref = shouldIntercept(anchor);
      if (!targetHref || targetHref.indexOf('refresh=1') !== -1) return;
      var key = normalizeKey(targetHref);
      var existing = prefetchCache.get(key);
      if ((existing && (Date.now() - existing.ts) < PREFETCH_TTL) || inFlight.has(key)) return;
      if (hoverTimer) window.clearTimeout(hoverTimer);
      hoverTimer = window.setTimeout(function () {
        if (!window.fetch || inFlight.has(key)) return;
        fetchHtml(targetHref, key, null).catch(function () {});
      }, 60);
    }, { passive: true });

    // Capture-phase click interception with stopImmediatePropagation so outer preview-pane
    // click bridges cannot hijack internal <a> clicks and trigger a full iframe reload.
    document.addEventListener('click', function (ev) {
      if (ev.button !== 0) return;
      if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return;
      var anchor = ev.target && ev.target.closest ? ev.target.closest('a[href]') : null;
      var targetHref = shouldIntercept(anchor);
      if (!targetHref) return;
      ev.preventDefault();
      ev.stopPropagation();
      ev.stopImmediatePropagation();
      pjaxNavigate(targetHref, true);
    }, true);

    document.addEventListener('submit', function (ev) {
      var form = ev.target;
      if (!form) return;
      var method = (form.method || 'get').toLowerCase();
      if (method === 'post') {
        prefetchCache.clear();
        return;
      }
      if (!form.matches('.tm-topbar-search, [data-pjax-form]')) return;
      var action = form.getAttribute('action') || window.location.pathname;
      var url = new URL(action, window.location.href);
      var params = new URLSearchParams(new FormData(form));
      url.search = params.toString();
      ev.preventDefault();
      pjaxNavigate(url.href, true);
    });

    window.addEventListener('popstate', function () {
      pjaxNavigate(window.location.href, false);
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})();
