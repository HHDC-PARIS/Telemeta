# -*- coding: utf-8 -*-
"""Modern Django REST Framework API for Telemeta 2.0 (Archive, DSP Analysis, Markers, Search)."""

import os
import uuid
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import path, reverse as django_reverse
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.reverse import reverse

from telemeta.models import (
    MediaCollection,
    MediaCorpus,
    MediaFonds,
    MediaItem,
    MediaItemAnalysis,
    MediaItemMarker,
)
from telemeta.util.dsp import analyze_audio, export_markers_csv, export_markers_elan_eaf


class MarkerSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source='author.username', read_only=True, default='')

    class Meta:
        model = MediaItemMarker
        fields = ['public_id', 'time', 'title', 'description', 'author_name']


class AnalysisSerializer(serializers.ModelSerializer):
    class Meta:
        model = MediaItemAnalysis
        fields = ['analyzer_id', 'name', 'unit', 'value']


class MediaItemSerializer(serializers.ModelSerializer):
    collection_code = serializers.CharField(source='collection.code', read_only=True)
    location_name = serializers.CharField(source='location.name', read_only=True, default=None)
    audio_url = serializers.SerializerMethodField()
    markers = MarkerSerializer(many=True, read_only=True)
    analysis = AnalysisSerializer(many=True, read_only=True)

    class Meta:
        model = MediaItem
        fields = [
            'id', 'code', 'title', 'collection_code', 'location_name',
            'collector', 'recorded_from_date', 'recorded_to_date',
            'public_access', 'comment', 'audio_url', 'markers', 'analysis',
        ]

    def get_audio_url(self, obj):
        if obj.file:
            request = self.context.get('request')
            return request.build_absolute_uri(obj.file.url) if request else obj.file.url
        return None


class MediaCollectionSerializer(serializers.ModelSerializer):
    items_count = serializers.IntegerField(source='items.count', read_only=True)

    class Meta:
        model = MediaCollection
        fields = [
            'id', 'code', 'title', 'creator', 'collector',
            'year_published', 'public_access', 'description', 'items_count',
        ]


class MediaItemViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = MediaItem.objects.select_related('collection', 'location').prefetch_related('markers', 'analysis').order_by('code')
    serializer_class = MediaItemSerializer
    lookup_field = 'code'


class MediaCollectionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = MediaCollection.objects.all().order_by('code')
    serializer_class = MediaCollectionSerializer
    lookup_field = 'code'


def api_root(request):
    accept = request.META.get('HTTP_ACCEPT', '')
    wants_html = (
        request.GET.get('format') != 'json'
        and 'text/html' in accept
        and not accept.strip().startswith('application/json')
    )
    if wants_html:
        sample = MediaItem.objects.exclude(file='').order_by('id').first() or MediaItem.objects.order_by('id').first()
        sample_code = sample.code if sample else 'CNRSMH_I_1964_013_001_09'
        endpoints = [
            {
                'method': 'GET',
                'path': '/api/?format=json',
                'desc': 'JSON root index of all Telemeta 2.0 REST API endpoints.',
                'sample_url': '/api/?format=json',
            },
            {
                'method': 'GET',
                'path': '/api/items/',
                'desc': 'Paginated catalog of all archival audio recordings with metadata & audio stream URLs.',
                'sample_url': '/api/items/?format=json',
            },
            {
                'method': 'GET',
                'path': f'/api/items/{sample_code}/',
                'desc': 'Single recording detail including MIR acoustic descriptors, collection & timecoded markers.',
                'sample_url': f'/api/items/{sample_code}/?format=json',
            },
            {
                'method': 'GET',
                'path': '/api/collections/',
                'desc': 'All archival collections, collectors, publication years, and item counts.',
                'sample_url': '/api/collections/?format=json',
            },
            {
                'method': 'GET',
                'path': '/api/search/?q=<query>',
                'desc': 'Accent-insensitive full-text search across recordings, collectors, instruments & countries.',
                'sample_url': '/api/search/?q=gamelan&format=json',
            },
            {
                'method': 'GET',
                'path': f'/api/items/{sample_code}/markers/',
                'desc': 'Timecoded ethnomusicological annotations & analytical markers for a recording.',
                'sample_url': f'/api/items/{sample_code}/markers/?format=json',
            },
            {
                'method': 'GET',
                'path': f'/api/items/{sample_code}/markers/export/?format=eaf',
                'desc': 'Export timecoded annotations in ELAN (.eaf) XML format (or ?format=csv).',
                'sample_url': f'/api/items/{sample_code}/markers/export/?format=eaf',
            },
            {
                'method': 'GET',
                'path': f'/archives/items/{sample_code}/dc/xml/',
                'desc': 'Dublin Core (OAI-DC) archival metadata XML record for digital libraries.',
                'sample_url': f'/archives/items/{sample_code}/dc/xml/',
            },
            {
                'method': 'GET',
                'path': '/oai/?verb=Identify',
                'desc': 'OAI-PMH 2.0 repository identification & harvesting endpoint (ListRecords, GetRecord).',
                'sample_url': '/oai/?verb=Identify',
            },
        ]
        return render(request, 'telemeta/api_portal.html', {
            'items_count': MediaItem.objects.count(),
            'collections_count': MediaCollection.objects.count(),
            'corpus_count': MediaCorpus.objects.count(),
            'fonds_count': MediaFonds.objects.count(),
            'sample_item_code': sample_code,
            'endpoints': endpoints,
        })
    return JsonResponse({
        'items': request.build_absolute_uri(django_reverse('api-item-list')),
        'collections': request.build_absolute_uri(django_reverse('api-collection-list')),
        'search': request.build_absolute_uri(django_reverse('api-search')),
    })


@api_view(['GET'])
def api_search(request):
    q = request.GET.get('q', '').strip()
    items = MediaItem.objects.select_related('collection', 'location')
    collections = MediaCollection.objects.all()
    if q:
        items = items.filter(
            Q(title__icontains=q) | Q(code__icontains=q) | Q(collector__icontains=q) | Q(location__name__icontains=q)
        ).distinct()
        collections = collections.filter(
            Q(title__icontains=q) | Q(code__icontains=q) | Q(description__icontains=q)
        ).distinct()
    return Response({
        'query': q,
        'items': MediaItemSerializer(items[:25], many=True, context={'request': request}).data,
        'collections': MediaCollectionSerializer(collections[:25], many=True, context={'request': request}).data,
    })


def _persist_analysis(item, result):
    """Store DSP/MIR descriptors in MediaItemAnalysis rows."""
    descriptors = [
        ('duration', 'Duration', 's', f"{result['duration']:.2f}"),
        ('samplerate', 'Sample Rate', 'Hz', str(result['samplerate'])),
        ('channels', 'Channels', '', str(result['channels'])),
        ('rms_db', 'RMS Loudness', 'dBFS', f"{result['rms_db']:.1f}"),
        ('peak_db', 'Peak Level', 'dBFS', f"{result['peak_db']:.1f}"),
        ('spectral_centroid', 'Spectral Centroid', 'Hz', f"{result['spectral_centroid_hz']:.1f}"),
        ('onset_count', 'Detected Onsets', '', str(result['onset_count'])),
    ]
    if result.get('dominant_f0_hz'):
        note = f" ({result['dominant_note']})" if result.get('dominant_note') else ''
        descriptors.append(('f0_hz', 'Dominant Pitch (F0)', 'Hz', f"{result['dominant_f0_hz']}{note}"))
    if result.get('estimated_bpm'):
        descriptors.append(('tempo_bpm', 'Estimated Tempo', 'BPM', f"{result['estimated_bpm']:.1f}"))

    for analyzer_id, name, unit, value in descriptors:
        MediaItemAnalysis.objects.update_or_create(
            item=item,
            analyzer_id=analyzer_id,
            defaults={'name': name, 'unit': unit, 'value': value},
        )


@api_view(['GET', 'POST'])
@permission_classes([AllowAny])
def api_item_analysis(request, code):
    """Return (or compute on demand) full DSP/MIR analysis + spectrogram data for an item."""
    item = get_object_or_404(MediaItem, code=code)
    if not item.file:
        return Response({'error': 'No audio file attached to this item.'}, status=status.HTTP_404_NOT_FOUND)
    file_path = item.file.path
    if not os.path.exists(file_path):
        return Response({'error': 'Audio file missing on disk.'}, status=status.HTTP_404_NOT_FOUND)

    result = analyze_audio(file_path)
    _persist_analysis(item, result)
    return Response({
        'item_code': item.code,
        'title': item.title,
        'descriptors': AnalysisSerializer(item.analysis.all(), many=True).data,
        **result,
    })


@api_view(['GET', 'POST'])
@permission_classes([AllowAny])
def api_item_markers(request, code):
    """List or create timecoded semantic markers for a recording."""
    item = get_object_or_404(MediaItem, code=code)
    if request.method == 'GET':
        markers = item.markers.all().order_by('time')
        return Response(MarkerSerializer(markers, many=True).data)

    title = (request.data.get('title') or '').strip()
    description = (request.data.get('description') or '').strip()
    try:
        time_val = float(request.data.get('time', 0))
    except (TypeError, ValueError):
        return Response({'error': 'Invalid time value'}, status=status.HTTP_400_BAD_REQUEST)
    if not title:
        return Response({'error': 'Title is required'}, status=status.HTTP_400_BAD_REQUEST)

    public_id = f"{item.code}_M_{uuid.uuid4().hex[:8].upper()}"
    author = request.user if request.user.is_authenticated else None
    marker = MediaItemMarker.objects.create(
        item=item,
        public_id=public_id,
        time=max(0.0, time_val),
        title=title,
        description=description,
        author=author,
    )
    return Response(MarkerSerializer(marker).data, status=status.HTTP_201_CREATED)


@api_view(['PATCH', 'DELETE'])
@permission_classes([AllowAny])
def api_item_marker_detail(request, code, marker_id):
    """Update or delete a timecoded semantic marker."""
    item = get_object_or_404(MediaItem, code=code)
    marker = get_object_or_404(MediaItemMarker, item=item, public_id=marker_id)

    if request.method == 'DELETE':
        marker.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    if 'title' in request.data:
        marker.title = str(request.data['title']).strip() or marker.title
    if 'description' in request.data:
        marker.description = str(request.data['description']).strip()
    if 'time' in request.data:
        try:
            marker.time = max(0.0, float(request.data['time']))
        except (TypeError, ValueError):
            pass
    marker.save()
    return Response(MarkerSerializer(marker).data)


def api_item_markers_export(request, code):
    """Export markers in ELAN (.eaf), CSV, or JSON format."""
    from django.http import JsonResponse
    item = get_object_or_404(MediaItem, code=code)
    fmt = request.GET.get('format', 'eaf').lower()
    markers = item.markers.all().order_by('time')

    if fmt == 'csv':
        content = export_markers_csv(item, markers)
        resp = HttpResponse(content, content_type='text/csv; charset=utf-8')
        resp['Content-Disposition'] = f'attachment; filename="{item.code}_markers.csv"'
        return resp
    if fmt == 'json':
        return JsonResponse(MarkerSerializer(markers, many=True).data, safe=False)

    content = export_markers_elan_eaf(item, markers)
    resp = HttpResponse(content, content_type='application/xml; charset=utf-8')
    resp['Content-Disposition'] = f'attachment; filename="{item.code}.eaf"'
    return resp


def api_item_audio(request, code):
    """Serve cached MP3/WAV audio bytes via /api/ for reliable fetch()->Blob playback."""
    import os
    from django.http import Http404
    from telemeta.views.workbench import _get_transcoded_audio_path

    item = get_object_or_404(MediaItem, code=code)
    if not item.file or not os.path.exists(item.file.path):
        raise Http404

    fmt = (request.GET.get('format') or 'mp3').strip().lower()
    if fmt not in ('mp3', 'wav'):
        fmt = 'mp3'
    path = _get_transcoded_audio_path(item.file.path, item.code, fmt)
    with open(path, 'rb') as f:
        data = f.read()

    if request.GET.get('blob') == '1':
        ctype = 'application/octet-stream'
    else:
        ctype = 'audio/mpeg' if fmt == 'mp3' else 'audio/wav'

    resp = HttpResponse(data, content_type=ctype)
    resp['Content-Length'] = str(len(data))
    resp['Cache-Control'] = 'public, max-age=3600'
    return resp


api_urlpatterns = [
    path('', api_root, name='api-root'),
    path('items/', MediaItemViewSet.as_view({'get': 'list'}), name='api-item-list'),
    path('items/<str:code>/', MediaItemViewSet.as_view({'get': 'retrieve'}), name='api-item-detail'),
    path('items/<str:code>/audio/', api_item_audio, name='api-item-audio'),
    path('items/<str:code>/analysis/', api_item_analysis, name='api-item-analysis'),
    path('items/<str:code>/markers/', api_item_markers, name='api-item-markers'),
    path('items/<str:code>/markers/export/', api_item_markers_export, name='api-item-markers-export'),
    path('items/<str:code>/markers/<str:marker_id>/', api_item_marker_detail, name='api-item-marker-detail'),
    path('collections/', MediaCollectionViewSet.as_view({'get': 'list'}), name='api-collection-list'),
    path('collections/<str:code>/', MediaCollectionViewSet.as_view({'get': 'retrieve'}), name='api-collection-detail'),
    path('search/', api_search, name='api-search'),
]
