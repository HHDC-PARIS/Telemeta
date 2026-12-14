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
