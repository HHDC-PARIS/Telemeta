# -*- coding: utf-8 -*-
"""Modernized archival workflows: Upload Audio Item, Edit Metadata, and Create Collection."""

import os
from django import forms
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from telemeta.models import Location, MediaCollection, MediaItem
from telemeta.util.dsp import analyze_audio
from telemeta.api import _persist_analysis


class ItemUploadForm(forms.ModelForm):
    class Meta:
        model = MediaItem
        fields = [
            'code', 'title', 'collection', 'location',
            'collector', 'recorded_from_date', 'public_access', 'comment', 'file',
        ]
        widgets = {
            'recorded_from_date': forms.DateInput(attrs={'type': 'date'}),
            'comment': forms.Textarea(attrs={'rows': 3}),
        }


class CollectionCreateForm(forms.ModelForm):
    class Meta:
        model = MediaCollection
        fields = ['code', 'title', 'creator', 'collector', 'year_published', 'public_access', 'description']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
        }


def item_upload(request):
    """Upload a new audio recording and run automatic DSP/MIR analysis."""
    if request.method == 'POST':
        form = ItemUploadForm(request.POST, request.FILES)
        if form.is_valid():
            item = form.save()
            if item.file and os.path.exists(item.file.path):
                try:
                    result = analyze_audio(item.file.path)
                    _persist_analysis(item, result)
                except Exception:
                    pass
            messages.success(request, f'Recording "{item.title or item.code}" uploaded and analyzed.')
            return redirect('telemeta-item-detail', public_id=item.public_id)
    else:
        form = ItemUploadForm(initial={'public_access': 'full'})
    return render(request, 'telemeta/workbench_form.html', {
        'form': form,
        'page_heading': 'Upload Audio Recording',
        'submit_label': 'Upload & Analyze',
    })


def item_edit_modern(request, public_id):
    """Edit an existing audio item's metadata or file."""
    from django.http import Http404
    try:
        item = MediaItem.objects.get(public_id=public_id)
    except MediaItem.DoesNotExist:
        raise Http404
    if request.method == 'POST':
        form = ItemUploadForm(request.POST, request.FILES, instance=item)
        if form.is_valid():
            item = form.save()
            if 'file' in request.FILES and item.file and os.path.exists(item.file.path):
                try:
                    result = analyze_audio(item.file.path)
                    _persist_analysis(item, result)
                except Exception:
                    pass
            messages.success(request, f'Updated metadata for "{item.title or item.code}".')
            return redirect('telemeta-item-detail', public_id=item.public_id)
    else:
        form = ItemUploadForm(instance=item)
    return render(request, 'telemeta/workbench_form.html', {
        'form': form,
        'page_heading': f'Edit Recording — {item.title or item.code}',
        'submit_label': 'Save Changes',
        'cancel_url': f'/archives/items/{item.public_id}/',
    })


def collection_create(request):
    """Create a new ethnomusicology collection."""
    if request.method == 'POST':
        form = CollectionCreateForm(request.POST)
        if form.is_valid():
            col = form.save()
            messages.success(request, f'Collection "{col.title or col.code}" created.')
            return redirect('telemeta-collection-detail', public_id=col.public_id)
    else:
        form = CollectionCreateForm(initial={'public_access': 'full'})
    return render(request, 'telemeta/workbench_form.html', {
        'form': form,
        'page_heading': 'Create New Collection',
        'submit_label': 'Create Collection',
    })


def _get_transcoded_audio_path(src_path, item_code, target_format):
    """Transcode and cache audio to universal browser format (mp3 or wav) via soundfile."""
    from django.conf import settings
    import soundfile as sf

    ext = '.mp3' if target_format == 'mp3' else '.wav'
    src_ext = os.path.splitext(src_path)[1].lower()
    if src_ext == ext:
        return src_path

    cache_dir = os.path.join(getattr(settings, 'TELEMETA_CACHE_DIR', '/tmp/telemeta_cache'), 'audio')
    os.makedirs(cache_dir, exist_ok=True)
    safe_code = ''.join(c if c.isalnum() or c in ('-', '_') else '_' for c in str(item_code))
    cache_path = os.path.join(cache_dir, f'{safe_code}{ext}')

    src_mtime = os.path.getmtime(src_path)
    if os.path.exists(cache_path) and os.path.getsize(cache_path) > 0 and os.path.getmtime(cache_path) >= src_mtime:
        return cache_path

    data, sr = sf.read(src_path, dtype='float32')
    tmp_path = f'{cache_path}.tmp{ext}'
    sf_format = 'MP3' if target_format == 'mp3' else 'WAV'
    sf.write(tmp_path, data, sr, format=sf_format)
    os.replace(tmp_path, cache_path)
    return cache_path


def stream_item_audio(request, public_id):
    """Stream item audio with cached MP3/WAV transcoding and full HTTP Byte-Range (206) support."""
    import mimetypes
    import re
    from django.http import Http404, HttpResponse, StreamingHttpResponse

    try:
        item = MediaItem.objects.get(public_id=public_id)
    except MediaItem.DoesNotExist:
        raise Http404

    if not item.file or not os.path.exists(item.file.path):
        raise Http404

    req_format = (request.GET.get('format') or '').strip().lower()
    src_path = item.file.path

    if req_format == 'mp3':
        path = _get_transcoded_audio_path(src_path, item.code, 'mp3')
        content_type = 'audio/mpeg'
    elif req_format == 'wav':
        path = _get_transcoded_audio_path(src_path, item.code, 'wav')
        content_type = 'audio/wav'
    else:
        path = src_path
        content_type = item.mimetype or mimetypes.guess_type(path)[0] or 'audio/wav'

    file_size = os.path.getsize(path)
    range_header = request.META.get('HTTP_RANGE', '').strip()

    if request.method == 'HEAD':
        resp = HttpResponse(status=200, content_type=content_type)
        resp['Content-Length'] = str(file_size)
        resp['Accept-Ranges'] = 'bytes'
        resp['Cache-Control'] = 'public, max-age=3600'
        return resp

    def _file_iterator(file_path, offset, length, chunk_size=65536):
        with open(file_path, 'rb') as f:
            f.seek(offset)
            remaining = length
            while remaining > 0:
                chunk = f.read(min(chunk_size, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
                yield chunk

    if range_header:
        m = re.match(r'bytes=(\d*)-(\d*)', range_header)
        if m:
            start_str, end_str = m.groups()
            start = int(start_str) if start_str else 0
            end = int(end_str) if end_str else file_size - 1
            if end >= file_size:
                end = file_size - 1
            if start > end or start >= file_size:
                resp = HttpResponse(status=416)
                resp['Content-Range'] = f'bytes */{file_size}'
                return resp
            length = end - start + 1
            resp = StreamingHttpResponse(_file_iterator(path, start, length), status=206, content_type=content_type)
            resp['Content-Length'] = str(length)
            resp['Content-Range'] = f'bytes {start}-{end}/{file_size}'
            resp['Accept-Ranges'] = 'bytes'
            resp['Cache-Control'] = 'public, max-age=3600'
            return resp

    resp = StreamingHttpResponse(_file_iterator(path, 0, file_size), status=200, content_type=content_type)
    resp['Content-Length'] = str(file_size)
    resp['Accept-Ranges'] = 'bytes'
    resp['Cache-Control'] = 'public, max-age=3600'
    return resp


def item_grapher_png(request, public_id, grapher_id):
    """Serve cached high-resolution scientific grapher PNG (STFT Spectrograms, Centroid, Waveform, F0/RMS)."""
    from django.conf import settings
    from django.http import Http404, HttpResponse
    from telemeta.util.dsp import render_grapher_png

    try:
        item = MediaItem.objects.get(public_id=public_id)
    except MediaItem.DoesNotExist:
        raise Http404

    if not item.file or not os.path.exists(item.file.path):
        raise Http404

    width = int(request.GET.get('w', 1200))
    height = int(request.GET.get('h', 260))
    fmax_raw = request.GET.get('fmax', '').strip()
    fmax = float(fmax_raw) if fmax_raw.isdigit() and int(fmax_raw) >= 500 else None
    db_raw = request.GET.get('db', '70').strip()
    db_range = float(db_raw) if db_raw.isdigit() else 70.0
    window = request.GET.get('win', 'hann').strip().lower()
    if window not in ('hann', 'hamming', 'blackman'):
        window = 'hann'
    a4_raw = request.GET.get('a4', '440').strip()
    a4_hz = float(a4_raw) if a4_raw.isdigit() and 380 <= int(a4_raw) <= 480 else 440.0

    cache_dir = os.path.join(getattr(settings, 'TELEMETA_CACHE_DIR', '/tmp/telemeta_cache'), 'graphers')
    os.makedirs(cache_dir, exist_ok=True)
    fmax_tag = int(fmax) if fmax else 'nyq'
    cache_path = os.path.join(cache_dir, f'{item.code}_{grapher_id}_{width}x{height}_{fmax_tag}_{int(db_range)}_{window}_{int(a4_hz)}.png')

    src_mtime = os.path.getmtime(item.file.path)
    if os.path.exists(cache_path) and os.path.getmtime(cache_path) >= src_mtime:
        with open(cache_path, 'rb') as f:
            png_bytes = f.read()
    else:
        png_bytes = render_grapher_png(
            item.file.path, grapher_id=grapher_id, width=width, height=height,
            fmax=fmax, db_range=db_range, window=window, a4_hz=a4_hz,
        )
        with open(cache_path, 'wb') as f:
            f.write(png_bytes)

    resp = HttpResponse(png_bytes, content_type='image/png')
    resp['Cache-Control'] = 'public, max-age=3600'
    if request.GET.get('download') == '1':
        resp['Content-Disposition'] = f'attachment; filename="{item.code}_{grapher_id}.png"'
    return resp
