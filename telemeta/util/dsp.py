# -*- coding: utf-8 -*-
"""Modern Python 3 DSP/MIR audio analysis & scientific grapher engine replacing legacy TimeSide.

Uses NumPy + SciPy + Pillow (plus optional ffmpeg decoding for non-WAV formats) to compute
ethnomusicological acoustic descriptors, high-resolution STFT spectrograms (Log & Linear),
TimeSide-style Waveform Centroid, Waveform Simple, Pitch (F0) & RMS Contours, and ELAN/CSV exports.
"""

import csv
import io
import math
import os
import shutil
import subprocess
from xml.sax.saxutils import escape

import numpy as np
from PIL import Image, ImageDraw
from scipy import signal
from scipy.io import wavfile

NOTE_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']

GRAPHERS = [
    ('spectrogram_log', 'Log Spectrogram (STFT)'),
    ('spectrogram_linear', 'Linear Spectrogram (STFT)'),
    ('waveform_centroid', 'Waveform Centroid'),
    ('waveform_simple', 'Waveform (Min/Max + RMS)'),
    ('pitch_rms', 'Pitch (F0) & Energy Contour'),
]


def _build_inferno_lut():
    """256x3 perceptual Inferno/Magma-like colormap for scientific spectrograms."""
    anchors = np.array([
        [0.00, 6, 8, 20],
        [0.18, 35, 17, 74],
        [0.36, 98, 24, 118],
        [0.54, 168, 44, 102],
        [0.72, 224, 92, 54],
        [0.88, 250, 168, 32],
        [1.00, 252, 248, 178],
    ])
    x = np.linspace(0.0, 1.0, 256)
    r = np.interp(x, anchors[:, 0], anchors[:, 1])
    g = np.interp(x, anchors[:, 0], anchors[:, 2])
    b = np.interp(x, anchors[:, 0], anchors[:, 3])
    return np.stack([r, g, b], axis=1).astype(np.uint8)


INFERNO_LUT = _build_inferno_lut()


def hz_to_note(freq_hz):
    if not freq_hz or freq_hz <= 20.0:
        return ''
    midi = int(round(69 + 12 * math.log2(freq_hz / 440.0)))
    note = NOTE_NAMES[midi % 12]
    octave = (midi // 12) - 1
    return f'{note}{octave}'


def load_pcm(file_path):
    """Load mono float32 samples in [-1, 1] and sample rate + channel count."""
    if not file_path or not os.path.exists(file_path):
        raise FileNotFoundError(f'Audio file not found: {file_path}')

    if file_path.lower().endswith('.wav'):
        sr, data = wavfile.read(file_path)
        channels = 1 if data.ndim == 1 else data.shape[1]
        if data.dtype == np.int16:
            samples = data.astype(np.float32) / 32768.0
        elif data.dtype == np.int32:
            samples = data.astype(np.float32) / 2147483648.0
        elif data.dtype == np.uint8:
            samples = (data.astype(np.float32) - 128.0) / 128.0
        else:
            samples = data.astype(np.float32)
        if samples.ndim > 1:
            samples = samples.mean(axis=1)
        return samples, int(sr), int(channels)

    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        raise RuntimeError('ffmpeg is required to decode non-WAV audio files')

    sr = 22050
    proc = subprocess.run(
        [ffmpeg, '-v', 'quiet', '-i', file_path, '-f', 'f32le', '-ac', '1', '-ar', str(sr), 'pipe:1'],
        capture_output=True,
        timeout=30,
        check=True,
    )
    samples = np.frombuffer(proc.stdout, dtype=np.float32)
    return samples, sr, 1


def _estimate_f0_frame(seg, sr):
    rms = float(np.sqrt(np.mean(seg * seg)))
    if rms < 5e-3 or len(seg) < 256:
        return None
    win = seg * np.hanning(len(seg))
    corr = signal.correlate(win, win, mode='full')
    corr = corr[len(corr) // 2:]
    min_lag = max(1, int(sr / 1200.0))
    max_lag = min(len(corr) - 1, int(sr / 65.0))
    if max_lag <= min_lag:
        return None
    peak_lag = min_lag + int(np.argmax(corr[min_lag:max_lag]))
    if corr[peak_lag] <= 0.15 * corr[0]:
        return None
    return float(sr) / peak_lag


def _estimate_f0_hz(samples, sr):
    frame_len = min(len(samples), int(sr * 0.25))
    if frame_len < 256:
        return None
    hop = max(1, frame_len // 2)
    best_rms = 0.0
    best_frame = samples[:frame_len]
    for start in range(0, max(1, len(samples) - frame_len), hop):
        seg = samples[start:start + frame_len]
        rms = float(np.sqrt(np.mean(seg * seg)))
        if rms > best_rms:
            best_rms = rms
            best_frame = seg
    f0 = _estimate_f0_frame(best_frame, sr)
    return round(f0, 1) if f0 else None


def analyze_audio(file_path):
    """Compute ethnomusicological DSP/MIR descriptors."""
    samples, sr, channels = load_pcm(file_path)
    n_samples = len(samples)
    duration = n_samples / float(sr) if sr else 0.0

    rms = float(np.sqrt(np.mean(samples * samples))) if n_samples else 0.0
    peak = float(np.max(np.abs(samples))) if n_samples else 0.0
    rms_db = round(20.0 * math.log10(max(rms, 1e-6)), 1)
    peak_db = round(20.0 * math.log10(max(peak, 1e-6)), 1)

    nperseg = min(2048, max(256, n_samples // 8))
    noverlap = int(nperseg * 0.75)
    freqs, times, Sxx = signal.spectrogram(samples, fs=sr, window='hann', nperseg=nperseg, noverlap=noverlap)
    mag = np.sqrt(np.maximum(Sxx, 1e-12))

    mag_sum = np.sum(mag, axis=0) + 1e-12
    centroid_per_frame = np.sum(freqs[:, None] * mag, axis=0) / mag_sum
    spectral_centroid_hz = round(float(np.mean(centroid_per_frame)), 1) if centroid_per_frame.size else 0.0

    flux = np.maximum(0.0, np.diff(mag, axis=1)).sum(axis=0) if mag.shape[1] > 1 else np.array([0.0])
    if flux.size > 4:
        thresh = float(np.mean(flux) + 1.1 * np.std(flux))
        peaks_idx, _ = signal.find_peaks(flux, height=thresh, distance=max(1, int(0.15 * sr / max(1, nperseg - noverlap))))
        onset_count = int(len(peaks_idx))
        if len(peaks_idx) >= 2 and times.size > 1:
            iois = np.diff(times[peaks_idx])
            median_ioi = float(np.median(iois))
            bpm = round(60.0 / median_ioi, 1) if 0.25 <= median_ioi <= 2.0 else None
        else:
            bpm = None
    else:
        onset_count = 0
        bpm = None

    f0_hz = _estimate_f0_hz(samples, sr)
    f0_note = hz_to_note(f0_hz) if f0_hz else ''

    return {
        'duration': round(duration, 2),
        'samplerate': sr,
        'channels': channels,
        'nyquist_hz': int(sr // 2),
        'rms_db': rms_db,
        'peak_db': peak_db,
        'spectral_centroid_hz': spectral_centroid_hz,
        'dominant_f0_hz': f0_hz,
        'dominant_note': f0_note,
        'onset_count': onset_count,
        'estimated_bpm': bpm,
        'graphers': [{'id': gid, 'name': gname} for gid, gname in GRAPHERS],
    }


def _render_spectrogram(samples, sr, width, height, log_scale=True):
    """Render a true high-resolution STFT spectrogram PNG (2048-pt Hann window, Inferno LUT, Hz grid)."""
    nperseg = min(2048, max(256, len(samples) // 8))
    noverlap = int(nperseg * 0.875)
    freqs, _, Sxx = signal.spectrogram(
        samples, fs=sr, window='hann', nperseg=nperseg, noverlap=noverlap, scaling='spectrum'
    )
    db = 10.0 * np.log10(np.maximum(Sxx, 1e-12))
    db_max = float(np.max(db)) if db.size else 0.0
    db_min = db_max - 75.0
    norm = np.clip((db - db_min) / max(1e-6, db_max - db_min), 0.0, 1.0)

    nyq = sr / 2.0
    f_min = 50.0

    # Map rows cleanly onto log or linear frequency coordinates
    if log_scale:
        target_freqs = np.geomspace(f_min, nyq, height)
    else:
        target_freqs = np.linspace(0.0, nyq, height)

    # Interpolate along frequency axis for razor-sharp vertical resolution
    t_len = norm.shape[1]
    freq_interp = np.empty((height, t_len), dtype=np.float32)
    for col in range(t_len):
        freq_interp[:, col] = np.interp(target_freqs, freqs, norm[:, col])

    # Flip vertically so low frequencies are at the bottom, high at the top
    freq_interp = freq_interp[::-1, :]

    # Resize horizontally to exact target width via bicubic/bilinear resampling
    gray_img = Image.fromarray((freq_interp * 255).astype(np.uint8), mode='L')
    plot_w = width - 48  # reserve 48px on right for dB colorbar
    gray_img = gray_img.resize((plot_w, height), Image.Resampling.BILINEAR)
    idx_arr = np.asarray(gray_img, dtype=np.uint8)
    rgb = INFERNO_LUT[idx_arr]

    canvas = Image.new('RGB', (width, height), (10, 14, 26))
    canvas.paste(Image.fromarray(rgb, mode='RGB'), (0, 0))
    draw = ImageDraw.Draw(canvas)

    # Frequency gridlines & labels
    if log_scale:
        ticks = [f for f in [100, 250, 500, 1000, 2000, 4000, 8000] if f_min < f < nyq]
        for f in ticks:
            frac = (math.log(f) - math.log(f_min)) / (math.log(nyq) - math.log(f_min))
            y = int(round((1.0 - frac) * (height - 1)))
            draw.line([(0, y), (plot_w - 1, y)], fill=(255, 255, 255, 60) if False else (90, 100, 120), width=1)
            label = f'{f // 1000} kHz' if f >= 1000 else f'{f} Hz'
            draw.rectangle([(4, max(2, y - 11)), (50, min(height - 2, y + 1))], fill=(10, 14, 26))
            draw.text((7, max(2, y - 11)), label, fill=(226, 232, 240))
    else:
        step = 2000 if nyq >= 8000 else 1000
        for f in range(step, int(nyq), step):
            frac = f / nyq
            y = int(round((1.0 - frac) * (height - 1)))
            draw.line([(0, y), (plot_w - 1, y)], fill=(90, 100, 120), width=1)
            label = f'{f // 1000} kHz'
            draw.rectangle([(4, max(2, y - 11)), (48, min(height - 2, y + 1))], fill=(10, 14, 26))
            draw.text((7, max(2, y - 11)), label, fill=(226, 232, 240))

    # dB colorbar on right
    bar_x0 = plot_w + 8
    bar_x1 = plot_w + 18
    for y in range(16, height - 16):
        val = int(round(255 * (1.0 - (y - 16) / max(1, height - 32))))
        c = tuple(int(v) for v in INFERNO_LUT[max(0, min(255, val))])
        draw.line([(bar_x0, y), (bar_x1, y)], fill=c)
    draw.text((bar_x1 + 3, 12), '0dB', fill=(203, 213, 225))
    draw.text((bar_x1 + 3, height // 2 - 5), '-38', fill=(148, 163, 184))
    draw.text((bar_x1 + 3, height - 24), '-75', fill=(148, 163, 184))

    return canvas


def _render_waveform(samples, sr, width, height, centroid_color=False):
    """Render high-resolution Waveform Simple or TimeSide-style Waveform Centroid."""
    img = Image.new('RGB', (width, height), (15, 23, 42))
    draw = ImageDraw.Draw(img)
    mid = height // 2

    # Subtle horizontal gridlines
    for frac in (0.25, 0.5, 0.75):
        y = int(height * frac)
        draw.line([(0, y), (width, y)], fill=(30, 41, 59), width=1)

    n = len(samples)
    if n == 0:
        return img

    # Precompute per-column spectral centroid if requested
    centroids = None
    if centroid_color:
        nperseg = min(1024, max(128, n // 16))
        freqs, _, Sxx = signal.spectrogram(samples, fs=sr, nperseg=nperseg, noverlap=nperseg // 2)
        mag = np.sqrt(np.maximum(Sxx, 1e-12))
        c_frames = np.sum(freqs[:, None] * mag, axis=0) / (np.sum(mag, axis=0) + 1e-12)
        centroids = np.interp(np.linspace(0, max(0, len(c_frames) - 1), width), np.arange(len(c_frames)), c_frames)
        c_min = float(np.percentile(centroids, 5)) if centroids.size else 200.0
        c_max = float(np.percentile(centroids, 95)) if centroids.size else 3000.0

    step = max(1.0, n / float(width))
    for x in range(width):
        s0 = int(x * step)
        s1 = min(n, max(s0 + 1, int((x + 1) * step)))
        seg = samples[s0:s1]
        if seg.size == 0:
            continue
        vmin = float(np.min(seg))
        vmax = float(np.max(seg))
        vrms = float(np.sqrt(np.mean(seg * seg)))

        y_top = int(mid - vmax * (mid - 10))
        y_bot = int(mid - vmin * (mid - 10))
        y_rms_top = int(mid - vrms * (mid - 10))
        y_rms_bot = int(mid + vrms * (mid - 10))

        if centroid_color and centroids is not None:
            t = (float(centroids[x]) - c_min) / max(1.0, c_max - c_min)
            t = max(0.0, min(1.0, t))
            # Warm amber/red (low centroid) -> emerald/cyan (mid) -> bright blue/violet (high)
            r = int(245 * (1.0 - t) + 56 * t)
            g = int(115 * (1.0 - abs(2 * t - 1)) + 90)
            b = int(45 * (1.0 - t) + 248 * t)
            draw.line([(x, y_top), (x, y_bot)], fill=(r, min(255, g), b))
        else:
            draw.line([(x, y_top), (x, y_bot)], fill=(100, 116, 139))
            draw.line([(x, y_rms_top), (x, y_rms_bot)], fill=(249, 115, 22))

    draw.line([(0, mid), (width, mid)], fill=(71, 85, 105), width=1)
    if centroid_color:
        draw.text((8, 6), 'Waveform Centroid (warm = low freq, cool = high freq)', fill=(203, 213, 225))
    else:
        draw.text((8, 6), 'Waveform (Peak + RMS core)', fill=(203, 213, 225))
    return img


def _render_pitch_rms(samples, sr, width, height):
    """Render Pitch (F0) contour on log-Hz axis overlaid with RMS loudness curve."""
    img = Image.new('RGB', (width, height), (15, 23, 42))
    draw = ImageDraw.Draw(img)

    f_min, f_max = 65.0, 1200.0
    for f in [100, 200, 400, 800]:
        frac = (math.log(f) - math.log(f_min)) / (math.log(f_max) - math.log(f_min))
        y = int(round((1.0 - frac) * (height - 20) + 10))
        draw.line([(0, y), (width, y)], fill=(30, 41, 59), width=1)
        draw.text((6, y - 11), f'{f} Hz', fill=(148, 163, 184))

    n_frames = 180
    frame_len = max(512, int(sr * 0.06))
    hop = max(1, (len(samples) - frame_len) // max(1, n_frames - 1))

    rms_pts = []
    f0_pts = []
    for i in range(n_frames):
        s0 = i * hop
        seg = samples[s0:s0 + frame_len]
        if seg.size < 256:
            break
        x = int(round((i / max(1, n_frames - 1)) * (width - 1)))
        rms = float(np.sqrt(np.mean(seg * seg)))
        rms_db = max(-60.0, min(0.0, 20.0 * math.log10(max(rms, 1e-6))))
        ry = int(round((1.0 - (rms_db + 60.0) / 60.0) * (height - 20) + 10))
        rms_pts.append((x, ry))

        f0 = _estimate_f0_frame(seg, sr)
        if f0 and f_min <= f0 <= f_max:
            frac = (math.log(f0) - math.log(f_min)) / (math.log(f_max) - math.log(f_min))
            fy = int(round((1.0 - frac) * (height - 20) + 10))
            f0_pts.append((x, fy))
        else:
            f0_pts.append(None)

    # Draw RMS area + curve
    if len(rms_pts) > 1:
        draw.line(rms_pts, fill=(56, 189, 248), width=2)

    # Draw F0 pitch contour segments
    prev = None
    for pt in f0_pts:
        if pt and prev and abs(pt[1] - prev[1]) < height * 0.35:
            draw.line([prev, pt], fill=(251, 146, 60), width=3)
        elif pt:
            draw.ellipse([(pt[0] - 2, pt[1] - 2), (pt[0] + 2, pt[1] + 2)], fill=(251, 146, 60))
        prev = pt

    draw.text((width - 255, 6), 'Orange: Pitch F0 (Hz) | Blue: RMS (dB)', fill=(226, 232, 240))
    return img


def render_grapher_png(file_path, grapher_id='spectrogram_log', width=1200, height=260):
    """Render the requested scientific grapher and return PNG bytes."""
    samples, sr, _ = load_pcm(file_path)
    width = max(400, min(2400, int(width)))
    height = max(120, min(600, int(height)))

    if grapher_id == 'spectrogram_log':
        img = _render_spectrogram(samples, sr, width, height, log_scale=True)
    elif grapher_id == 'spectrogram_linear':
        img = _render_spectrogram(samples, sr, width, height, log_scale=False)
    elif grapher_id == 'waveform_centroid':
        img = _render_waveform(samples, sr, width, height, centroid_color=True)
    elif grapher_id == 'pitch_rms':
        img = _render_pitch_rms(samples, sr, width, height)
    else:
        img = _render_waveform(samples, sr, width, height, centroid_color=False)

    buf = io.BytesIO()
    img.save(buf, format='PNG', optimize=True)
    return buf.getvalue()


def export_markers_elan_eaf(item, markers):
    """Export timecoded MediaItemMarkers to ELAN Annotation Format (.eaf XML)."""
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<ANNOTATION_DOCUMENT AUTHOR="Telemeta 2.0" FORMAT="3.0" VERSION="3.0" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">',
        '  <HEADER MEDIA_FILE="" TIME_UNITS="milliseconds">',
    ]
    if item.file:
        lines.append(f'    <MEDIA_DESCRIPTOR MEDIA_URL="{escape(item.file.url)}" MIME_TYPE="{escape(item.mimetype or "audio/wav")}"/>')
    lines.append('  </HEADER>')

    lines.append('  <TIME_ORDER>')
    ordered = list(markers.order_by('time'))
    for idx, m in enumerate(ordered, start=1):
        start_ms = int(round(float(m.time) * 1000))
        end_ms = start_ms + 1000
        lines.append(f'    <TIME_SLOT TIME_SLOT_ID="ts{idx}a" TIME_VALUE="{start_ms}"/>')
        lines.append(f'    <TIME_SLOT TIME_SLOT_ID="ts{idx}b" TIME_VALUE="{end_ms}"/>')
    lines.append('  </TIME_ORDER>')

    lines.append('  <TIER LINGUISTIC_TYPE_REF="default-lt" TIER_ID="Telemeta Markers">')
    for idx, m in enumerate(ordered, start=1):
        label = m.title
        if m.description:
            label = f'{m.title} — {m.description}'
        lines.append('    <ANNOTATION>')
        lines.append(
            f'      <ALIGNABLE_ANNOTATION ANNOTATION_ID="a{idx}" '
            f'TIME_SLOT_REF1="ts{idx}a" TIME_SLOT_REF2="ts{idx}b">'
        )
        lines.append(f'        <ANNOTATION_VALUE>{escape(label)}</ANNOTATION_VALUE>')
        lines.append('      </ALIGNABLE_ANNOTATION>')
        lines.append('    </ANNOTATION>')
    lines.append('  </TIER>')
    lines.append('  <LINGUISTIC_TYPE GRAPHIC_REFERENCES="false" LINGUISTIC_TYPE_ID="default-lt" TIME_ALIGNABLE="true"/>')
    lines.append('</ANNOTATION_DOCUMENT>')
    return '\n'.join(lines)


def export_markers_csv(item, markers):
    """Export timecoded MediaItemMarkers to UTF-8 CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(['public_id', 'item_code', 'time_seconds', 'title', 'description', 'author'])
    for m in markers.order_by('time'):
        writer.writerow([
            m.public_id,
            item.code,
            f'{float(m.time):.3f}',
            m.title,
            m.description,
            m.author.username if m.author else '',
        ])
    return buf.getvalue()
