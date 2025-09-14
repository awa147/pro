from django.contrib import admin
from .models import Notification, NotificationTemplate, NotificationPreference, NotificationLog

@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ['title', 'recipient', 'notification_type', 'is_read', 'is_sent', 'created_at']
    list_filter = ['notification_type', 'is_read', 'is_sent', 'priority', 'created_at']
    search_fields = ['title', 'recipient__email', 'message']
    readonly_fields = ['created_at', 'sent_at', 'read_at']
    date_hierarchy = 'created_at'
    actions = ['mark_as_read', 'mark_as_unread', 'resend_notifications']

    def mark_as_read(self, request, queryset):
        updated = queryset.update(is_read=True, read_at=timezone.now())
        self.message_user(request, f'{updated} notifications marked as read.')
    mark_as_read.short_description = 'Mark selected notifications as read'

    def mark_as_unread(self, request, queryset):
        updated = queryset.update(is_read=False, read_at=None)
        self.message_user(request, f'{updated} notifications marked as unread.')
    mark_as_unread.short_description = 'Mark selected notifications as unread'

    def resend_notifications(self, request, queryset):
        from .tasks import send_notification_task
        for notification in queryset:
            send_notification_task.delay(notification.id)
        self.message_user(request, f'{queryset.count()} notifications queued for resending.')
    resend_notifications.short_description = 'Resend selected notifications'

@admin.register(NotificationTemplate)
class NotificationTemplateAdmin(admin.ModelAdmin):
    list_display = ['name', 'template_type', 'is_active', 'is_system', 'created_at']
    list_filter = ['template_type', 'is_active', 'is_system']
    search_fields = ['name', 'subject', 'description']
    readonly_fields = ['created_at', 'updated_at']

@admin.register(NotificationPreference)
class NotificationPreferenceAdmin(admin.ModelAdmin):
    list_display = ['user', 'email_enabled', 'sms_enabled', 'push_enabled', 'in_app_enabled']
    list_filter = ['email_enabled', 'sms_enabled', 'push_enabled', 'in_app_enabled']
    search_fields = ['user__email', 'user__username']
    readonly_fields = ['created_at', 'updated_at']

@admin.register(NotificationLog)
class NotificationLogAdmin(admin.ModelAdmin):
    list_display = ['notification', 'channel', 'status', 'sent_at', 'created_at']
    list_filter = ['channel', 'status', 'sent_at']
    search_fields = ['notification__title', 'error_message']
    readonly_fields = ['created_at', 'updated_at', 'sent_at', 'delivered_at']