/**
 * Telemeta 2.0 — Ethnomusicology Audio Workbench (Waveform + Log Spectrogram + MIR Analysis + Live Marker CRUD)
 */
(function () {
  'use strict';

  function formatTime(sec) {
    if (!isFinite(sec) || sec < 0) return '00:00';
    var m = Math.floor(sec / 60);
    var s = Math.floor(sec % 60);
    return String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0');
  }

  function getCookie(name) {
    var v = document.cookie.match('(^|;)\\s*' + name + '\\s*=\\s*([^;]+)');
    return v ? v.pop() : '';
  }

  // Scientific Magma-inspired colormap for spectrogram (0..255 -> [r,g,b])
  function magmaColor(val) {
    var t = Math.max(0, Math.min(1, val / 255));
    var r = Math.min(255, Math.floor(255 * Math.pow(t, 0.75) * 1.15));
    var g = Math.min(255, Math.floor(255 * Math.pow(Math.max(0, t - 0.25) / 0.75, 1.5)));
    var b = Math.min(255, Math.floor(255 * (0.2 + 0.65 * Math.sin(t * Math.PI))));
    return 'rgb(' + r + ',' + g + ',' + b + ')';
  }

  function initPlayer(root) {
    var src = root.dataset.audioUrl;
    var itemCode = root.dataset.itemCode;
    var canvas = root.querySelector('.tm-waveform-canvas');
    var playBtn = root.querySelector('.tm-play-btn');
    var timeEl = root.querySelector('.tm-time');
    var speedSel = root.querySelector('.tm-speed-select');
    var modeBtns = root.querySelectorAll('[data-viz-mode]');
    var runDspBtn = root.querySelector('[data-run-dsp]');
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

    var audio = new Audio();
    audio.preload = 'metadata';
    audio.crossOrigin = 'anonymous';
    if (src) audio.src = src;

    var peaks = [];
    var spectrogram = null;
    var vizMode = 'waveform'; // 'waveform' | 'spectrogram'
    var knownDuration = 0;

    function getDuration() {
      return (isFinite(audio.duration) && audio.duration > 0) ? audio.duration : knownDuration;
    }

    function draw() {
      if (!canvas) return;
      var dpr = window.devicePixelRatio || 1;
      var rect = canvas.getBoundingClientRect();
      var width = Math.max(300, Math.floor(rect.width));
      var height = Math.max(120, Math.floor(rect.height));
      if (canvas.width !== width * dpr || canvas.height !== height * dpr) {
        canvas.width = width * dpr;
        canvas.height = height * dpr;
      }
      var ctx = canvas.getContext('2d');
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, width, height);

      var dur = getDuration();
      var progress = dur ? audio.currentTime / dur : 0;

      if (vizMode === 'spectrogram' && spectrogram && spectrogram.grid && spectrogram.grid.length) {
        var grid = spectrogram.grid;
        var fBins = grid.length;
        var tBins = grid[0].length;
        var cellW = width / tBins;
        var cellH = height / fBins;
        for (var f = 0; f < fBins; f++) {
          var y = height - (f + 1) * cellH;
          for (var t = 0; t < tBins; t++) {
            ctx.fillStyle = magmaColor(grid[f][t]);
            ctx.fillRect(t * cellW, y, Math.ceil(cellW + 0.5), Math.ceil(cellH + 0.5));
          }
        }
        // Subtle frequency axis label
        ctx.fillStyle = 'rgba(255,255,255,0.75)';
        ctx.font = '11px ui-monospace, monospace';
        ctx.fillText((spectrogram.max_freq_hz / 1000).toFixed(1) + ' kHz', 8, 14);
        ctx.fillText('0 Hz', 8, height - 6);
      } else {
        var data = peaks.length ? peaks : Array.from({ length: 160 }, function (_, i) {
          return 0.25 + 0.55 * Math.abs(Math.sin(i * 0.19) * Math.cos(i * 0.07));
        });
        var barW = width / data.length;
        var mid = height / 2;
        for (var i = 0; i < data.length; i++) {
          var amp = Math.max(0.05, data[i]);
          var h = amp * (height * 0.84);
          var x = i * barW;
          var played = (i / data.length) <= progress;
          ctx.fillStyle = played ? '#fb923c' : 'rgba(148, 163, 184, 0.5)';
          ctx.fillRect(x + 1, mid - h / 2, Math.max(1.5, barW - 2), h);
        }
      }

      // Draw semantic markers
      if (dur && markers.length) {
        markers.forEach(function (m) {
          var mx = (m.time / dur) * width;
          ctx.strokeStyle = '#fde047';
          ctx.lineWidth = 2;
          ctx.beginPath();
          ctx.moveTo(mx, 0);
          ctx.lineTo(mx, height);
          ctx.stroke();

          ctx.fillStyle = '#fde047';
          ctx.beginPath();
          ctx.arc(mx, 8, 4, 0, Math.PI * 2);
          ctx.fill();
        });
      }

      // Playhead
      var px = progress * width;
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(px, 0);
      ctx.lineTo(px, height);
      ctx.stroke();
    }

    function updateTime() {
      var dur = getDuration();
      if (timeEl) {
        timeEl.textContent = formatTime(audio.currentTime) + ' / ' + formatTime(dur);
      }
      draw();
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
            if (isFinite(t)) {
              audio.currentTime = t;
              audio.play().catch(function () {});
              updateTime();
            }
          });
        });
      }

      if (annotationsList) {
        if (!markers.length) {
          annotationsList.innerHTML = '<p class="tm-meta">No annotations yet. Add one from the player above.</p>';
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
                  draw();
                }
              });
            });
          });
        }
      }
    }

    function escapeHtml(s) {
      return String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    }

    function renderDspPanel(data) {
      if (!dspPanel || !data) return;
      var items = [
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
      items.forEach(function (pair) {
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
            if (data.waveform_peaks) peaks = data.waveform_peaks;
            if (data.spectrogram) spectrogram = data.spectrogram;
            if (data.duration) knownDuration = data.duration;
            renderDspPanel(data);
            updateTime();
          }
          if (runDspBtn) runDspBtn.textContent = '↻ Re-run DSP Analysis';
        })
        .catch(function () {
          if (runDspBtn) runDspBtn.textContent = '↻ Re-run DSP Analysis';
        });
    }

    // Event bindings
    if (playBtn) {
      playBtn.addEventListener('click', function () {
        if (audio.paused) audio.play().catch(function () {});
        else audio.pause();
      });
    }
    audio.addEventListener('play', function () { if (playBtn) playBtn.textContent = '❚❚'; });
    audio.addEventListener('pause', function () { if (playBtn) playBtn.textContent = '▶'; });
    audio.addEventListener('timeupdate', updateTime);
    audio.addEventListener('loadedmetadata', updateTime);
    audio.addEventListener('ended', function () { if (playBtn) playBtn.textContent = '▶'; draw(); });

    if (speedSel) {
      speedSel.addEventListener('change', function () {
        audio.playbackRate = parseFloat(speedSel.value) || 1.0;
      });
    }

    modeBtns.forEach(function (btn) {
      btn.addEventListener('click', function () {
        vizMode = btn.dataset.vizMode;
        modeBtns.forEach(function (b) { b.classList.toggle('tm-btn-primary', b === btn); });
        draw();
      });
    });

    if (runDspBtn) {
      runDspBtn.addEventListener('click', function () { loadDspAnalysis('POST'); });
    }

    if (canvas) {
      canvas.addEventListener('click', function (ev) {
        var dur = getDuration();
        if (!dur) return;
        var rect = canvas.getBoundingClientRect();
        var ratio = Math.min(1, Math.max(0, (ev.clientX - rect.left) / rect.width));
        audio.currentTime = ratio * dur;
        if (markerTimeInput) markerTimeInput.value = audio.currentTime.toFixed(2);
        updateTime();
      });
    }

    if (usePlayheadBtn && markerTimeInput) {
      usePlayheadBtn.addEventListener('click', function () {
        markerTimeInput.value = (audio.currentTime || 0).toFixed(2);
      });
    }

    if (addMarkerForm) {
      addMarkerForm.addEventListener('submit', function (ev) {
        ev.preventDefault();
        var titleInput = addMarkerForm.querySelector('[name="title"]');
        var descInput = addMarkerForm.querySelector('[name="description"]');
        var timeVal = parseFloat(markerTimeInput ? markerTimeInput.value : audio.currentTime) || 0;
        var title = titleInput ? titleInput.value.trim() : '';
        var desc = descInput ? descInput.value.trim() : '';
        if (!title) return;

        fetch('/api/items/' + encodeURIComponent(itemCode) + '/markers/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
          },
          body: JSON.stringify({ time: timeVal, title: title, description: desc })
        })
          .then(function (r) { return r.ok ? r.json() : null; })
          .then(function (created) {
            if (created) {
              markers.push(created);
              if (titleInput) titleInput.value = '';
              if (descInput) descInput.value = '';
              renderMarkers();
              draw();
            }
          });
      });
    }

    renderMarkers();
    draw();
    loadDspAnalysis('GET');
    window.addEventListener('resize', draw);
  }

  document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('[data-tm-waveform]').forEach(initPlayer);
  });
})();
