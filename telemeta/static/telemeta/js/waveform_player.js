/**
 * Telemeta 2.0 — Zero-dependency HTML5 + Web Audio API Interactive Waveform Player
 */
(function () {
  'use strict';

  function formatTime(sec) {
    if (!isFinite(sec) || sec < 0) return '00:00';
    var m = Math.floor(sec / 60);
    var s = Math.floor(sec % 60);
    return String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0');
  }

  function initPlayer(root) {
    var src = root.dataset.audioUrl;
    var canvas = root.querySelector('.tm-waveform-canvas');
    var playBtn = root.querySelector('.tm-play-btn');
    var timeEl = root.querySelector('.tm-time');
    var speedSel = root.querySelector('.tm-speed-select');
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
    var barCount = 160;

    function generateFallbackPeaks() {
      var arr = [];
      for (var i = 0; i < barCount; i++) {
        var v = 0.25 + 0.55 * Math.abs(Math.sin(i * 0.19) * Math.cos(i * 0.07));
        arr.push(v);
      }
      return arr;
    }

    function draw() {
      if (!canvas) return;
      var dpr = window.devicePixelRatio || 1;
      var rect = canvas.getBoundingClientRect();
      var width = Math.max(300, Math.floor(rect.width));
      var height = Math.max(100, Math.floor(rect.height));
      if (canvas.width !== width * dpr || canvas.height !== height * dpr) {
        canvas.width = width * dpr;
        canvas.height = height * dpr;
      }
      var ctx = canvas.getContext('2d');
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, width, height);

      var data = peaks.length ? peaks : generateFallbackPeaks();
      var progress = audio.duration ? audio.currentTime / audio.duration : 0;
      var barW = width / data.length;
      var mid = height / 2;

      for (var i = 0; i < data.length; i++) {
        var amp = Math.max(0.06, data[i]);
        var h = amp * (height * 0.82);
        var x = i * barW;
        var played = (i / data.length) <= progress;
        ctx.fillStyle = played ? '#fb923c' : 'rgba(148, 163, 184, 0.45)';
        ctx.fillRect(x + 1, mid - h / 2, Math.max(1.5, barW - 2), h);
      }

      // Draw semantic markers
      if (audio.duration && markers.length) {
        markers.forEach(function (m) {
          var mx = (m.time / audio.duration) * width;
          ctx.strokeStyle = '#fde047';
          ctx.lineWidth = 2;
          ctx.beginPath();
          ctx.moveTo(mx, 0);
          ctx.lineTo(mx, height);
          ctx.stroke();
        });
      }

      // Playhead line
      var px = progress * width;
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(px, 0);
      ctx.lineTo(px, height);
      ctx.stroke();
    }

    function updateTime() {
      if (timeEl) {
        timeEl.textContent = formatTime(audio.currentTime) + ' / ' + formatTime(audio.duration || 0);
      }
      draw();
    }

    if (playBtn) {
      playBtn.addEventListener('click', function () {
        if (audio.paused) {
          audio.play().catch(function () {});
        } else {
          audio.pause();
        }
      });
    }

    audio.addEventListener('play', function () {
      if (playBtn) playBtn.textContent = '❚❚';
    });
    audio.addEventListener('pause', function () {
      if (playBtn) playBtn.textContent = '▶';
    });
    audio.addEventListener('timeupdate', updateTime);
    audio.addEventListener('loadedmetadata', updateTime);
    audio.addEventListener('ended', function () {
      if (playBtn) playBtn.textContent = '▶';
      draw();
    });

    if (speedSel) {
      speedSel.addEventListener('change', function () {
        audio.playbackRate = parseFloat(speedSel.value) || 1.0;
      });
    }

    if (canvas) {
      canvas.addEventListener('click', function (ev) {
        if (!audio.duration) return;
        var rect = canvas.getBoundingClientRect();
        var ratio = Math.min(1, Math.max(0, (ev.clientX - rect.left) / rect.width));
        audio.currentTime = ratio * audio.duration;
        updateTime();
      });
    }

    root.querySelectorAll('.tm-marker-chip').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var t = parseFloat(btn.dataset.time);
        if (isFinite(t)) {
          audio.currentTime = t;
          audio.play().catch(function () {});
          updateTime();
        }
      });
    });

    // Decode real waveform via Web Audio API
    if (src && window.AudioContext) {
      fetch(src)
        .then(function (r) { return r.arrayBuffer(); })
        .then(function (buf) {
          var ac = new (window.AudioContext || window.webkitAudioContext)();
          return ac.decodeAudioData(buf);
        })
        .then(function (audioBuf) {
          var channel = audioBuf.getChannelData(0);
          var blockSize = Math.max(1, Math.floor(channel.length / barCount));
          var computed = [];
          var maxPeak = 0.001;
          for (var i = 0; i < barCount; i++) {
            var start = i * blockSize;
            var sum = 0;
            for (var j = 0; j < blockSize && start + j < channel.length; j++) {
              var v = Math.abs(channel[start + j]);
              if (v > sum) sum = v;
            }
            if (sum > maxPeak) maxPeak = sum;
            computed.push(sum);
          }
          peaks = computed.map(function (v) { return v / maxPeak; });
          draw();
        })
        .catch(function () {
          peaks = generateFallbackPeaks();
          draw();
        });
    } else {
      peaks = generateFallbackPeaks();
      draw();
    }

    window.addEventListener('resize', draw);
  }

  document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('[data-tm-waveform]').forEach(initPlayer);
  });
})();
