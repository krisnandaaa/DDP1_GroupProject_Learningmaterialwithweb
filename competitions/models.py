from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Competition(models.Model):
    """Competition posting that users can browse and create team-finder rooms for."""

    CATEGORY_TECH = 'TECH'
    CATEGORY_BUSINESS = 'BUSINESS'
    CATEGORY_SPORTS = 'SPORTS'
    CATEGORY_ESPORTS = 'ESPORTS'
    CATEGORY_DESIGN = 'DESIGN'
    CATEGORY_SCIENTIFIC = 'SCIENTIFIC'
    CATEGORY_OTHER = 'OTHER'

    CATEGORY_CHOICES = [
        (CATEGORY_TECH, 'Tech'),
        (CATEGORY_BUSINESS, 'Business'),
        (CATEGORY_SPORTS, 'Sports'),
        (CATEGORY_ESPORTS, 'E-Sports'),
        (CATEGORY_DESIGN, 'Design & Creative'),
        (CATEGORY_SCIENTIFIC, 'Scientific & Essay'),
        (CATEGORY_OTHER, 'Other'),
    ]

    CATEGORY_BADGE_CLASSES = {
        CATEGORY_TECH: 'ah-tag-tech',
        CATEGORY_BUSINESS: 'ah-tag-business',
        CATEGORY_SPORTS: 'ah-tag-sports',
        CATEGORY_ESPORTS: 'ah-tag-esports',
        CATEGORY_DESIGN: 'ah-tag-design',
        CATEGORY_SCIENTIFIC: 'ah-tag-scientific',
        CATEGORY_OTHER: 'bg-slate-100 text-slate-700',
    }

    title = models.CharField(max_length=200)
    category = models.CharField(
        max_length=20,
        choices=CATEGORY_CHOICES,
        default=CATEGORY_TECH,
        db_index=True,
    )
    organizer = models.CharField(max_length=150, blank=True)
    description = models.TextField(blank=True)
    registration_deadline = models.DateField(null=True, blank=True, db_index=True)
    event_date = models.DateField(null=True, blank=True)
    external_url = models.URLField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='posted_competitions',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['category', '-created_at']),
        ]

    @property
    def category_badge_class(self) -> str:
        return self.CATEGORY_BADGE_CLASSES.get(self.category, 'bg-slate-100 text-slate-700')

    def save(self, *args, **kwargs):
        self.title = self.title.strip()
        self.organizer = self.organizer.strip()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'[{self.get_category_display()}] {self.title}'


class TeamRoom(models.Model):
    """Looking-for-team room linked to a competition."""

    STATUS_OPEN = 'OPEN'
    STATUS_FULL = 'FULL'
    STATUS_CLOSED = 'CLOSED'
    STATUS_CHOICES = [
        (STATUS_OPEN, 'Open'),
        (STATUS_FULL, 'Full'),
        (STATUS_CLOSED, 'Closed'),
    ]

    competition = models.ForeignKey(
        Competition,
        on_delete=models.CASCADE,
        related_name='rooms',
    )
    creator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='created_team_rooms',
    )
    title = models.CharField(max_length=160)
    looking_for_roles = models.CharField(
        max_length=250,
        help_text='Roles or skills needed, e.g. Backend Dev, UI/UX Designer, Roamer.',
    )
    description = models.TextField(
        help_text='Describe who you are looking for, team goals, criteria, and schedule.',
    )
    max_members = models.PositiveSmallIntegerField(
        default=3,
        validators=[MinValueValidator(2), MaxValueValidator(20)],
    )
    contact_info = models.CharField(
        max_length=150,
        blank=True,
        help_text='Optional contact handle (Discord, WhatsApp, Line) for interested teammates.',
    )
    status = models.CharField(
        max_length=15,
        choices=STATUS_CHOICES,
        default=STATUS_OPEN,
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', '-created_at']),
            models.Index(fields=['competition', 'status']),
        ]

    @property
    def accepted_count(self) -> int:
        annotated = getattr(self, 'accepted_members_count', None)
        if annotated is not None:
            return annotated
        return self.memberships.filter(status=TeamMembership.STATUS_ACCEPTED).count()

    @property
    def spots_left(self) -> int:
        return max(0, self.max_members - self.accepted_count)

    def sync_capacity_status(self, save: bool = True) -> None:
        """Keep OPEN/FULL synced with accepted member count unless explicitly CLOSED."""
        if self.status == self.STATUS_CLOSED:
            return
        accepted = self.memberships.filter(status=TeamMembership.STATUS_ACCEPTED).count()
        desired = self.STATUS_FULL if accepted >= self.max_members else self.STATUS_OPEN
        if self.status != desired:
            self.status = desired
            if save:
                self.save(update_fields=['status', 'updated_at'])

    def save(self, *args, **kwargs):
        self.title = self.title.strip()
        self.looking_for_roles = self.looking_for_roles.strip()
        self.contact_info = self.contact_info.strip()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.title} ({self.competition.title})'


class TeamMembership(models.Model):
    """Membership or join request for a TeamRoom."""

    STATUS_PENDING = 'PENDING'
    STATUS_ACCEPTED = 'ACCEPTED'
    STATUS_REJECTED = 'REJECTED'
    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_ACCEPTED, 'Accepted'),
        (STATUS_REJECTED, 'Rejected'),
    ]

    room = models.ForeignKey(
        TeamRoom,
        on_delete=models.CASCADE,
        related_name='memberships',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='team_memberships',
    )
    role_applied = models.CharField(max_length=120, blank=True)
    message = models.TextField(blank=True)
    status = models.CharField(
        max_length=15,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['created_at']
        constraints = [
            models.UniqueConstraint(fields=['room', 'user'], name='unique_user_per_team_room'),
        ]

    def __str__(self) -> str:
        return f'{self.user.username} in {self.room.title} ({self.status})'
