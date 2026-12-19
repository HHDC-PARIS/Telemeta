# -*- coding: utf-8 -*-
"""Telemeta 2.0 Research Community, Member Profiles, Collaborative Workspaces & Messaging."""

from django.conf import settings
from django.db import models
from django.utils.text import slugify


class ResearcherProfile(models.Model):
    """Academic & fieldworker profile for Telemeta 2.0 members."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='researcher_profile',
    )
    display_name = models.CharField(max_length=160, blank=True)
    academic_title = models.CharField(max_length=160, blank=True, default='Ethnomusicology Researcher')
    institution = models.CharField(max_length=200, blank=True)
    department = models.CharField(max_length=180, blank=True)
    location = models.CharField(max_length=140, blank=True)
    orcid = models.CharField(max_length=40, blank=True)
    website = models.URLField(blank=True)
    research_regions = models.CharField(max_length=255, blank=True)
    research_topics = models.CharField(max_length=255, blank=True)
    bio = models.TextField(blank=True)
    avatar_url = models.CharField(max_length=500, blank=True, default='')
    resume = models.TextField(blank=True, default='')
    academic_links = models.TextField(blank=True, default='')
    is_verified = models.BooleanField(default=False)
    following = models.ManyToManyField(
        'self',
        symmetrical=False,
        related_name='followers',
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'telemeta'
        ordering = ['display_name', 'user__username']

    def __str__(self):
        return self.display_name or self.user.get_full_name() or self.user.username

    @property
    def initials(self):
        name = str(self).strip()
        parts = name.split()
        if len(parts) >= 2:
            return (parts[0][0] + parts[-1][0]).upper()
        return name[:2].upper() if name else 'TM'


class ResearchPost(models.Model):
    """Social network post for sharing fieldwork notes, acoustic findings, and archive recordings."""

    CATEGORY_CHOICES = [
        ('fieldwork', 'Fieldwork Note'),
        ('acoustic', 'Acoustic / MIR Finding'),
        ('transcription', 'Transcription & Scale'),
        ('archive', 'Archive Share'),
        ('cfp', 'Call for Papers / Seminar'),
    ]

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='research_posts',
    )
    category = models.CharField(max_length=32, choices=CATEGORY_CHOICES, default='fieldwork')
    title = models.CharField(max_length=220)
    body = models.TextField()
    linked_item = models.ForeignKey(
        'telemeta.MediaItem',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='shared_posts',
    )
    linked_collection = models.ForeignKey(
        'telemeta.MediaCollection',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='shared_posts',
    )
    likes = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name='liked_research_posts',
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'telemeta'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.title} ({self.author.username})'


class ResearchComment(models.Model):
    """Discussion comment on a ResearchPost."""

    post = models.ForeignKey(ResearchPost, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='research_comments',
    )
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'telemeta'
        ordering = ['created_at']

    def __str__(self):
        return f'Comment by {self.author.username} on {self.post_id}'


class ResearchWorkspace(models.Model):
    """Collaborative research workspace for sharing corpora, recordings, notes, and tasks."""

    title = models.CharField(max_length=180)
    slug = models.SlugField(max_length=200, unique=True)
    region = models.CharField(max_length=120, blank=True)
    discipline = models.CharField(max_length=140, blank=True, default='Comparative Ethnomusicology')
    description = models.TextField(blank=True)
    shared_notes = models.TextField(blank=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='owned_workspaces',
    )
    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name='research_workspaces',
        blank=True,
    )
    shared_items = models.ManyToManyField(
        'telemeta.MediaItem',
        related_name='workspaces',
        blank=True,
    )
    shared_collections = models.ManyToManyField(
        'telemeta.MediaCollection',
        related_name='workspaces',
        blank=True,
    )
    is_public = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'telemeta'
        ordering = ['-updated_at']

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:170] or 'workspace'
            candidate = base
            idx = 2
            while ResearchWorkspace.objects.filter(slug=candidate).exclude(pk=self.pk).exists():
                candidate = f'{base}-{idx}'
                idx += 1
            self.slug = candidate
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class WorkspaceTask(models.Model):
    """Collaborative research task inside a ResearchWorkspace."""

    STATUS_CHOICES = [
        ('todo', 'To Do'),
        ('in_progress', 'In Progress'),
        ('done', 'Completed'),
    ]

    workspace = models.ForeignKey(ResearchWorkspace, on_delete=models.CASCADE, related_name='tasks')
    title = models.CharField(max_length=220)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_workspace_tasks',
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='todo')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'telemeta'
        ordering = ['status', '-created_at']

    def __str__(self):
        return self.title


class DirectMessage(models.Model):
    """Direct messaging between Telemeta researchers with optional archive item sharing."""

    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='sent_direct_messages',
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='received_direct_messages',
    )
    subject = models.CharField(max_length=200)
    body = models.TextField()
    linked_item = models.ForeignKey(
        'telemeta.MediaItem',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='message_shares',
    )
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'telemeta'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.subject} ({self.sender.username} -> {self.recipient.username})'


class SavedRecording(models.Model):
    """A recording bookmarked by a member (sidebar: Saved Recordings)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='saved_recordings')
    item = models.ForeignKey('telemeta.MediaItem', on_delete=models.CASCADE, related_name='saved_by')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'telemeta'
        ordering = ['-created_at']
        unique_together = [('user', 'item')]

    def __str__(self):
        return f'{self.user} saved {self.item_id}'


class FieldNote(models.Model):
    """Private member note or transcription log attached to a recording
    (sidebar: My Field Notes / Transcription Logs)."""

    KIND_NOTE = 'note'
    KIND_TRANSCRIPTION = 'transcription'
    KIND_CHOICES = [(KIND_NOTE, 'Field note'), (KIND_TRANSCRIPTION, 'Transcription log')]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='field_notes')
    item = models.ForeignKey('telemeta.MediaItem', on_delete=models.SET_NULL, null=True, blank=True, related_name='field_notes')
    kind = models.CharField(max_length=16, choices=KIND_CHOICES, default=KIND_NOTE)
    title = models.CharField(max_length=200)
    body = models.TextField()
    timecode = models.CharField(max_length=16, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'telemeta'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.get_kind_display()}: {self.title}'
