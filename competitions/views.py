from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from accounts.permissions import get_actor_user, is_admin_user
from .forms import CompetitionForm, TeamJoinForm, TeamRoomForm
from .models import Competition, TeamMembership, TeamRoom


def _can_manage_competition(user, competition: Competition) -> bool:
    if user is None:
        return False
    return competition.created_by_id == user.id or is_admin_user(user)


def _can_manage_room(user, room: TeamRoom) -> bool:
    if user is None:
        return False
    return room.creator_id == user.id or is_admin_user(user)


def competition_board(request):
    actor = get_actor_user(request, create_guest=False)
    category = request.GET.get('category', '').strip().upper()
    valid_categories = {code for code, _ in Competition.CATEGORY_CHOICES}
    if category not in valid_categories:
        category = ''

    status = request.GET.get('status', '').strip().upper()
    valid_statuses = {code for code, _ in TeamRoom.STATUS_CHOICES}
    if status not in valid_statuses:
        status = ''

    view_mode = request.GET.get('view', 'rooms').strip().lower()
    if view_mode not in ('rooms', 'competitions', 'my'):
        view_mode = 'rooms'

    search_query = request.GET.get('q', '').strip()

    rooms_qs = (
        TeamRoom.objects.select_related('competition', 'creator')
        .annotate(
            accepted_members_count=Count(
                'memberships',
                filter=Q(memberships__status=TeamMembership.STATUS_ACCEPTED),
                distinct=True,
            ),
            pending_members_count=Count(
                'memberships',
                filter=Q(memberships__status=TeamMembership.STATUS_PENDING),
                distinct=True,
            ),
        )
        .order_by('-created_at')
    )

    competitions_qs = (
        Competition.objects.select_related('created_by')
        .annotate(
            rooms_count=Count('rooms', distinct=True),
            open_rooms_count=Count(
                'rooms',
                filter=Q(rooms__status=TeamRoom.STATUS_OPEN),
                distinct=True,
            ),
        )
        .order_by('-created_at')
    )

    if view_mode == 'my':
        if actor is None:
            rooms_qs = rooms_qs.none()
            competitions_qs = competitions_qs.none()
        else:
            rooms_qs = rooms_qs.filter(
                Q(creator=actor) | Q(memberships__user=actor)
            ).distinct()
            competitions_qs = competitions_qs.filter(created_by=actor)

    if category:
        rooms_qs = rooms_qs.filter(competition__category=category)
        competitions_qs = competitions_qs.filter(category=category)

    if status:
        rooms_qs = rooms_qs.filter(status=status)

    if search_query:
        rooms_qs = rooms_qs.filter(
            Q(title__icontains=search_query)
            | Q(looking_for_roles__icontains=search_query)
            | Q(description__icontains=search_query)
            | Q(competition__title__icontains=search_query)
            | Q(competition__organizer__icontains=search_query)
        )
        competitions_qs = competitions_qs.filter(
            Q(title__icontains=search_query)
            | Q(organizer__icontains=search_query)
            | Q(description__icontains=search_query)
        )

    # Category counts across all rooms for quick filter pills
    raw_cat_counts = {
        row['competition__category']: row['total']
        for row in TeamRoom.objects.values('competition__category').annotate(total=Count('id'))
    }
    category_pills = [
        {
            'code': code,
            'label': label,
            'count': raw_cat_counts.get(code, 0),
        }
        for code, label in Competition.CATEGORY_CHOICES
    ]

    ctx = {
        'rooms': rooms_qs,
        'competitions': competitions_qs,
        'category_pills': category_pills,
        'total_rooms_count': sum(raw_cat_counts.values()),
        'category_choices': Competition.CATEGORY_CHOICES,
        'status_choices': TeamRoom.STATUS_CHOICES,
        'filters': {
            'category': category,
            'status': status,
            'q': search_query,
            'view': view_mode,
        },
        'page_title': 'Competition & Team Finder',
    }

    if request.headers.get('HX-Request'):
        return render(request, 'competitions/partials/board_results.html', ctx)
    return render(request, 'competitions/index.html', ctx)


def competition_create(request):
    if request.method == 'POST':
        open_room = request.POST.get('open_room') == 'on'
        comp_form = CompetitionForm(request.POST, prefix='comp')
        room_form = TeamRoomForm(request.POST, prefix='room', include_competition=False)

        comp_valid = comp_form.is_valid()
        room_valid = room_form.is_valid() if open_room else True

        if comp_valid and room_valid:
            actor = get_actor_user(request, create_guest=True)
            with transaction.atomic():
                competition = comp_form.save(commit=False)
                competition.created_by = actor
                competition.save()

                if open_room:
                    room = room_form.save(commit=False)
                    room.competition = competition
                    room.creator = actor
                    room.save()
                    TeamMembership.objects.create(
                        room=room,
                        user=actor,
                        role_applied='Team Lead',
                        status=TeamMembership.STATUS_ACCEPTED,
                    )
                    messages.success(
                        request,
                        f'Posted "{competition.title}" and opened your Looking For Team room "{room.title}".',
                    )
                    return redirect('competitions:room_detail', pk=room.pk)

            messages.success(request, f'Posted competition "{competition.title}".')
            return redirect('competitions:competition_detail', pk=competition.pk)
    else:
        open_room = True
        comp_form = CompetitionForm(prefix='comp')
        room_form = TeamRoomForm(prefix='room', include_competition=False)

    return render(
        request,
        'competitions/competition_form.html',
        {
            'comp_form': comp_form,
            'room_form': room_form,
            'open_room': open_room,
            'is_edit': False,
            'page_title': 'Post Competition & Team Room',
        },
    )


def competition_detail(request, pk: int):
    actor = get_actor_user(request, create_guest=False)
    competition = get_object_or_404(Competition.objects.select_related('created_by'), pk=pk)
    rooms = (
        competition.rooms.select_related('creator')
        .annotate(
            accepted_members_count=Count(
                'memberships',
                filter=Q(memberships__status=TeamMembership.STATUS_ACCEPTED),
                distinct=True,
            ),
        )
        .order_by('-created_at')
    )
    return render(
        request,
        'competitions/competition_detail.html',
        {
            'competition': competition,
            'rooms': rooms,
            'can_manage': _can_manage_competition(actor, competition),
            'page_title': competition.title,
        },
    )


def competition_update(request, pk: int):
    actor = get_actor_user(request, create_guest=False)
    competition = get_object_or_404(Competition, pk=pk)
    if not _can_manage_competition(actor, competition):
        raise PermissionDenied('You do not have permission to edit this competition.')

    if request.method == 'POST':
        comp_form = CompetitionForm(request.POST, instance=competition, prefix='comp')
        if comp_form.is_valid():
            comp_form.save()
            messages.success(request, f'Updated competition "{competition.title}".')
            return redirect('competitions:competition_detail', pk=competition.pk)
    else:
        comp_form = CompetitionForm(instance=competition, prefix='comp')

    return render(
        request,
        'competitions/competition_form.html',
        {
            'comp_form': comp_form,
            'competition': competition,
            'is_edit': True,
            'open_room': False,
            'page_title': f'Edit {competition.title}',
        },
    )


@require_POST
def competition_delete(request, pk: int):
    actor = get_actor_user(request, create_guest=False)
    competition = get_object_or_404(Competition, pk=pk)
    if not _can_manage_competition(actor, competition):
        raise PermissionDenied('You do not have permission to delete this competition.')
    title = competition.title
    competition.delete()
    messages.success(request, f'Deleted competition "{title}".')
    return redirect('competitions:index')


def room_create(request, competition_id: int | None = None):
    locked_competition = None
    if competition_id is not None:
        locked_competition = get_object_or_404(Competition, pk=competition_id)

    include_comp = locked_competition is None

    if request.method == 'POST':
        form = TeamRoomForm(request.POST, include_competition=include_comp)
        if form.is_valid():
            actor = get_actor_user(request, create_guest=True)
            with transaction.atomic():
                room = form.save(commit=False)
                if locked_competition is not None:
                    room.competition = locked_competition
                room.creator = actor
                room.save()
                TeamMembership.objects.create(
                    room=room,
                    user=actor,
                    role_applied='Team Lead',
                    status=TeamMembership.STATUS_ACCEPTED,
                )
            messages.success(request, f'Opened team room "{room.title}".')
            return redirect('competitions:room_detail', pk=room.pk)
    else:
        form = TeamRoomForm(include_competition=include_comp)

    return render(
        request,
        'competitions/room_form.html',
        {
            'form': form,
            'locked_competition': locked_competition,
            'is_edit': False,
            'has_competitions': Competition.objects.exists(),
            'page_title': 'Open Team Room',
        },
    )


def room_detail(request, pk: int):
    actor = get_actor_user(request, create_guest=False)
    room = get_object_or_404(
        TeamRoom.objects.select_related('competition', 'creator'),
        pk=pk,
    )
    memberships = list(room.memberships.select_related('user').order_by('created_at'))
    accepted_members = [m for m in memberships if m.status == TeamMembership.STATUS_ACCEPTED]
    pending_requests = [m for m in memberships if m.status == TeamMembership.STATUS_PENDING]

    user_membership = next((m for m in memberships if actor and m.user_id == actor.id), None)
    can_manage = _can_manage_room(actor, room)
    join_form = TeamJoinForm() if (user_membership is None and not can_manage) else None

    return render(
        request,
        'competitions/room_detail.html',
        {
            'room': room,
            'competition': room.competition,
            'accepted_members': accepted_members,
            'pending_requests': pending_requests,
            'user_membership': user_membership,
            'can_manage': can_manage,
            'join_form': join_form,
            'accepted_count': len(accepted_members),
            'spots_left': max(0, room.max_members - len(accepted_members)),
            'page_title': room.title,
        },
    )


def room_update(request, pk: int):
    actor = get_actor_user(request, create_guest=False)
    room = get_object_or_404(TeamRoom.objects.select_related('competition'), pk=pk)
    if not _can_manage_room(actor, room):
        raise PermissionDenied('You do not have permission to edit this room.')

    if request.method == 'POST':
        form = TeamRoomForm(request.POST, instance=room, include_competition=True)
        if form.is_valid():
            with transaction.atomic():
                updated_room = form.save()
                updated_room.sync_capacity_status(save=True)
            messages.success(request, f'Updated room "{room.title}".')
            return redirect('competitions:room_detail', pk=room.pk)
    else:
        form = TeamRoomForm(instance=room, include_competition=True)

    return render(
        request,
        'competitions/room_form.html',
        {
            'form': form,
            'room': room,
            'locked_competition': None,
            'is_edit': True,
            'has_competitions': True,
            'page_title': f'Edit {room.title}',
        },
    )


@require_POST
def room_delete(request, pk: int):
    actor = get_actor_user(request, create_guest=False)
    room = get_object_or_404(TeamRoom, pk=pk)
    if not _can_manage_room(actor, room):
        raise PermissionDenied('You do not have permission to delete this room.')
    title = room.title
    room.delete()
    messages.success(request, f'Deleted team room "{title}".')
    return redirect('competitions:index')


@require_POST
def room_toggle_status(request, pk: int):
    actor = get_actor_user(request, create_guest=False)
    room = get_object_or_404(TeamRoom, pk=pk)
    if not _can_manage_room(actor, room):
        raise PermissionDenied('You do not have permission to change room status.')

    if room.status == TeamRoom.STATUS_CLOSED:
        room.status = TeamRoom.STATUS_OPEN
        room.sync_capacity_status(save=False)
        room.save(update_fields=['status', 'updated_at'])
        messages.success(request, 'Room reopened for applicants.')
    else:
        room.status = TeamRoom.STATUS_CLOSED
        room.save(update_fields=['status', 'updated_at'])
        messages.info(request, 'Room closed.')
    return redirect('competitions:room_detail', pk=room.pk)


@require_POST
def room_apply(request, pk: int):
    actor = get_actor_user(request, create_guest=True)
    room = get_object_or_404(TeamRoom, pk=pk)

    if room.creator_id == actor.id:
        messages.info(request, 'You are already the creator of this room.')
        return redirect('competitions:room_detail', pk=room.pk)

    if room.status != TeamRoom.STATUS_OPEN:
        messages.error(request, 'This room is no longer accepting new members.')
        return redirect('competitions:room_detail', pk=room.pk)

    existing = TeamMembership.objects.filter(room=room, user=actor).first()
    if existing is not None:
        messages.info(request, f'Your current status for this room is: {existing.get_status_display()}.')
        return redirect('competitions:room_detail', pk=room.pk)

    form = TeamJoinForm(request.POST)
    if form.is_valid():
        membership = form.save(commit=False)
        membership.room = room
        membership.user = actor
        membership.status = TeamMembership.STATUS_PENDING
        membership.save()
        messages.success(request, 'Your join request has been sent to the team lead.')
    else:
        messages.error(request, 'Please check your application details and try again.')
    return redirect('competitions:room_detail', pk=room.pk)


@require_POST
def room_leave(request, pk: int):
    actor = get_actor_user(request, create_guest=False)
    if actor is None:
        raise Http404('Membership not found.')
    room = get_object_or_404(TeamRoom, pk=pk)
    if room.creator_id == actor.id:
        messages.error(request, 'The room creator cannot leave. Edit, close, or delete the room instead.')
        return redirect('competitions:room_detail', pk=room.pk)

    membership = get_object_or_404(TeamMembership, room=room, user=actor)
    if membership.status == TeamMembership.STATUS_REJECTED:
        messages.error(request, 'Rejected applications cannot be modified.')
        return redirect('competitions:room_detail', pk=room.pk)

    with transaction.atomic():
        membership.delete()
        room.sync_capacity_status(save=True)
    messages.info(request, f'Removed your membership/request from "{room.title}".')
    return redirect('competitions:room_detail', pk=room.pk)


@require_POST
def membership_decide(request, pk: int):
    actor = get_actor_user(request, create_guest=False)
    membership = get_object_or_404(TeamMembership.objects.select_related('room', 'user'), pk=pk)
    room = membership.room
    if not _can_manage_room(actor, room):
        raise PermissionDenied('Only the room creator can manage members.')

    action = request.POST.get('action', '').strip().lower()
    if membership.user_id == room.creator_id:
        messages.error(request, 'Cannot modify the room creator membership.')
        return redirect('competitions:room_detail', pk=room.pk)

    with transaction.atomic():
        if action == 'accept':
            accepted_count = room.memberships.filter(status=TeamMembership.STATUS_ACCEPTED).count()
            if accepted_count >= room.max_members:
                messages.error(request, 'Room has already reached maximum capacity.')
                return redirect('competitions:room_detail', pk=room.pk)
            membership.status = TeamMembership.STATUS_ACCEPTED
            membership.save(update_fields=['status', 'updated_at'])
            room.sync_capacity_status(save=True)
            messages.success(request, f'Accepted {membership.user.display_name} into the team.')
        elif action == 'reject':
            membership.status = TeamMembership.STATUS_REJECTED
            membership.save(update_fields=['status', 'updated_at'])
            room.sync_capacity_status(save=True)
            messages.info(request, f'Declined {membership.user.display_name}.')
        elif action == 'remove':
            membership.delete()
            room.sync_capacity_status(save=True)
            messages.info(request, f'Removed {membership.user.display_name} from the team.')
        else:
            messages.error(request, 'Invalid membership action.')

    return redirect('competitions:room_detail', pk=room.pk)
