# -*- coding: utf-8 -*-
"""Modern Python 3 DSP/MIR audio analysis engine replacing legacy TimeSide.

Uses NumPy + SciPy (plus optional ffmpeg decoding for non-WAV formats) to compute
ethnomusicological acoustic descriptors, waveform envelopes, and log-frequency
spectrograms, and exports timecoded annotations to ELAN (.eaf) and CSV.
"""

import csv
import io
import math
import os
import shutil
import subprocess
from xml.sax.saxutils import escape

import numpy as np
from scipy import signal
from scipy.io import wavfile

NOTE_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']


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


def _estimate_f0_hz(samples, sr):
    """Estimate dominant fundamental frequency (F0) via windowed autocorrelation."""
    frame_len = min(len(samples), int(sr * 0.25))
    if frame_len < 256:
        return None
    # Pick highest-energy segment
    hop = max(1, frame_len // 2)
    best_rms = 0.0
    best_frame = samples[:frame_len]
    for start in range(0, max(1, len(samples) - frame_len), hop):
        seg = samples[start:start + frame_len]
        rms = float(np.sqrt(np.mean(seg * seg)))
        if rms > best_rms:
            best_rms = rms
            best_frame = seg

    if best_rms < 1e-4:
        return None

    win = best_frame * np.hanning(len(best_frame))
    corr = signal.correlate(win, win, mode='full')
    corr = corr[len(corr) // 2:]

    min_lag = max(1, int(sr / 1200.0))  # up to 1200 Hz
    max_lag = min(len(corr) - 1, int(sr / 65.0))  # down to 65 Hz
    if max_lag <= min_lag:
        return None

    peak_lag = min_lag + int(np.argmax(corr[min_lag:max_lag]))
    if corr[peak_lag] <= 0:
        return None
    return round(float(sr) / peak_lag, 1)


def analyze_audio(file_path, waveform_bins=180, spec_time_bins=140, spec_freq_bins=48):
    """Compute ethnomusicological DSP/MIR descriptors, waveform peaks, and log spectrogram."""
    samples, sr, channels = load_pcm(file_path)
    n_samples = len(samples)
    duration = n_samples / float(sr) if sr else 0.0

    # Loudness (RMS & Peak dBFS)
    rms = float(np.sqrt(np.mean(samples * samples))) if n_samples else 0.0
    peak = float(np.max(np.abs(samples))) if n_samples else 0.0
    rms_db = round(20.0 * math.log10(max(rms, 1e-6)), 1)
    peak_db = round(20.0 * math.log10(max(peak, 1e-6)), 1)

    # Spectrogram (STFT)
    nperseg = min(1024, max(64, n_samples // 8))
    noverlap = nperseg // 2
    freqs, times, Sxx = signal.spectrogram(samples, fs=sr, nperseg=nperseg, noverlap=noverlap)
    mag = np.sqrt(np.maximum(Sxx, 1e-12))

    # Spectral Centroid (Hz)
    mag_sum = np.sum(mag, axis=0) + 1e-12
    centroid_per_frame = np.sum(freqs[:, None] * mag, axis=0) / mag_sum
    spectral_centroid_hz = round(float(np.mean(centroid_per_frame)), 1) if centroid_per_frame.size else 0.0

    # Onset detection & Tempo (BPM) via positive spectral flux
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

    # Dominant Pitch (F0)
    f0_hz = _estimate_f0_hz(samples, sr)
    f0_note = hz_to_note(f0_hz) if f0_hz else ''

    # Waveform peaks
    block = max(1, n_samples // waveform_bins)
    wf_peaks = []
    for i in range(waveform_bins):
        seg = samples[i * block:(i + 1) * block]
        wf_peaks.append(float(np.max(np.abs(seg))) if seg.size else 0.0)
    wf_max = max(wf_peaks) if wf_peaks else 1.0
    wf_peaks = [round(v / (wf_max or 1.0), 4) for v in wf_peaks]

    # Compact log-frequency spectrogram matrix (freq_bins x time_bins) normalized 0..1
    log_db = 10.0 * np.log10(np.maximum(Sxx, 1e-10))
    db_max = float(np.max(log_db)) if log_db.size else 0.0
    db_min = db_max - 70.0
    norm_spec = np.clip((log_db - db_min) / max(1e-6, db_max - db_min), 0.0, 1.0)

    # Resample spectrogram to compact grid for fast browser canvas rendering
    f_idx = np.linspace(0, max(0, norm_spec.shape[0] - 1), spec_freq_bins).astype(int)
    t_idx = np.linspace(0, max(0, norm_spec.shape[1] - 1), spec_time_bins).astype(int)
    compact_spec = norm_spec[np.ix_(f_idx, t_idx)]
    # Quantize to 0..255 ints for compact JSON payload
    spec_grid = (compact_spec * 255).astype(int).tolist()

    return {
        'duration': round(duration, 2),
        'samplerate': sr,
        'channels': channels,
        'rms_db': rms_db,
        'peak_db': peak_db,
        'spectral_centroid_hz': spectral_centroid_hz,
        'dominant_f0_hz': f0_hz,
        'dominant_note': f0_note,
        'onset_count': onset_count,
        'estimated_bpm': bpm,
        'waveform_peaks': wf_peaks,
        'spectrogram': {
            'freq_bins': spec_freq_bins,
            'time_bins': spec_time_bins,
            'max_freq_hz': int(sr // 2),
            'grid': spec_grid,
        },
    }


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

    # Time slots
    lines.append('  <TIME_ORDER>')
    ordered = list(markers.order_by('time'))
    for idx, m in enumerate(ordered, start=1):
        start_ms = int(round(float(m.time) * 1000))
        end_ms = start_ms + 1000
        lines.append(f'    <TIME_SLOT TIME_SLOT_ID="ts{idx}a" TIME_VALUE="{start_ms}"/>')
        lines.append(f'    <TIME_SLOT TIME_SLOT_ID="ts{idx}b" TIME_VALUE="{end_ms}"/>')
    lines.append('  </TIME_ORDER>')

    # Tier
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
