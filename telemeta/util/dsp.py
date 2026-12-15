# -*- coding: utf-8 -*-
"""Ethnomusicology-grade Python 3 DSP/MIR engine & scientific graphers (Praat / Sonic Visualiser / TimeSide).

Supports native .ogg, .flac, and .wav decoding via soundfile (with scipy/ffmpeg fallbacks),
Narrowband & Broadband STFT spectrograms (Inferno & Praat Grayscale), time & amplitude rulers,
Waveform Centroid, microtonal Pitch (F0 + cents), and ELAN (.eaf) / CSV marker exports.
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

try:
    import soundfile as sf
except ImportError:
    sf = None

NOTE_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']

GRAPHERS = [
    ('waveform_centroid', 'Waveform Centroid'),
    ('spectrogram_log', 'Log Spectrogram (Narrowband)'),
    ('spectrogram_broadband', 'Broadband Spectrogram (Formants/Attacks)'),
    ('spectrogram_praat', 'Praat Grayscale Spectrogram'),
    ('spectrogram_linear', 'Linear Spectrogram'),
    ('waveform_simple', 'Waveform (Peak + RMS)'),
    ('pitch_rms', 'Pitch (F0 + Cents) & Energy'),
]


def _build_inferno_lut():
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


def _build_praat_gray_lut():
    """Classic Praat/academic publication white-background grayscale spectrogram LUT."""
    vals = (255 - np.linspace(0, 245, 256)).astype(np.uint8)
    return np.stack([vals, vals, vals], axis=1)


INFERNO_LUT = _build_inferno_lut()
PRAAT_GRAY_LUT = _build_praat_gray_lut()


def hz_to_note_cents(freq_hz):
    """Return musical note name and microtonal cents deviation (e.g., 'F#4 +14¢')."""
    if not freq_hz or freq_hz <= 20.0:
        return ''
    midi_float = 69.0 + 12.0 * math.log2(freq_hz / 440.0)
    midi_nearest = int(round(midi_float))
    cents = int(round((midi_float - midi_nearest) * 100))
    note = NOTE_NAMES[midi_nearest % 12]
    octave = (midi_nearest // 12) - 1
    sign = '+' if cents >= 0 else ''
    return f'{note}{octave} {sign}{cents}¢'


def hz_to_note(freq_hz):
    return hz_to_note_cents(freq_hz)


def load_pcm(file_path):
    """Load mono float32 samples in [-1, 1], sample rate, and channel count.

    Uses soundfile (supports .ogg, .flac, .wav) first, then scipy.io.wavfile, then ffmpeg.
    """
    if not file_path or not os.path.exists(file_path):
        raise FileNotFoundError(f'Audio file not found: {file_path}')

    if sf is not None:
        try:
            data, sr = sf.read(file_path, dtype='float32', always_2d=True)
            channels = data.shape[1]
            mono = data.mean(axis=1)
            return mono, int(sr), int(channels)
        except Exception:
            pass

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
        raise RuntimeError('soundfile or ffmpeg is required to decode this audio format')

    sr = 22050
    proc = subprocess.run(
        [ffmpeg, '-v', 'quiet', '-i', file_path, '-f', 'f32le', '-ac', '1', '-ar', str(sr), 'pipe:1'],
        capture_output=True,
        timeout=30,
        check=True,
    )
    return np.frombuffer(proc.stdout, dtype=np.float32), sr, 1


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
    frame_len = min(len(samples), int(sr * 0.20))
    if frame_len < 256:
        return None
    # Sample up to 60 evenly spaced windows for speed on long field recordings
    n_steps = min(60, max(1, (len(samples) - frame_len) // max(1, frame_len // 2)))
    starts = np.linspace(0, max(0, len(samples) - frame_len), n_steps).astype(int)
    best_rms = 0.0
    best_frame = samples[:frame_len]
    for s0 in starts:
        seg = samples[s0:s0 + frame_len]
        rms = float(np.sqrt(np.mean(seg * seg)))
        if rms > best_rms:
            best_rms = rms
            best_frame = seg
    f0 = _estimate_f0_frame(best_frame, sr)
    return round(f0, 1) if f0 else None


def _draw_time_ruler(draw, duration, x0, x1, y_bottom, light_bg=False):
    """Draw an accurate ethnomusicological time axis ruler (mm:ss)."""
    if duration <= 0:
        return
    plot_w = x1 - x0
    # Choose clean tick step
    for step in (1, 2, 5, 10, 15, 30, 60):
        if duration / step <= 12:
            tick_step = step
            break
    else:
        tick_step = 60

    bar_fill = (241, 245, 249) if light_bg else (15, 23, 42)
    text_fill = (30, 41, 59) if light_bg else (203, 213, 225)
    tick_fill = (100, 116, 139)

    draw.rectangle([(x0, y_bottom - 18), (x1, y_bottom)], fill=bar_fill)
    draw.line([(x0, y_bottom - 18), (x1, y_bottom - 18)], fill=tick_fill, width=1)

    t = 0
    while t <= duration:
        x = int(x0 + (t / duration) * plot_w)
        draw.line([(x, y_bottom - 18), (x, y_bottom - 13)], fill=tick_fill, width=1)
        m, s = divmod(int(t), 60)
        label = f'{m}:{s:02d}'
        if x + 28 < x1:
            draw.text((x + 3, y_bottom - 15), label, fill=text_fill)
        t += tick_step


def analyze_audio(file_path):
    """Compute ethnomusicological DSP/MIR descriptors."""
    samples, sr, channels = load_pcm(file_path)
    n_samples = len(samples)
    duration = n_samples / float(sr) if sr else 0.0

    rms = float(np.sqrt(np.mean(samples * samples))) if n_samples else 0.0
    peak = float(np.max(np.abs(samples))) if n_samples else 0.0
    rms_db = round(20.0 * math.log10(max(rms, 1e-6)), 1)
    peak_db = round(20.0 * math.log10(max(peak, 1e-6)), 1)

    # Analyze up to first 60s for responsive MIR descriptors on multi-minute field tapes
    ana_samples = samples[:min(n_samples, sr * 60)]
    nperseg = min(2048, max(256, len(ana_samples) // 8))
    noverlap = int(nperseg * 0.75)
    freqs, times, Sxx = signal.spectrogram(ana_samples, fs=sr, window='hann', nperseg=nperseg, noverlap=noverlap)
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

    f0_hz = _estimate_f0_hz(ana_samples, sr)
    f0_note = hz_to_note_cents(f0_hz) if f0_hz else ''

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


def _render_spectrogram(samples, sr, width, height, log_scale=True, broadband=False, praat_gray=False):
    """Render high-resolution STFT spectrogram (Narrowband ~46ms or Broadband ~6ms) with Hz grid, dB bar & time ruler."""
    duration = len(samples) / float(sr) if sr else 0.0
    # Downsample to <= 22050 Hz for clean 0-11 kHz musicology spectrum & fast rendering on long recordings
    if sr > 22050:
        decim = int(round(sr / 22050.0))
        if decim >= 2:
            samples = samples[::decim]
            sr = sr // decim

    # Narrowband (~46ms, 1024-2048pt) resolves harmonics/vibrato; Broadband (~6-10ms, 128-256pt) resolves attacks/formants
    if broadband:
        nperseg = min(256, max(64, int(sr * 0.008)))
    else:
        nperseg = min(2048, max(512, int(sr * 0.046)))
    nperseg = min(nperseg, max(64, len(samples) // 4))
    hop = max(32, len(samples) // max(width, 600))
    noverlap = max(0, min(nperseg - 1, nperseg - hop))

    freqs, _, Sxx = signal.spectrogram(
        samples, fs=sr, window='hann', nperseg=nperseg, noverlap=noverlap, scaling='spectrum'
    )
    db = 10.0 * np.log10(np.maximum(Sxx, 1e-12))
    db_max = float(np.percentile(db, 99.5)) if db.size else 0.0
    db_min = db_max - 70.0
    norm = np.clip((db - db_min) / max(1e-6, db_max - db_min), 0.0, 1.0)

    nyq = sr / 2.0
    f_min = 50.0
    plot_h = height - 18  # reserve 18px bottom for time ruler
    plot_w = width - 48   # reserve 48px right for dB colorbar

    if log_scale:
        target_freqs = np.geomspace(f_min, nyq, plot_h)
    else:
        target_freqs = np.linspace(0.0, nyq, plot_h)

    t_len = norm.shape[1]
    freq_interp = np.empty((plot_h, t_len), dtype=np.float32)
    for col in range(t_len):
        freq_interp[:, col] = np.interp(target_freqs, freqs, norm[:, col])
    freq_interp = freq_interp[::-1, :]

    gray_img = Image.fromarray((freq_interp * 255).astype(np.uint8), mode='L')
    gray_img = gray_img.resize((plot_w, plot_h), Image.Resampling.BILINEAR)
    idx_arr = np.asarray(gray_img, dtype=np.uint8)
    lut = PRAAT_GRAY_LUT if praat_gray else INFERNO_LUT
    rgb = lut[idx_arr]

    bg = (248, 250, 252) if praat_gray else (10, 14, 26)
    canvas = Image.new('RGB', (width, height), bg)
    canvas.paste(Image.fromarray(rgb, mode='RGB'), (0, 0))
    draw = ImageDraw.Draw(canvas)

    grid_col = (180, 188, 200) if praat_gray else (80, 92, 115)
    lbl_bg = (255, 255, 255) if praat_gray else (10, 14, 26)
    lbl_fg = (15, 23, 42) if praat_gray else (226, 232, 240)

    if log_scale:
        ticks = [f for f in [100, 220, 440, 880, 2000, 4000, 8000] if f_min < f < nyq]
        for f in ticks:
            frac = (math.log(f) - math.log(f_min)) / (math.log(nyq) - math.log(f_min))
            y = int(round((1.0 - frac) * (plot_h - 1)))
            draw.line([(0, y), (plot_w - 1, y)], fill=grid_col, width=1)
            label = f'{f // 1000}kHz' if f >= 1000 else (f'{f}Hz (A4)' if f == 440 else f'{f}Hz')
            draw.rectangle([(4, max(2, y - 11)), (64 if f == 440 else 44, min(plot_h - 2, y + 1))], fill=lbl_bg)
            draw.text((6, max(2, y - 11)), label, fill=lbl_fg)
    else:
        step = 2000 if nyq >= 8000 else 1000
        for f in range(step, int(nyq), step):
            frac = f / nyq
            y = int(round((1.0 - frac) * (plot_h - 1)))
            draw.line([(0, y), (plot_w - 1, y)], fill=grid_col, width=1)
            label = f'{f // 1000} kHz'
            draw.rectangle([(4, max(2, y - 11)), (48, min(plot_h - 2, y + 1))], fill=lbl_bg)
            draw.text((6, max(2, y - 11)), label, fill=lbl_fg)

    # dB colorbar
    bar_x0 = plot_w + 8
    bar_x1 = plot_w + 18
    for y in range(14, plot_h - 14):
        val = int(round(255 * (1.0 - (y - 14) / max(1, plot_h - 28))))
        c = tuple(int(v) for v in lut[max(0, min(255, val))])
        draw.line([(bar_x0, y), (bar_x1, y)], fill=c)
    draw.text((bar_x1 + 3, 10), '0dB', fill=lbl_fg)
    draw.text((bar_x1 + 3, plot_h // 2 - 5), '-35', fill=grid_col)
    draw.text((bar_x1 + 3, plot_h - 22), '-70', fill=grid_col)

    _draw_time_ruler(draw, duration, 0, plot_w, height, light_bg=praat_gray)
    return canvas


def _render_waveform(samples, sr, width, height, centroid_color=False):
    """Render accurate Waveform Simple or TimeSide-style Waveform Centroid with amplitude & time rulers."""
    duration = len(samples) / float(sr) if sr else 0.0
    img = Image.new('RGB', (width, height), (15, 23, 42))
    draw = ImageDraw.Draw(img)

    plot_h = height - 18
    mid = plot_h // 2

    # Amplitude gridlines (+1.0, +0.5, 0.0, -0.5, -1.0)
    for frac, lbl in ((0.08, '+1.0'), (0.29, '+0.5'), (0.50, ' 0.0'), (0.71, '-0.5'), (0.92, '-1.0')):
        y = int(plot_h * frac)
        draw.line([(36, y), (width, y)], fill=(30, 41, 59), width=1)
        draw.text((4, max(2, y - 5)), lbl, fill=(148, 163, 184))

    n = len(samples)
    if n == 0:
        return img

    plot_x0 = 36
    plot_w = width - plot_x0

    centroids = None
    if centroid_color:
        ds = samples[::max(1, sr // 11025)] if sr > 11025 else samples
        ds_sr = sr // max(1, sr // 11025) if sr > 11025 else sr
        nperseg = min(512, max(128, len(ds) // 16))
        hop = max(32, len(ds) // max(plot_w, 400))
        freqs, _, Sxx = signal.spectrogram(ds, fs=ds_sr, nperseg=nperseg, noverlap=max(0, nperseg - hop))
        mag = np.sqrt(np.maximum(Sxx, 1e-12))
        c_frames = np.sum(freqs[:, None] * mag, axis=0) / (np.sum(mag, axis=0) + 1e-12)
        centroids = np.interp(np.linspace(0, max(0, len(c_frames) - 1), plot_w), np.arange(len(c_frames)), c_frames)
        c_min = float(np.percentile(centroids, 5)) if centroids.size else 200.0
        c_max = float(np.percentile(centroids, 95)) if centroids.size else 3000.0

    step = max(1.0, n / float(plot_w))
    amp_scale = (plot_h * 0.42)
    for i in range(plot_w):
        s0 = int(i * step)
        s1 = min(n, max(s0 + 1, int((i + 1) * step)))
        seg = samples[s0:s1]
        if seg.size == 0:
            continue
        x = plot_x0 + i
        vmin = float(np.min(seg))
        vmax = float(np.max(seg))
        vrms = float(np.sqrt(np.mean(seg * seg)))

        y_top = int(mid - vmax * amp_scale)
        y_bot = int(mid - vmin * amp_scale)
        y_rms_top = int(mid - vrms * amp_scale)
        y_rms_bot = int(mid + vrms * amp_scale)

        if centroid_color and centroids is not None:
            t = (float(centroids[i]) - c_min) / max(1.0, c_max - c_min)
            t = max(0.0, min(1.0, t))
            r = int(245 * (1.0 - t) + 56 * t)
            g = int(115 * (1.0 - abs(2 * t - 1)) + 90)
            b = int(45 * (1.0 - t) + 248 * t)
            draw.line([(x, y_top), (x, y_bot)], fill=(r, min(255, g), b))
        else:
            draw.line([(x, y_top), (x, y_bot)], fill=(100, 116, 139))
            draw.line([(x, y_rms_top), (x, y_rms_bot)], fill=(249, 115, 22))

    draw.line([(plot_x0, mid), (width, mid)], fill=(71, 85, 105), width=1)
    _draw_time_ruler(draw, duration, plot_x0, width, height, light_bg=False)
    return img


def _render_pitch_rms(samples, sr, width, height):
    """Render Pitch (F0) contour on log-Hz axis with musical note reference lines + RMS loudness curve."""
    duration = len(samples) / float(sr) if sr else 0.0
    img = Image.new('RGB', (width, height), (15, 23, 42))
    draw = ImageDraw.Draw(img)

    plot_h = height - 18
    f_min, f_max = 65.0, 1200.0
    for f, lbl in [(110, '110Hz A2'), (220, '220Hz A3'), (440, '440Hz A4'), (880, '880Hz A5')]:
        frac = (math.log(f) - math.log(f_min)) / (math.log(f_max) - math.log(f_min))
        y = int(round((1.0 - frac) * (plot_h - 18) + 9))
        draw.line([(0, y), (width, y)], fill=(30, 41, 59), width=1)
        draw.text((6, max(2, y - 11)), lbl, fill=(148, 163, 184))

    n_frames = 220
    frame_len = max(512, int(sr * 0.05))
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
        ry = int(round((1.0 - (rms_db + 60.0) / 60.0) * (plot_h - 18) + 9))
        rms_pts.append((x, ry))

        f0 = _estimate_f0_frame(seg, sr)
        if f0 and f_min <= f0 <= f_max:
            frac = (math.log(f0) - math.log(f_min)) / (math.log(f_max) - math.log(f_min))
            fy = int(round((1.0 - frac) * (plot_h - 18) + 9))
            f0_pts.append((x, fy))
        else:
            f0_pts.append(None)

    if len(rms_pts) > 1:
        draw.line(rms_pts, fill=(56, 189, 248), width=2)

    prev = None
    for pt in f0_pts:
        if pt and prev and abs(pt[1] - prev[1]) < plot_h * 0.35:
            draw.line([prev, pt], fill=(251, 146, 60), width=3)
        elif pt:
            draw.ellipse([(pt[0] - 2, pt[1] - 2), (pt[0] + 2, pt[1] + 2)], fill=(251, 146, 60))
        prev = pt

    draw.text((width - 265, 6), 'Orange: Pitch F0 (Hz) | Blue: RMS (dB)', fill=(226, 232, 240))
    _draw_time_ruler(draw, duration, 0, width, height, light_bg=False)
    return img


def render_grapher_png(file_path, grapher_id='spectrogram_log', width=1200, height=260):
    """Render the requested ethnomusicology grapher and return PNG bytes."""
    samples, sr, _ = load_pcm(file_path)
    width = max(400, min(2400, int(width)))
    height = max(120, min(600, int(height)))

    if grapher_id == 'spectrogram_log':
        img = _render_spectrogram(samples, sr, width, height, log_scale=True, broadband=False, praat_gray=False)
    elif grapher_id == 'spectrogram_broadband':
        img = _render_spectrogram(samples, sr, width, height, log_scale=True, broadband=True, praat_gray=False)
    elif grapher_id == 'spectrogram_praat':
        img = _render_spectrogram(samples, sr, width, height, log_scale=True, broadband=False, praat_gray=True)
    elif grapher_id == 'spectrogram_linear':
        img = _render_spectrogram(samples, sr, width, height, log_scale=False, broadband=False, praat_gray=False)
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
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<ANNOTATION_DOCUMENT AUTHOR="Telemeta 2.0" FORMAT="3.0" VERSION="3.0" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">',
        '  <HEADER MEDIA_FILE="" TIME_UNITS="milliseconds">',
    ]
    if item.file:
        lines.append(f'    <MEDIA_DESCRIPTOR MEDIA_URL="{escape(item.file.url)}" MIME_TYPE="{escape(item.mimetype or "audio/ogg")}"/>')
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
        label = f'{m.title} — {m.description}' if m.description else m.title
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
