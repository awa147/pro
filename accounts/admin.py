from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, UserProfile, Organization, OrganizationMembership

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ['email', 'username', 'first_name', 'last_name', 'role', 'is_verified', 'is_staff']
    list_filter = ['role', 'is_verified', 'is_staff', 'is_superuser', 'date_joined']
    search_fields = ['email', 'username', 'first_name', 'last_name', 'student_id']
    ordering = ['-date_joined']
    
    fieldsets = BaseUserAdmin.fieldsets + (
        ('University Information', {
            'fields': ('student_id', 'faculty', 'department', 'year_of_study')
        }),
        ('Role and Permissions', {
            'fields': ('role', 'is_verified', 'is_organizer')
        }),
        ('Preferences', {
            'fields': ('email_notifications', 'sms_notifications', 'preferred_categories')
        }),
        ('Additional Information', {
            'fields': ('phone_number', 'date_of_birth', 'profile_picture', 'bio', 'organizer_bio')
        }),
    )

@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'created_at']
    search_fields = ['user__email', 'user__username']
    readonly_fields = ['created_at', 'updated_at']

@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ['name', 'contact_email', 'is_verified', 'is_active', 'created_at']
    list_filter = ['is_verified', 'is_active']
    search_fields = ['name', 'contact_email']
    filter_horizontal = ['members', 'admins']
    readonly_fields = ['created_at', 'updated_at']

@admin.register(OrganizationMembership)
class OrganizationMembershipAdmin(admin.ModelAdmin):
    list_display = ['user', 'organization', 'role', 'status', 'joined_date']
    list_filter = ['role', 'status', 'organization']
    search_fields = ['user__email', 'organization__name']
    readonly_fields = ['joined_date']