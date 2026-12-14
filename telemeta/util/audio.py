# -*- coding: utf-8 -*-
"""Native audio metadata and streaming helpers replacing legacy TimeSide."""

import json
import mimetypes
import os
import shutil
import subprocess
import wave


SUPPORTED_EXPORT_FORMATS = [
    {'id': 'wav', 'extension': 'wav', 'mime_type': 'audio/wav', 'name': 'WAV'},
    {'id': 'mp3', 'extension': 'mp3', 'mime_type': 'audio/mpeg', 'name': 'MP3'},
    {'id': 'ogg', 'extension': 'ogg', 'mime_type': 'audio/ogg', 'name': 'OGG'},
    {'id': 'flac', 'extension': 'flac', 'mime_type': 'audio/flac', 'name': 'FLAC'},
]


def get_audio_metadata(file_path):
    """Extract duration, sample rate, channels, and mime type from an audio file.

    Uses ffprobe when available, falling back to Python's stdlib wave module.
    """
    info = {
        'duration': None,
        'samplerate': None,
        'channels': None,
        'mime_type': mimetypes.guess_type(file_path)[0] or 'application/octet-stream',
    }
    if not file_path or not os.path.exists(file_path):
        return info

    ffprobe = shutil.which('ffprobe')
    if ffprobe:
        try:
            res = subprocess.run(
                [
                    ffprobe,
                    '-v', 'quiet',
                    '-print_format', 'json',
                    '-show_format',
                    '-show_streams',
                    file_path,
                ],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            if res.returncode == 0 and res.stdout:
                data = json.loads(res.stdout)
                fmt = data.get('format', {})
                if fmt.get('duration'):
                    info['duration'] = float(fmt['duration'])
                for stream in data.get('streams', []):
                    if stream.get('codec_type') == 'audio':
                        if stream.get('sample_rate'):
                            info['samplerate'] = int(stream['sample_rate'])
                        if stream.get('channels'):
                            info['channels'] = int(stream['channels'])
                        break
                return info
        except Exception:
            pass

    if file_path.lower().endswith('.wav'):
        try:
            with wave.open(file_path, 'rb') as wf:
                frames = wf.getnframes()
                rate = wf.getframerate()
                info['samplerate'] = rate
                info['channels'] = wf.getnchannels()
                if rate:
                    info['duration'] = frames / float(rate)
        except Exception:
            pass

    return info
