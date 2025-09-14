from rest_framework import serializers
from django.utils import timezone
from .models import Notification, NotificationTemplate, NotificationPreference, NotificationLog
from accounts.serializers import UserSerializer
from events.serializers import EventSerializer
from accounts.models import User
from events.models import Event 
class NotificationSerializer(serializers.ModelSerializer):
    recipient = UserSerializer(read_only=True)
    sender = UserSerializer(read_only=True)
    event = EventSerializer(read_only=True)
    is_expired = serializers.BooleanField(read_only=True)
    is_scheduled = serializers.BooleanField(read_only=True)

    class Meta:
        model = Notification
        fields = [
            'id', 'title', 'message', 'notification_type', 'priority',
            'recipient', 'sender', 'event', 'is_read', 'is_sent',
            'scheduled_for', 'expires_at', 'send_email', 'send_sms',
            'send_push', 'send_in_app', 'created_at', 'sent_at', 'read_at',
            'metadata', 'is_expired', 'is_scheduled'
        ]
        read_only_fields = [
            'created_at', 'sent_at', 'read_at', 'is_sent'
        ]

class NotificationCreateSerializer(serializers.ModelSerializer):
    recipient_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        source='recipient', write_only=True
    )
    sender_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        source='sender', write_only=True, required=False, allow_null=True
    )
    event_id = serializers.PrimaryKeyRelatedField(
        queryset=Event.objects.all(),
        source='event', write_only=True, required=False, allow_null=True
    )

    class Meta:
        model = Notification
        fields = [
            'title', 'message', 'notification_type', 'priority',
            'recipient_id', 'sender_id', 'event_id', 'scheduled_for',
            'expires_at', 'send_email', 'send_sms', 'send_push',
            'send_in_app', 'metadata'
        ]

    def validate_scheduled_for(self, value):
        if value and value < timezone.now():
            raise serializers.ValidationError("Scheduled time cannot be in the past")
        return value

    def validate_expires_at(self, value):
        if value and value < timezone.now():
            raise serializers.ValidationError("Expiration time cannot be in the past")
        return value

class NotificationUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ['is_read']
        read_only_fields = ['is_read']

    def update(self, instance, validated_data):
        # 标记为已读时记录时间
        if validated_data.get('is_read') and not instance.is_read:
            instance.read_at = timezone.now()
        return super().update(instance, validated_data)

class NotificationTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationTemplate
        fields = [
            'id', 'name', 'template_type', 'subject', 'content',
            'description', 'variables', 'is_active', 'is_system',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']

class NotificationPreferenceSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    is_in_quiet_hours = serializers.BooleanField(read_only=True)

    class Meta:
        model = NotificationPreference
        fields = [
            'id', 'user', 'email_enabled', 'sms_enabled', 'push_enabled',
            'in_app_enabled', 'event_reminders', 'event_updates',
            'registration_updates', 'system_alerts', 'organizer_messages',
            'feedback_requests', 'promotional', 'email_frequency',
            'quiet_hours_start', 'quiet_hours_end', 'is_in_quiet_hours',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']

class NotificationLogSerializer(serializers.ModelSerializer):
    notification = NotificationSerializer(read_only=True)

    class Meta:
        model = NotificationLog
        fields = [
            'id', 'notification', 'channel', 'status', 'error_message',
            'provider_response', 'sent_at', 'delivered_at', 'created_at',
            'updated_at'
        ]
        read_only_fields = '__all__'

class BulkNotificationSerializer(serializers.Serializer):
    """批量通知序列化器"""
    recipient_ids = serializers.ListField(
        child=serializers.IntegerField(),
        min_length=1
    )
    title = serializers.CharField(max_length=200)
    message = serializers.CharField()
    notification_type = serializers.ChoiceField(choices=Notification.NOTIFICATION_TYPES)
    priority = serializers.ChoiceField(choices=Notification.PRIORITY_CHOICES, default='medium')
    send_email = serializers.BooleanField(default=True)
    send_sms = serializers.BooleanField(default=False)
    send_push = serializers.BooleanField(default=False)
    send_in_app = serializers.BooleanField(default=True)

    def validate_recipient_ids(self, value):
        from accounts.models import User
        valid_users = User.objects.filter(id__in=value)
        if len(valid_users) != len(value):
            raise serializers.ValidationError("Some user IDs are invalid")
        return value