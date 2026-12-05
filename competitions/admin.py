from django.contrib import admin
from .models import Competition, TeamMembership, TeamRoom


@admin.register(Competition)
class CompetitionAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'organizer', 'registration_deadline', 'created_by', 'created_at')
    list_filter = ('category', 'registration_deadline')
    search_fields = ('title', 'organizer', 'description', 'created_by__username')


@admin.register(TeamRoom)
class TeamRoomAdmin(admin.ModelAdmin):
    list_display = ('title', 'competition', 'creator', 'status', 'max_members', 'created_at')
    list_filter = ('status', 'competition__category')
    search_fields = ('title', 'looking_for_roles', 'description', 'competition__title', 'creator__username')


@admin.register(TeamMembership)
class TeamMembershipAdmin(admin.ModelAdmin):
    list_display = ('room', 'user', 'role_applied', 'status', 'created_at')
    list_filter = ('status',)
    search_fields = ('room__title', 'user__username', 'role_applied')
