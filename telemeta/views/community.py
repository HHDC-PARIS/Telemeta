# -*- coding: utf-8 -*-
"""Views for Telemeta 2.0 Member Profiles, Social Research Network, Workspaces & Messaging."""

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from telemeta.models import (
    DirectMessage,
    FieldNote,
    MediaCollection,
    MediaItem,
    ResearchComment,
    ResearcherProfile,
    ResearchPost,
    ResearchWorkspace,
    SavedRecording,
    WorkspaceTask,
)

User = get_user_model()


def _ensure_profile(user):
    profile, _ = ResearcherProfile.objects.get_or_create(
        user=user,
        defaults={
            'display_name': user.get_full_name() or user.username,
            'academic_title': 'Ethnomusicology Researcher',
        },
    )
    return profile


def community_feed_view(request):
    """Social research network feed: fieldwork notes, acoustic findings, comments, likes & archive shares."""
    if request.method == 'POST':
        if not request.user.is_authenticated:
            messages.error(request, 'Please sign in to publish posts, like, or comment.')
            return redirect('/members/')

        action = request.POST.get('action', 'create_post')
        if action == 'create_post':
            title = request.POST.get('title', '').strip()
            body = request.POST.get('body', '').strip()
            category = request.POST.get('category', 'fieldwork').strip()
            item_code = request.POST.get('linked_item_code', '').strip()
            col_code = request.POST.get('linked_collection_code', '').strip()
            if title and body:
                linked_item = MediaItem.objects.filter(code=item_code).first() if item_code else None
                linked_col = MediaCollection.objects.filter(code=col_code).first() if col_code else None
                ResearchPost.objects.create(
                    author=request.user,
                    category=category if category in dict(ResearchPost.CATEGORY_CHOICES) else 'fieldwork',
                    title=title[:220],
                    body=body,
                    linked_item=linked_item,
                    linked_collection=linked_col,
                )
                messages.success(request, 'Your research note has been published to the network.')
            else:
                messages.error(request, 'Please provide both a title and message body.')
        elif action == 'toggle_like':
            post_id = request.POST.get('post_id')
            post = get_object_or_404(ResearchPost, pk=post_id)
            if request.user in post.likes.all():
                post.likes.remove(request.user)
            else:
                post.likes.add(request.user)
        elif action == 'add_comment':
            post_id = request.POST.get('post_id')
            body = request.POST.get('comment_body', '').strip()
            if post_id and body:
                post = get_object_or_404(ResearchPost, pk=post_id)
                ResearchComment.objects.create(post=post, author=request.user, body=body)
                messages.success(request, 'Comment posted.')
        return redirect('/community/')

    cat = request.GET.get('category', '').strip()
    posts = ResearchPost.objects.select_related('author', 'author__researcher_profile', 'linked_item', 'linked_collection').prefetch_related('likes', 'comments__author')
    if cat:
        posts = posts.filter(category=cat)

    profiles = ResearcherProfile.objects.select_related('user').order_by('-is_verified', 'display_name')[:8]
    sample_items = MediaItem.objects.exclude(file='').order_by('-id')[:40]
    sample_collections = MediaCollection.objects.all().order_by('title')[:20]

    return render(request, 'telemeta/community_feed.html', {
        'posts': posts[:40],
        'active_category': cat,
        'categories': ResearchPost.CATEGORY_CHOICES,
        'featured_profiles': profiles,
        'sample_items': sample_items,
        'sample_collections': sample_collections,
        'total_members': ResearcherProfile.objects.count(),
        'total_workspaces': ResearchWorkspace.objects.count(),
        'total_posts': ResearchPost.objects.count(),
    })


def member_directory_view(request):
    """Searchable directory of Telemeta 2.0 scholars and archivists."""
    q = request.GET.get('q', '').strip()
    profiles = ResearcherProfile.objects.select_related('user').prefetch_related('followers', 'following')
    if q:
        profiles = profiles.filter(
            Q(display_name__icontains=q)
            | Q(user__username__icontains=q)
            | Q(institution__icontains=q)
            | Q(research_regions__icontains=q)
            | Q(research_topics__icontains=q)
        )
    my_following_ids = set()
    if request.user.is_authenticated:
        my_prof = _ensure_profile(request.user)
        my_following_ids = set(my_prof.following.values_list('id', flat=True))

    return render(request, 'telemeta/member_directory.html', {
        'profiles': profiles,
        'query': q,
        'my_following_ids': my_following_ids,
    })


def member_profile_view(request, username):
    """Academic profile page with follow/unfollow, posts, workspaces, and messaging link."""
    target_user = get_object_or_404(User, username=username)
    profile = _ensure_profile(target_user)

    if request.method == 'POST' and request.POST.get('action') == 'toggle_follow':
        if not request.user.is_authenticated:
            messages.error(request, 'Sign in to follow researchers.')
            return redirect('/members/')
        my_prof = _ensure_profile(request.user)
        if my_prof.pk != profile.pk:
            if profile in my_prof.following.all():
                my_prof.following.remove(profile)
                messages.info(request, f'Unfollowed {profile}.')
            else:
                my_prof.following.add(profile)
                messages.success(request, f'Now following {profile}.')
        return redirect(f'/members/profile/{username}/')

    is_following = False
    if request.user.is_authenticated and request.user != target_user:
        my_prof = _ensure_profile(request.user)
        is_following = my_prof.following.filter(pk=profile.pk).exists()

    posts = ResearchPost.objects.filter(author=target_user).select_related('linked_item', 'linked_collection')[:15]
    workspaces = ResearchWorkspace.objects.filter(Q(owner=target_user) | Q(members=target_user)).distinct()[:10]

    # Parse academic_links (one "Label | URL" per line)
    academic_links = []
    for raw_line in (profile.academic_links or '').splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if '|' in line:
            label, url = [p.strip() for p in line.split('|', 1)]
        else:
            label, url = line, line
        if url.startswith(('http://', 'https://')):
            academic_links.append({'label': label or url, 'url': url})

    # Parse resume (markdown-light: "## Section" headings + "- bullet" items / paragraphs)
    resume_sections = []
    cur = None
    for raw_line in (profile.resume or '').splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith('## '):
            cur = {'heading': line[3:].strip(), 'items': [], 'paragraphs': []}
            resume_sections.append(cur)
        elif line.startswith('- '):
            if cur is None:
                cur = {'heading': 'Highlights', 'items': [], 'paragraphs': []}
                resume_sections.append(cur)
            cur['items'].append(line[2:].strip())
        else:
            if cur is None:
                cur = {'heading': 'Overview', 'items': [], 'paragraphs': []}
                resume_sections.append(cur)
            cur['paragraphs'].append(line)

    saved_count = SavedRecording.objects.filter(user=target_user).count()
    notes_count = FieldNote.objects.filter(user=target_user, kind=FieldNote.KIND_NOTE).count()
    transcriptions_count = FieldNote.objects.filter(user=target_user, kind=FieldNote.KIND_TRANSCRIPTION).count()

    return render(request, 'telemeta/member_profile.html', {
        'profile': profile,
        'target_user': target_user,
        'is_own_profile': request.user.is_authenticated and request.user == target_user,
        'is_following': is_following,
        'posts': posts,
        'workspaces': workspaces,
        'academic_links': academic_links,
        'resume_sections': resume_sections,
        'saved_count': saved_count,
        'notes_count': notes_count,
        'transcriptions_count': transcriptions_count,
    })


def member_profile_edit_view(request):
    """Edit the signed-in member's academic profile."""
    if not request.user.is_authenticated:
        messages.info(request, 'Please sign in to edit your researcher profile.')
        return redirect('/members/')

    profile = _ensure_profile(request.user)
    if request.method == 'POST':
        profile.display_name = request.POST.get('display_name', '').strip()[:160] or request.user.username
        profile.academic_title = request.POST.get('academic_title', '').strip()[:160]
        profile.institution = request.POST.get('institution', '').strip()[:200]
        profile.department = request.POST.get('department', '').strip()[:180]
        profile.location = request.POST.get('location', '').strip()[:140]
        profile.orcid = request.POST.get('orcid', '').strip()[:40]
        profile.website = request.POST.get('website', '').strip()[:200]
        profile.avatar_url = request.POST.get('avatar_url', '').strip()[:500]
        profile.research_regions = request.POST.get('research_regions', '').strip()[:255]
        profile.research_topics = request.POST.get('research_topics', '').strip()[:255]
        profile.bio = request.POST.get('bio', '').strip()
        profile.academic_links = request.POST.get('academic_links', '').strip()
        profile.resume = request.POST.get('resume', '').strip()
        profile.save()
        messages.success(request, 'Your researcher profile has been updated.')
        return redirect(f'/members/profile/{request.user.username}/')

    return render(request, 'telemeta/member_profile_edit.html', {'profile': profile})


def workspace_list_view(request):
    """List collaborative research workspaces and create new ones."""
    if request.method == 'POST':
        if not request.user.is_authenticated:
            messages.error(request, 'Please sign in to create a research workspace.')
            return redirect('/members/')
        title = request.POST.get('title', '').strip()
        region = request.POST.get('region', '').strip()
        discipline = request.POST.get('discipline', '').strip() or 'Comparative Ethnomusicology'
        description = request.POST.get('description', '').strip()
        if title:
            ws = ResearchWorkspace.objects.create(
                title=title[:180],
                region=region[:120],
                discipline=discipline[:140],
                description=description,
                shared_notes='## Research Objectives\nDocument fieldwork observations, microtonal scale comparisons, and collaborative transcription milestones here.',
                owner=request.user,
                is_public=True,
            )
            ws.members.add(request.user)
            messages.success(request, f'Workspace "{ws.title}" created.')
            return redirect(f'/workspaces/{ws.slug}/')
        messages.error(request, 'Please provide a workspace title.')

    workspaces = ResearchWorkspace.objects.select_related('owner').prefetch_related('members', 'shared_items', 'tasks')
    return render(request, 'telemeta/workspaces.html', {
        'workspaces': workspaces,
    })


def workspace_detail_view(request, slug):
    """Collaborative research workspace room: shared recordings, shared notes, tasks & members."""
    ws = get_object_or_404(
        ResearchWorkspace.objects.select_related('owner').prefetch_related('members', 'shared_items', 'shared_collections', 'tasks__assigned_to'),
        slug=slug,
    )

    if request.method == 'POST':
        if not request.user.is_authenticated:
            messages.error(request, 'Please sign in to collaborate in this workspace.')
            return redirect('/members/')
        action = request.POST.get('action', '')
        if action == 'join':
            ws.members.add(request.user)
            messages.success(request, f'Joined workspace "{ws.title}".')
        elif action == 'leave':
            ws.members.remove(request.user)
            messages.info(request, f'Left workspace "{ws.title}".')
        elif action == 'save_notes':
            ws.shared_notes = request.POST.get('shared_notes', '').strip()
            ws.save(update_fields=['shared_notes', 'updated_at'])
            messages.success(request, 'Collaborative fieldwork notes saved.')
        elif action == 'add_item':
            code = request.POST.get('item_code', '').strip()
            item = MediaItem.objects.filter(code=code).first()
            if item:
                ws.shared_items.add(item)
                messages.success(request, f'Added "{item.title or item.code}" to workspace corpus.')
        elif action == 'add_task':
            t_title = request.POST.get('task_title', '').strip()
            if t_title:
                WorkspaceTask.objects.create(workspace=ws, title=t_title[:220], assigned_to=request.user)
                messages.success(request, 'Task added to workspace.')
        elif action == 'cycle_task':
            tid = request.POST.get('task_id')
            task = get_object_or_404(WorkspaceTask, pk=tid, workspace=ws)
            order = ['todo', 'in_progress', 'done']
            next_idx = (order.index(task.status) + 1) % len(order) if task.status in order else 0
            task.status = order[next_idx]
            task.save(update_fields=['status'])
        return redirect(f'/workspaces/{ws.slug}/')

    is_member = request.user.is_authenticated and (request.user == ws.owner or ws.members.filter(pk=request.user.pk).exists())
    available_items = MediaItem.objects.exclude(file='').order_by('-id')[:50]

    return render(request, 'telemeta/workspace_detail.html', {
        'workspace': ws,
        'is_member': is_member,
        'available_items': available_items,
    })


def messages_view(request):
    """Researcher direct messaging inbox, sent box, and compose form."""
    if request.method == 'POST':
        if not request.user.is_authenticated:
            messages.error(request, 'Please sign in to send messages.')
            return redirect('/members/')
        recipient_username = request.POST.get('recipient', '').strip()
        subject = request.POST.get('subject', '').strip()
        body = request.POST.get('body', '').strip()
        item_code = request.POST.get('linked_item_code', '').strip()
        recipient = User.objects.filter(username=recipient_username).first()
        if recipient and subject and body:
            linked_item = MediaItem.objects.filter(code=item_code).first() if item_code else None
            DirectMessage.objects.create(
                sender=request.user,
                recipient=recipient,
                subject=subject[:200],
                body=body,
                linked_item=linked_item,
            )
            messages.success(request, f'Message sent to {recipient.username}.')
            return redirect('/messages/')
        messages.error(request, 'Please select a valid recipient and enter a subject and message.')

    inbox = []
    sent = []
    if request.user.is_authenticated:
        inbox = list(DirectMessage.objects.filter(recipient=request.user).select_related('sender', 'linked_item')[:40])
        sent = list(DirectMessage.objects.filter(sender=request.user).select_related('recipient', 'linked_item')[:40])
        DirectMessage.objects.filter(recipient=request.user, is_read=False).update(is_read=True)

    recipients = ResearcherProfile.objects.select_related('user').order_by('display_name')
    preselect_to = request.GET.get('to', '').strip()
    sample_items = MediaItem.objects.exclude(file='').order_by('-id')[:40]

    return render(request, 'telemeta/messages.html', {
        'inbox': inbox,
        'sent': sent,
        'recipients': recipients,
        'preselect_to': preselect_to,
        'sample_items': sample_items,
    })
