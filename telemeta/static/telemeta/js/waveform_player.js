/**
 * Telemeta 2.0 — Ethnomusicology Audio Workbench
 * Features:
 * - True high-res STFT Log/Linear Spectrograms, Waveform Centroid, Waveform Simple, Pitch(F0)/RMS
 * - Reliable HTTP Byte-Range HTML5 <audio> playback & seeking + Volume/Mute + Speed (0.25x-2.0x)
 * - Horizontal Zoom (1x, 2x, 4x, 8x) with pan/scroll
 * - A-B Region Loop for transcription
 * - Live hover cursor with exact timecode + Hz frequency readout on spectrograms
 * - Interactive Timecoded Marker CRUD
 */
(function () {
  'use strict';

  function formatTime(sec, showTenths) {
    if (!isFinite(sec) || sec < 0) return showTenths ? '00:00.0' : '00:00';
    var m = Math.floor(sec / 60);
    var s = Math.floor(sec % 60);
    var base = String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0');
    if (showTenths) {
      var tenths = Math.floor((sec - Math.floor(sec)) * 10);
      return base + '.' + tenths;
    }
    return base;
  }

  function getCookie(name) {
    var v = document.cookie.match('(^|;)\\s*' + name + '\\s*=\\s*([^;]+)');
    return v ? v.pop() : '';
  }

  function escapeHtml(s) {
    return String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  var NOTE_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'];
  function hzToNoteCents(freq, a4Ref) {
    if (!freq || freq <= 20) return '';
    var ref = parseFloat(a4Ref || 440) || 440;
    var midiFloat = 69 + 12 * Math.log2(freq / ref);
    var midiNear = Math.round(midiFloat);
    var cents = Math.round((midiFloat - midiNear) * 100);
    var note = NOTE_NAMES[((midiNear % 12) + 12) % 12];
    var oct = Math.floor(midiNear / 12) - 1;
    return note + oct + ' ' + (cents >= 0 ? '+' : '') + cents + '¢';
  }

  function initWorkbench(root) {
    var itemCode = root.dataset.itemCode;
    var grapherBase = root.dataset.grapherBase; // /archives/items/<code>/grapher/
    var audio = root.querySelector('audio.tm-native-audio');
    var scrollWrap = root.querySelector('.tm-viz-scroll');
    var stage = root.querySelector('.tm-viz-stage');
    var imgTopEl = root.querySelector('.tm-viz-img-top');
    var imgEl = root.querySelector('.tm-viz-img');
    var overlay = root.querySelector('.tm-viz-overlay');
    var hoverReadout = root.querySelector('.tm-hover-readout');
    var statusEl = root.querySelector('.tm-player-status');

    var playBtn = root.querySelector('[data-action="play"]');
    var rewindBtn = root.querySelector('[data-action="rewind"]');
    var backBtn = root.querySelector('[data-action="back5"]');
    var fwdBtn = root.querySelector('[data-action="fwd5"]');
    var timeEl = root.querySelector('.tm-time');
    var speedSel = root.querySelector('.tm-speed-select');
    var volRange = root.querySelector('.tm-vol-range');
    var muteBtn = root.querySelector('[data-action="mute"]');

    var zoomOutBtn = root.querySelector('[data-action="zoom-out"]');
    var zoomInBtn = root.querySelector('[data-action="zoom-in"]');
    var zoomResetBtn = root.querySelector('[data-action="zoom-reset"]');
    var zoomLabel = root.querySelector('.tm-zoom-label');

    var setABtn = root.querySelector('[data-action="set-a"]');
    var setBBtn = root.querySelector('[data-action="set-b"]');
    var loopBtn = root.querySelector('[data-action="toggle-loop"]');
    var clearLoopBtn = root.querySelector('[data-action="clear-loop"]');
    var loopReadout = root.querySelector('.tm-loop-readout');

    var grapherBtns = root.querySelectorAll('[data-grapher]');
    var runDspBtn = root.querySelector('[data-run-dsp]');
    var exportPngLink = root.querySelector('[data-export-png]');
    var specFmaxSel = root.querySelector('[data-spec-fmax]');
    var specDbSel = root.querySelector('[data-spec-db]');
    var specWinSel = root.querySelector('[data-spec-win]');
    var specA4Sel = root.querySelector('[data-spec-a4]');
    var dspPanel = document.querySelector('[data-dsp-panel]');
    var markersBar = root.querySelector('.tm-markers-list');
    var annotationsList = document.querySelector('[data-annotations-list]');
    var addMarkerForm = root.querySelector('[data-add-marker-form]');
    var markerTimeInput = root.querySelector('[data-marker-time-input]');
    var usePlayheadBtn = root.querySelector('[data-use-playhead]');

    var markers = [];
    try {
      markers = JSON.parse(root.dataset.markers || '[]');
    } catch (e) {
      markers = [];
    }

    var currentGrapher = 'dual_stacked';
    var zoom = 1;
    var knownDuration = 0;
    var nyquistHz = 11025;
    var loopA = null;
    var loopB = null;
    var loopEnabled = false;
    var rafId = null;

    function getSpecQuery() {
      var parts = [];
      if (specFmaxSel && specFmaxSel.value) parts.push('fmax=' + encodeURIComponent(specFmaxSel.value));
      if (specDbSel && specDbSel.value) parts.push('db=' + encodeURIComponent(specDbSel.value));
      if (specWinSel && specWinSel.value) parts.push('win=' + encodeURIComponent(specWinSel.value));
      if (specA4Sel && specA4Sel.value) parts.push('a4=' + encodeURIComponent(specA4Sel.value));
      return parts.length ? ('&' + parts.join('&')) : '';
    }

    function getEffectiveFmax() {
      if (specFmaxSel && specFmaxSel.value) {
        var v = parseFloat(specFmaxSel.value);
        if (isFinite(v) && v >= 500) return Math.min(nyquistHz, v);
      }
      return nyquistHz;
    }

    function getA4Ref() {
      return (specA4Sel && specA4Sel.value) ? parseFloat(specA4Sel.value) : 440;
    }

    function getDuration() {
      return (audio && isFinite(audio.duration) && audio.duration > 0) ? audio.duration : knownDuration;
    }

    function setStatus(msg) {
      if (statusEl) statusEl.textContent = msg || '';
    }

    function loadGrapher(gid) {
      currentGrapher = gid;
      grapherBtns.forEach(function (b) {
        b.classList.toggle('tm-btn-primary', b.dataset.grapher === gid);
      });
      if (!imgEl || !grapherBase) return;
      setStatus('Rendering ' + gid.replace(/_/g, ' ') + '...');
      imgEl.onload = function () { setStatus(''); drawOverlay(); };
      imgEl.onerror = function () { setStatus('Grapher image unavailable'); };

      var q = getSpecQuery();
      var targetGid = (gid === 'dual_stacked') ? 'spectrogram_log' : gid;
      if (exportPngLink) {
        exportPngLink.href = grapherBase + targetGid + '.png?w=1800&h=420' + q + '&download=1';
      }

      if (gid === 'dual_stacked' && imgTopEl) {
        imgTopEl.style.display = 'block';
        imgTopEl.src = grapherBase + 'waveform_centroid.png?w=1200&h=150';
        imgEl.style.height = '240px';
        imgEl.src = grapherBase + 'spectrogram_log.png?w=1200&h=240' + q;
      } else {
        if (imgTopEl) imgTopEl.style.display = 'none';
        imgEl.style.height = '280px';
        imgEl.src = grapherBase + gid + '.png?w=1200&h=280' + q;
      }
    }

    [specFmaxSel, specDbSel, specWinSel, specA4Sel].forEach(function (sel) {
      if (sel) sel.addEventListener('change', function () { loadGrapher(currentGrapher); });
    });

    function applyZoom() {
      if (stage) {
        stage.style.width = (zoom * 100) + '%';
      }
      if (zoomLabel) zoomLabel.textContent = zoom + '×';
      drawOverlay();
    }

    function updateLoopUi() {
      if (loopBtn) {
        loopBtn.classList.toggle('tm-btn-primary', loopEnabled);
        loopBtn.textContent = loopEnabled ? 'Loop ON' : 'Loop OFF';
      }
      if (loopReadout) {
        if (loopA !== null || loopB !== null) {
          var aTxt = loopA !== null ? formatTime(loopA, true) : '--';
          var bTxt = loopB !== null ? formatTime(loopB, true) : '--';
          loopReadout.textContent = 'A: ' + aTxt + ' → B: ' + bTxt;
        } else {
          loopReadout.textContent = '';
        }
      }
      drawOverlay();
    }

    function drawOverlay() {
      if (!overlay || !stage) return;
      var dpr = window.devicePixelRatio || 1;
      var rect = stage.getBoundingClientRect();
      var width = Math.max(300, Math.floor(rect.width));
      var height = Math.max(180, Math.floor(rect.height));
      if (overlay.width !== width * dpr || overlay.height !== height * dpr) {
        overlay.width = width * dpr;
        overlay.height = height * dpr;
      }
      var ctx = overlay.getContext('2d');
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, width, height);

      var dur = getDuration();
      var isSpec = (
        currentGrapher === 'spectrogram_log' ||
        currentGrapher === 'spectrogram_broadband' ||
        currentGrapher === 'spectrogram_praat' ||
        currentGrapher === 'spectrogram_linear'
      );
      var plotWidth = isSpec ? width * (1152 / 1200) : width;

      // Draw A-B loop shaded region
      if (dur && loopA !== null && loopB !== null && loopB > loopA) {
        var xA = (loopA / dur) * plotWidth;
        var xB = (loopB / dur) * plotWidth;
        ctx.fillStyle = loopEnabled ? 'rgba(56, 189, 248, 0.24)' : 'rgba(148, 163, 184, 0.16)';
        ctx.fillRect(xA, 0, xB - xA, height);
        ctx.strokeStyle = '#38bdf8';
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(xA, 0); ctx.lineTo(xA, height);
        ctx.moveTo(xB, 0); ctx.lineTo(xB, height);
        ctx.stroke();
      }

      // Draw semantic markers
      if (dur && markers.length) {
        markers.forEach(function (m) {
          var mx = (m.time / dur) * plotWidth;
          ctx.strokeStyle = '#fde047';
          ctx.lineWidth = 2;
          ctx.beginPath();
          ctx.moveTo(mx, 0);
          ctx.lineTo(mx, height);
          ctx.stroke();

          ctx.fillStyle = '#fde047';
          ctx.beginPath();
          ctx.arc(mx, 9, 4.5, 0, Math.PI * 2);
          ctx.fill();
        });
      }

      // Draw playhead and auto-follow when zoomed in
      if (dur && audio) {
        var px = (audio.currentTime / dur) * plotWidth;
        ctx.strokeStyle = '#ffffff';
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(px, 0);
        ctx.lineTo(px, height);
        ctx.stroke();

        if (zoom > 1 && scrollWrap && !audio.paused) {
          var viewLeft = scrollWrap.scrollLeft;
          var viewW = scrollWrap.clientWidth;
          if (px < viewLeft + 40 || px > viewLeft + viewW - 60) {
            scrollWrap.scrollLeft = Math.max(0, px - viewW * 0.3);
          }
        }
      }
    }

    function updateTimeDisplay() {
      var dur = getDuration();
      if (timeEl && audio) {
        timeEl.textContent = formatTime(audio.currentTime, true) + ' / ' + formatTime(dur, true);
      }
      if (loopEnabled && loopA !== null && loopB !== null && loopB > loopA && audio) {
        if (audio.currentTime >= loopB) {
          audio.currentTime = loopA;
        }
      }
      drawOverlay();
    }

    var ICON_PLAY = '<svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M8 5.14v14l11-7-11-7z"/></svg>';
    var ICON_PAUSE = '<svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/></svg>';
    var ICON_VOL = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/></svg>';
    var ICON_MUTE = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><line x1="23" y1="9" x2="17" y2="15"/><line x1="17" y1="9" x2="23" y2="15"/></svg>';

    var vuCanvas = root.querySelector('.tm-vu-meter');
    var audioCtx = null;
    var analyser = null;
    var vuData = null;
    var pendingPlay = null;
    var wantPause = false;
    var triedWavFallback = false;

    function ensureAnalyser() {
      if (analyser || !audio || !vuCanvas) return;
      try {
        var Ctx = window.AudioContext || window.webkitAudioContext;
        if (!Ctx) return;
        audioCtx = new Ctx();
        var srcNode = audioCtx.createMediaElementSource(audio);
        analyser = audioCtx.createAnalyser();
        analyser.fftSize = 256;
        srcNode.connect(analyser);
        analyser.connect(audioCtx.destination);
        vuData = new Uint8Array(analyser.frequencyBinCount);
      } catch (e) {
        analyser = null;
      }
    }

    function drawVuMeter() {
      if (!vuCanvas) return;
      var ctx = vuCanvas.getContext('2d');
      var w = vuCanvas.width;
      var h = vuCanvas.height;
      ctx.clearRect(0, 0, w, h);
      var level = 0;
      if (analyser && vuData && audio && !audio.paused) {
        analyser.getByteTimeDomainData(vuData);
        var sumSq = 0;
        for (var i = 0; i < vuData.length; i++) {
          var v = (vuData[i] - 128) / 128;
          sumSq += v * v;
        }
        level = Math.min(1, Math.sqrt(sumSq / vuData.length) * 3.2);
      }
      var bars = 12;
      var gap = 2;
      var bw = (w - gap * (bars + 1)) / bars;
      for (var b = 0; b < bars; b++) {
        var active = (b + 1) / bars <= level;
        ctx.fillStyle = active
          ? (b > 9 ? '#ef4444' : b > 6 ? '#f59e0b' : '#38bdf8')
          : 'rgba(255, 255, 255, 0.12)';
        ctx.fillRect(gap + b * (bw + gap), 3, bw, h - 6);
      }
    }

    function tick() {
      updateTimeDisplay();
      drawVuMeter();
      if (audio && !audio.paused) {
        rafId = window.requestAnimationFrame(tick);
      } else {
        rafId = null;
      }
    }

    var audioBlobUrl = null;
    var audioReadyPromise = null;

    function fetchBlobSource(url, mimeType) {
      return fetch(url, { credentials: 'same-origin' })
        .then(function (resp) {
          if (!resp.ok) throw new Error('HTTP ' + resp.status);
          return resp.arrayBuffer();
        })
        .then(function (buf) {
          if (audioBlobUrl) {
            try { URL.revokeObjectURL(audioBlobUrl); } catch (e) {}
          }
          var blob = new Blob([buf], { type: mimeType });
          audioBlobUrl = URL.createObjectURL(blob);
          audio.src = audioBlobUrl;
          audio.load();
          setStatus('');
          return true;
        });
    }

    function loadAudioBlob() {
      if (!audio) return Promise.resolve(false);
      var mp3Url = audio.dataset.audioUrl;
      var wavUrl = audio.dataset.audioWavUrl;
      if (!mp3Url && !wavUrl) return Promise.resolve(true);
      if (audioReadyPromise) return audioReadyPromise;
      setStatus('Loading audio...');
      audioReadyPromise = fetchBlobSource(mp3Url, 'audio/mpeg').catch(function () {
        if (wavUrl) {
          return fetchBlobSource(wavUrl, 'audio/wav');
        }
        throw new Error('Unable to fetch audio');
      }).catch(function (err) {
        audioReadyPromise = null;
        setStatus('Audio load error: ' + (err && err.message ? err.message : 'unavailable'));
        return false;
      });
      return audioReadyPromise;
    }

    function startAudioPlayback() {
      if (!audio || pendingPlay) return;
      ensureAnalyser();
      if (audioCtx && audioCtx.state === 'suspended') {
        audioCtx.resume().catch(function () {});
      }
      var p = audio.play();
      if (p && typeof p.then === 'function') {
        pendingPlay = p;
        p.then(function () {
          pendingPlay = null;
          if (wantPause) {
            wantPause = false;
            audio.pause();
            return;
          }
          setStatus('');
          if (!rafId) tick();
        }).catch(function (err) {
          pendingPlay = null;
          if (err && err.name === 'AbortError' && wantPause) {
            wantPause = false;
            return;
          }
          setStatus('Playback notice: ' + (err && err.message ? err.message : 'Unable to start audio'));
        });
      }
    }

    function playAudio() {
      if (!audio) return;
      wantPause = false;
      if (!audioBlobUrl && (audio.dataset.audioUrl || audio.dataset.audioWavUrl)) {
        loadAudioBlob().then(function (ok) {
          if (ok && !wantPause) startAudioPlayback();
        });
        return;
      }
      startAudioPlayback();
    }

    function pauseAudio() {
      if (!audio) return;
      if (pendingPlay) {
        wantPause = true;
      } else {
        audio.pause();
      }
    }

    function renderMarkers() {
      markers.sort(function (a, b) { return a.time - b.time; });
      if (markersBar) {
        var html = '<span style="font-size:0.8rem; color:#94a3b8; align-self:center;">Markers (' + markers.length + '):</span>';
        markers.forEach(function (m) {
          html += '<button type="button" class="tm-marker-chip" data-time="' + m.time + '">' +
            '<span>● ' + Number(m.time).toFixed(1) + 's</span>' +
            '<span>' + escapeHtml(m.title) + '</span></button>';
        });
        markersBar.innerHTML = html;
        markersBar.querySelectorAll('.tm-marker-chip').forEach(function (btn) {
          btn.addEventListener('click', function () {
            var t = parseFloat(btn.dataset.time);
            if (isFinite(t) && audio) {
              audio.currentTime = t;
              playAudio();
              updateTimeDisplay();
            }
          });
        });
      }

      if (annotationsList) {
        if (!markers.length) {
          annotationsList.innerHTML = '<p class="tm-meta">No annotations yet. Add one from the workbench above.</p>';
        } else {
          var ahtml = '';
          markers.forEach(function (m) {
            ahtml += '<div style="padding:0.55rem 0; border-bottom:1px solid var(--tm-border); display:flex; justify-content:space-between; gap:0.5rem; align-items:flex-start;">' +
              '<div><div style="font-weight:600; font-size:0.9rem;">' + escapeHtml(m.title) +
              ' <span class="tm-badge tm-badge-mono">' + Number(m.time).toFixed(1) + 's</span></div>' +
              (m.description ? '<div style="font-size:0.84rem; color:var(--tm-ink-muted); margin-top:0.2rem;">' + escapeHtml(m.description) + '</div>' : '') +
              '</div>' +
              (m.public_id ? '<button type="button" class="tm-btn tm-btn-sm" data-delete-marker="' + escapeHtml(m.public_id) + '" title="Delete marker">×</button>' : '') +
              '</div>';
          });
          annotationsList.innerHTML = ahtml;
          annotationsList.querySelectorAll('[data-delete-marker]').forEach(function (btn) {
            btn.addEventListener('click', function () {
              var mid = btn.dataset.deleteMarker;
              fetch('/api/items/' + encodeURIComponent(itemCode) + '/markers/' + encodeURIComponent(mid) + '/', {
                method: 'DELETE',
                headers: { 'X-CSRFToken': getCookie('csrftoken') }
              }).then(function (r) {
                if (r.ok) {
                  markers = markers.filter(function (x) { return x.public_id !== mid; });
                  renderMarkers();
                  drawOverlay();
                }
              });
            });
          });
        }
      }
    }

    function renderDspPanel(data) {
      if (!dspPanel || !data) return;
      var rows = [
        ['Duration', data.duration + ' s'],
        ['Sample Rate', data.samplerate + ' Hz'],
        ['Channels', data.channels],
        ['RMS Loudness', data.rms_db + ' dBFS'],
        ['Peak Level', data.peak_db + ' dBFS'],
        ['Spectral Centroid', data.spectral_centroid_hz + ' Hz'],
        ['Dominant Pitch (F0)', data.dominant_f0_hz ? (data.dominant_f0_hz + ' Hz (' + (data.dominant_note || '') + ')') : '—'],
        ['Detected Onsets', data.onset_count],
        ['Estimated Tempo', data.estimated_bpm ? (data.estimated_bpm + ' BPM') : '—']
      ];
      var html = '<dl class="tm-dl">';
      rows.forEach(function (pair) {
        html += '<dt>' + pair[0] + '</dt><dd><strong>' + pair[1] + '</strong></dd>';
      });
      html += '</dl>';
      dspPanel.innerHTML = html;
    }

    function loadDspAnalysis(method) {
      if (!itemCode) return;
      if (runDspBtn) runDspBtn.textContent = 'Analyzing...';
      fetch('/api/items/' + encodeURIComponent(itemCode) + '/analysis/', {
        method: method || 'GET',
        headers: { 'X-CSRFToken': getCookie('csrftoken') }
      })
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (data) {
          if (data) {
            if (data.duration) knownDuration = data.duration;
            if (data.nyquist_hz) nyquistHz = data.nyquist_hz;
            renderDspPanel(data);
            updateTimeDisplay();
          }
          if (runDspBtn) runDspBtn.textContent = '↻ Re-run DSP Analysis';
        })
        .catch(function () {
          if (runDspBtn) runDspBtn.textContent = '↻ Re-run DSP Analysis';
        });
    }

    // Transport bindings
    if (playBtn && audio) {
      playBtn.addEventListener('click', function () {
        if (audio.paused && !pendingPlay) playAudio();
        else pauseAudio();
      });
    }
    if (rewindBtn && audio) {
      rewindBtn.addEventListener('click', function () { audio.currentTime = 0; updateTimeDisplay(); });
    }
    if (backBtn && audio) {
      backBtn.addEventListener('click', function () { audio.currentTime = Math.max(0, audio.currentTime - 5); updateTimeDisplay(); });
    }
    if (fwdBtn && audio) {
      fwdBtn.addEventListener('click', function () { audio.currentTime = Math.min(getDuration() || 0, audio.currentTime + 5); updateTimeDisplay(); });
    }
    if (audio) {
      audio.addEventListener('play', function () {
        if (playBtn) playBtn.innerHTML = ICON_PAUSE;
        setStatus('');
        if (!rafId) tick();
      });
      audio.addEventListener('pause', function () {
        if (playBtn) playBtn.innerHTML = ICON_PLAY;
        updateTimeDisplay();
        drawVuMeter();
      });
      audio.addEventListener('ended', function () {
        if (playBtn) playBtn.innerHTML = ICON_PLAY;
        updateTimeDisplay();
        drawVuMeter();
      });
      audio.addEventListener('timeupdate', updateTimeDisplay);
      audio.addEventListener('loadedmetadata', updateTimeDisplay);
      audio.addEventListener('error', function () {
        if (!triedWavFallback && audio.dataset.fallbackWav) {
          triedWavFallback = true;
          audio.src = audio.dataset.fallbackWav;
          audio.load();
          return;
        }
        setStatus('Audio stream error — try Download');
      });
    }

    if (speedSel && audio) {
      speedSel.addEventListener('change', function () { audio.playbackRate = parseFloat(speedSel.value) || 1.0; });
    }
    if (volRange && audio) {
      volRange.addEventListener('input', function () {
        audio.volume = parseFloat(volRange.value);
        audio.muted = false;
        if (muteBtn) muteBtn.innerHTML = ICON_VOL;
      });
    }
    if (muteBtn && audio) {
      muteBtn.addEventListener('click', function () {
        audio.muted = !audio.muted;
        muteBtn.innerHTML = audio.muted ? ICON_MUTE : ICON_VOL;
      });
    }

    // Zoom bindings
    if (zoomInBtn) zoomInBtn.addEventListener('click', function () { zoom = Math.min(8, zoom * 2); applyZoom(); });
    if (zoomOutBtn) zoomOutBtn.addEventListener('click', function () { zoom = Math.max(1, zoom / 2); applyZoom(); });
    if (zoomResetBtn) zoomResetBtn.addEventListener('click', function () { zoom = 1; if (scrollWrap) scrollWrap.scrollLeft = 0; applyZoom(); });

    // A-B Loop bindings
    if (setABtn && audio) setABtn.addEventListener('click', function () { loopA = audio.currentTime; if (loopB !== null && loopB <= loopA) loopB = null; updateLoopUi(); });
    if (setBBtn && audio) setBBtn.addEventListener('click', function () {
      loopB = audio.currentTime;
      if (loopA === null) loopA = 0;
      if (loopB > loopA) loopEnabled = true;
      updateLoopUi();
    });
    if (loopBtn) loopBtn.addEventListener('click', function () { loopEnabled = !loopEnabled; updateLoopUi(); });
    if (clearLoopBtn) clearLoopBtn.addEventListener('click', function () { loopA = null; loopB = null; loopEnabled = false; updateLoopUi(); });

    // Grapher tabs
    grapherBtns.forEach(function (btn) {
      btn.addEventListener('click', function () { loadGrapher(btn.dataset.grapher); });
    });

    if (runDspBtn) {
      runDspBtn.addEventListener('click', function () { loadDspAnalysis('POST'); });
    }

    // Click to seek + hover time & Hz readout
    if (overlay) {
      overlay.addEventListener('click', function (ev) {
        var dur = getDuration();
        if (!dur || !audio) return;
        var rect = overlay.getBoundingClientRect();
        var isSpec = (currentGrapher === 'spectrogram_log' || currentGrapher === 'spectrogram_linear');
        var plotWidth = isSpec ? rect.width * (1152 / 1200) : rect.width;
        var ratio = Math.min(1, Math.max(0, (ev.clientX - rect.left) / plotWidth));
        audio.currentTime = ratio * dur;
        if (markerTimeInput) markerTimeInput.value = audio.currentTime.toFixed(2);
        updateTimeDisplay();
      });

      overlay.addEventListener('mousemove', function (ev) {
        var dur = getDuration();
        if (!dur || !hoverReadout) return;
        var rect = overlay.getBoundingClientRect();
        var isSpec = (currentGrapher === 'spectrogram_log' || currentGrapher === 'spectrogram_linear');
        var plotWidth = isSpec ? rect.width * (1152 / 1200) : rect.width;
        var xRatio = Math.min(1, Math.max(0, (ev.clientX - rect.left) / plotWidth));
        var yRatio = 1.0 - Math.min(1, Math.max(0, (ev.clientY - rect.top) / rect.height));
        var tSec = xRatio * dur;
        var txt = 'Cursor: ' + formatTime(tSec, true);

        var effFmax = getEffectiveFmax();
        var a4Ref = getA4Ref();
        if (currentGrapher === 'spectrogram_log' || currentGrapher === 'spectrogram_broadband' || currentGrapher === 'spectrogram_praat' || currentGrapher === 'dual_stacked') {
          var fLog = 50.0 * Math.pow(effFmax / 50.0, yRatio);
          var fStr = fLog >= 1000 ? (fLog / 1000).toFixed(2) + ' kHz' : Math.round(fLog) + ' Hz';
          txt += ' · ' + fStr + ' (' + hzToNoteCents(fLog, a4Ref) + ')';
        } else if (currentGrapher === 'spectrogram_linear') {
          var fLin = yRatio * effFmax;
          var flStr = fLin >= 1000 ? (fLin / 1000).toFixed(2) + ' kHz' : Math.round(fLin) + ' Hz';
          txt += ' · ' + flStr + ' (' + hzToNoteCents(fLin, a4Ref) + ')';
        } else if (currentGrapher === 'pitch_rms') {
          var fPitch = 65.0 * Math.pow(1200.0 / 65.0, yRatio);
          txt += ' · ~' + Math.round(fPitch) + ' Hz (' + hzToNoteCents(fPitch, a4Ref) + ')';
        } else if (currentGrapher === 'pitch_histogram') {
          var cVal = Math.round(xRatio * 1200);
          txt = 'Scale Position: ' + cVal + ' ¢ (A4=' + a4Ref + ' Hz)';
        } else if (currentGrapher === 'ltas_formant') {
          var fLtas = Math.round(xRatio * effFmax);
          txt = 'LTAS Frequency: ' + fLtas + ' Hz (' + hzToNoteCents(fLtas, a4Ref) + ')';
        }
        hoverReadout.textContent = txt;
      });

      overlay.addEventListener('mouseleave', function () {
        if (hoverReadout) hoverReadout.textContent = 'Hover over grapher for time & frequency (Hz)';
      });
    }

    if (usePlayheadBtn && markerTimeInput && audio) {
      usePlayheadBtn.addEventListener('click', function () {
        markerTimeInput.value = (audio.currentTime || 0).toFixed(2);
      });
    }

    if (addMarkerForm) {
      addMarkerForm.addEventListener('submit', function (ev) {
        ev.preventDefault();
        var titleInput = addMarkerForm.querySelector('[name="title"]');
        var descInput = addMarkerForm.querySelector('[name="description"]');
        var timeVal = parseFloat(markerTimeInput ? markerTimeInput.value : (audio ? audio.currentTime : 0)) || 0;
        var title = titleInput ? titleInput.value.trim() : '';
        var desc = descInput ? descInput.value.trim() : '';
        if (!title) return;

        fetch('/api/items/' + encodeURIComponent(itemCode) + '/markers/', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken') },
          body: JSON.stringify({ time: timeVal, title: title, description: desc })
        })
          .then(function (r) { return r.ok ? r.json() : null; })
          .then(function (created) {
            if (created) {
              markers.push(created);
              if (titleInput) titleInput.value = '';
              if (descInput) descInput.value = '';
              renderMarkers();
              drawOverlay();
            }
          });
      });
    }

    // Keyboard shortcuts (ignored when typing in inputs or focused on buttons)
    document.addEventListener('keydown', function (ev) {
      var tag = (ev.target && ev.target.tagName) ? ev.target.tagName.toLowerCase() : '';
      if (tag === 'input' || tag === 'textarea' || tag === 'select' || tag === 'button' || tag === 'a') return;
      if (ev.code === 'Space') {
        ev.preventDefault();
        if (audio && audio.paused && !pendingPlay) playAudio();
        else if (audio) pauseAudio();
      } else if (ev.code === 'ArrowLeft' && audio) {
        audio.currentTime = Math.max(0, audio.currentTime - 1);
        updateTimeDisplay();
      } else if (ev.code === 'ArrowRight' && audio) {
        audio.currentTime = Math.min(getDuration() || 0, audio.currentTime + 1);
        updateTimeDisplay();
      } else if (ev.key === 'l' || ev.key === 'L') {
        loopEnabled = !loopEnabled;
        updateLoopUi();
      }
    });

    renderMarkers();
    drawVuMeter();
    loadAudioBlob();
    loadGrapher(currentGrapher);
    loadDspAnalysis('GET');
    window.addEventListener('resize', drawOverlay);
  }

  function bootWorkbenches() {
    document.querySelectorAll('[data-tm-waveform]').forEach(function (el) {
      if (el.dataset.tmWorkbenchBound === '1') return;
      el.dataset.tmWorkbenchBound = '1';
      initWorkbench(el);
    });
  }

  document.addEventListener('DOMContentLoaded', bootWorkbenches);
  document.addEventListener('telemeta:pjax-loaded', bootWorkbenches);
})();
