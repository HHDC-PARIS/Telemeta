# -*- coding: utf-8 -*-
"""Modern Django REST Framework API for Telemeta 2.0."""

from django.db.models import Q
from django.urls import path
from rest_framework import serializers, viewsets
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework.reverse import reverse

from telemeta.models import MediaCollection, MediaItem, MediaItemMarker


class MarkerSerializer(serializers.ModelSerializer):
    class Meta:
        model = MediaItemMarker
        fields = ['public_id', 'time', 'title', 'description']


class MediaItemSerializer(serializers.ModelSerializer):
    collection_code = serializers.CharField(source='collection.code', read_only=True)
    location_name = serializers.CharField(source='location.name', read_only=True, default=None)
    audio_url = serializers.SerializerMethodField()
    markers = MarkerSerializer(many=True, read_only=True)

    class Meta:
        model = MediaItem
        fields = [
            'id', 'code', 'title', 'collection_code', 'location_name',
            'collector', 'recorded_from_date', 'recorded_to_date',
            'public_access', 'comment', 'audio_url', 'markers',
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
    queryset = MediaItem.objects.select_related('collection', 'location').prefetch_related('markers').order_by('code')
    serializer_class = MediaItemSerializer
    lookup_field = 'code'


class MediaCollectionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = MediaCollection.objects.all().order_by('code')
    serializer_class = MediaCollectionSerializer
    lookup_field = 'code'


@api_view(['GET'])
def api_root(request):
    return Response({
        'items': reverse('api-item-list', request=request),
        'collections': reverse('api-collection-list', request=request),
        'search': reverse('api-search', request=request),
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


api_urlpatterns = [
    path('', api_root, name='api-root'),
    path('items/', MediaItemViewSet.as_view({'get': 'list'}), name='api-item-list'),
    path('items/<str:code>/', MediaItemViewSet.as_view({'get': 'retrieve'}), name='api-item-detail'),
    path('collections/', MediaCollectionViewSet.as_view({'get': 'list'}), name='api-collection-list'),
    path('collections/<str:code>/', MediaCollectionViewSet.as_view({'get': 'retrieve'}), name='api-collection-detail'),
    path('search/', api_search, name='api-search'),
]
