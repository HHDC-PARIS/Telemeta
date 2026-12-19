# -*- coding: utf-8 -*-
"""Member library views: Saved Recordings, My Field Notes, Transcription Logs and
the Acoustic Taxonomy (Hornbostel-Sachs) reference page."""

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from telemeta.models import FieldNote, Instrument, MediaItem, SavedRecording

HORNBOSTEL_SACHS = [
    ('1', 'Idiophones', 'Instruments that sound by the vibration of their own body.',
     [('11', 'Struck', ['gong', 'xylophone', 'gamelan', 'bell', 'sonnaille', 'metallophone', 'idiophone', 'clapper']),
      ('12', 'Plucked', ['mbira', 'sanza', 'jew']),
      ('13', 'Friction & rattles', ['rattle', 'maraca', 'shaker'])]),
    ('2', 'Membranophones', 'Instruments that sound by a stretched membrane.',
     [('21', 'Struck drums', ['drum', 'djembe', 'tabla', 'tambour', 'darbuka', 'tombak', 'daf']),
      ('22', 'Friction drums', ['friction']),
      ('23', 'Singing membranes', ['kazoo', 'mirliton'])]),
    ('3', 'Chordophones', 'Instruments that sound by vibrating strings.',
     [('31', 'Zithers', ['zither', 'koto', 'qanun', 'santur', 'kanun', 'guqin', 'cimbalom']),
      ('32', 'Lutes', ['lute', 'oud', 'sitar', 'kora', 'guitar', 'shamisen', 'pipa', 'setar', 'charango', 'tar']),
      ('33', 'Harps & bowed', ['harp', 'violin', 'fiddle', 'erhu', 'rebab', 'kemenche'])]),
    ('4', 'Aerophones', 'Instruments that sound by vibrating air.',
     [('41', 'Flutes', ['flute', 'ney', 'quena', 'shakuhachi', 'panpipe']),
      ('42', 'Reed instruments', ['reed', 'clarinet', 'oboe', 'zurna', 'algaita', 'shawm', 'bagpipe', 'mizmar']),
      ('43', 'Trumpets & horns', ['trumpet', 'horn', 'trombone', 'bombarde'])]),
    ('5', 'Electrophones', 'Instruments producing sound by electric or electronic means.',
     [('51', 'Electromechanical', ['theremin', 'synth', 'electric'])]),
]


def _login_gate(request):
    messages.error(request, 'Please sign in as a member to use your research library.')
    return redirect('/members/')


def acoustic_taxonomy_view(request):
    from telemeta.data.instruments_encyclopedia import HS_CLASS_IMAGES, get_instrument_meta

    names = list(Instrument.objects.values_list('name', flat=True))
    low = [n.lower() for n in names]
    classes = []
    for code, title, blurb, groups in HORNBOSTEL_SACHS:
        out = []
        for gcode, gtitle, keywords in groups:
            matched = sorted({names[i] for i, n in enumerate(low) if any(k in n for k in keywords)})
            enriched = [{'name': n, 'meta': get_instrument_meta(n)} for n in matched]
            out.append({'code': gcode, 'title': gtitle, 'keywords': keywords, 'instruments': enriched})
        classes.append({
            'code': code,
            'title': title,
            'blurb': blurb,
            'image': HS_CLASS_IMAGES.get(code, '/static/telemeta/images/covers/corpus.jpg'),
            'groups': out,
            'count': sum(len(g['instruments']) for g in out),
        })
    return render(request, 'telemeta/acoustic_taxonomy.html', {'classes': classes, 'total': len(names)})


def saved_recordings_view(request):
    if not request.user.is_authenticated:
        return _login_gate(request)
    saved = SavedRecording.objects.filter(user=request.user).select_related('item', 'item__location', 'item__collection')
    return render(request, 'telemeta/saved_recordings.html', {'saved': saved})


@require_POST
def toggle_saved_view(request, public_id):
    if not request.user.is_authenticated:
        return _login_gate(request)
    item = get_object_or_404(MediaItem, code=public_id)
    obj, created = SavedRecording.objects.get_or_create(user=request.user, item=item)
    if not created:
        obj.delete()
        messages.success(request, 'Removed from Saved Recordings.')
    else:
        messages.success(request, 'Saved to your library.')
    return redirect(request.POST.get('next') or request.META.get('HTTP_REFERER') or '/library/saved/')


def _notes_view(request, kind, template):
    if not request.user.is_authenticated:
        return _login_gate(request)
    if request.method == 'POST':
        action = request.POST.get('action', 'create')
        if action == 'delete':
            FieldNote.objects.filter(pk=request.POST.get('note_id'), user=request.user).delete()
        else:
            title = request.POST.get('title', '').strip()[:200]
            body = request.POST.get('body', '').strip()
            code = request.POST.get('item_code', '').strip()
            if title and body:
                FieldNote.objects.create(
                    user=request.user, kind=kind, title=title, body=body,
                    timecode=request.POST.get('timecode', '').strip()[:16],
                    item=MediaItem.objects.filter(code=code).first() if code else None)
                messages.success(request, 'Entry saved.')
            else:
                messages.error(request, 'A title and text are required.')
        return redirect(request.path)
    notes = FieldNote.objects.filter(user=request.user, kind=kind).select_related('item')
    sample_items = MediaItem.objects.order_by('-id')[:60]
    return render(request, template, {'notes': notes, 'sample_items': sample_items})


def field_notes_view(request):
    return _notes_view(request, FieldNote.KIND_NOTE, 'telemeta/field_notes.html')


def transcription_logs_view(request):
    return _notes_view(request, FieldNote.KIND_TRANSCRIPTION, 'telemeta/transcription_logs.html')
