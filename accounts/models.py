from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Custom user model supporting student and administrator roles."""

    ROLE_STUDENT = 'student'
    ROLE_ADMIN = 'admin'
    ROLE_CHOICES = [
        (ROLE_STUDENT, 'Student'),
        (ROLE_ADMIN, 'Administrator'),
    ]

    email = models.EmailField(unique=True)
    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default=ROLE_STUDENT,
        db_index=True,
    )

    @property
    def is_administrator(self) -> bool:
        return bool(self.is_superuser or self.is_staff or self.role == self.ROLE_ADMIN)

    @property
    def display_name(self) -> str:
        full_name = self.get_full_name().strip()
        return full_name if full_name else self.username

    def __str__(self) -> str:
        return f'{self.username} ({self.get_role_display()})'


class UserProfile(models.Model):
    """Academic profile metadata scoped to each user."""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profile',
    )
    university = models.CharField(max_length=150, blank=True)
    major = models.CharField(max_length=150, blank=True)
    current_semester = models.CharField(
        max_length=60,
        default='2025/2026 - Odd',
        blank=True,
    )
    target_gpa = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f'Profile for {self.user.username}'
