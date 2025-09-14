from django.contrib import admin
from .models import CheckIn, CheckInStation, AttendanceRecord, BulkCheckIn

@admin.register(CheckIn)
class CheckInAdmin(admin.ModelAdmin):
    list_display = ['user', 'event', 'checkin_time', 'checkin_method', 'status']
    list_filter = ['status', 'checkin_method', 'checkin_time', 'event']
    search_fields = ['user__email', 'user__username', 'event__title']
    readonly_fields = ['checkin_time', 'ip_address']
    date_hierarchy = 'checkin_time'

@admin.register(CheckInStation)
class CheckInStationAdmin(admin.ModelAdmin):
    list_display = ['name', 'event', 'is_active', 'created_at']
    list_filter = ['is_active', 'event']
    search_fields = ['name', 'event__title']
    filter_horizontal = ['allowed_users']

@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = ['event', 'total_registrations', 'total_checkins', 'checkin_rate', 'updated_at']
    list_filter = ['event']
    search_fields = ['event__title']
    readonly_fields = ['updated_at']

@admin.register(BulkCheckIn)
class BulkCheckInAdmin(admin.ModelAdmin):
    list_display = ['event', 'processed_by', 'status', 'successful', 'failed', 'processed_at']
    list_filter = ['status', 'processed_at']
    search_fields = ['event__title', 'processed_by__email']
    readonly_fields = ['processed_at', 'completed_at']