from django.db import models
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator
from accounts.models import User
from events.models import Event

class Notification(models.Model):
    """通知消息模型"""
    NOTIFICATION_TYPES = [
        ('event_reminder', 'Event Reminder'),
        ('event_update', 'Event Update'),
        ('event_cancelled', 'Event Cancelled'),
        ('registration_confirmed', 'Registration Confirmed'),
        ('registration_waitlisted', 'Registration Waitlisted'),
        ('registration_cancelled', 'Registration Cancelled'),
        ('checkin_success', 'Check-in Successful'),
        ('new_event', 'New Event Announcement'),
        ('system_alert', 'System Alert'),
        ('organizer_invite', 'Organizer Invitation'),
        ('feedback_request', 'Feedback Request'),
        ('message', 'Direct Message'),
    ]
    
    PRIORITY_CHOICES = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('urgent', 'Urgent'),
    ]
    
    # 基本信息
    title = models.CharField(max_length=200)
    message = models.TextField()
    notification_type = models.CharField(max_length=50, choices=NOTIFICATION_TYPES)
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default='medium')
    
    # 关联信息
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    sender = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, 
                              related_name='sent_notifications')
    event = models.ForeignKey(Event, on_delete=models.CASCADE, null=True, blank=True, 
                             related_name='notifications')
    
    # 状态和元数据
    is_read = models.BooleanField(default=False)
    is_sent = models.BooleanField(default=False)
    scheduled_for = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    
    # 发送渠道
    send_email = models.BooleanField(default=True)
    send_sms = models.BooleanField(default=False)
    send_push = models.BooleanField(default=False)
    send_in_app = models.BooleanField(default=True)
    
    # 跟踪信息
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    
    # 自定义数据
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['recipient', 'is_read']),
            models.Index(fields=['notification_type']),
            models.Index(fields=['created_at']),
            models.Index(fields=['scheduled_for']),
        ]

    def __str__(self):
        return f"{self.title} - {self.recipient.email}"

    def mark_as_read(self):
        """标记为已读"""
        if not self.is_read:
            self.is_read = True
            self.read_at = timezone.now()
            self.save()

    def mark_as_sent(self):
        """标记为已发送"""
        if not self.is_sent:
            self.is_sent = True
            self.sent_at = timezone.now()
            self.save()

    @property
    def is_expired(self):
        """检查通知是否过期"""
        if self.expires_at:
            return timezone.now() > self.expires_at
        return False

    @property
    def is_scheduled(self):
        """检查是否是定时通知"""
        return self.scheduled_for is not None

    @property
    def should_send_now(self):
        """检查是否应该立即发送"""
        if self.is_scheduled:
            return timezone.now() >= self.scheduled_for and not self.is_sent
        return not self.is_sent

class NotificationTemplate(models.Model):
    """通知模板模型"""
    TEMPLATE_TYPES = [
        ('email', 'Email'),
        ('sms', 'SMS'),
        ('push', 'Push Notification'),
        ('in_app', 'In-App Notification'),
    ]
    
    name = models.CharField(max_length=100, unique=True)
    template_type = models.CharField(max_length=10, choices=TEMPLATE_TYPES)
    subject = models.CharField(max_length=200, blank=True)
    content = models.TextField()
    description = models.TextField(blank=True)
    
    # 变量占位符
    variables = models.JSONField(default=list, blank=True)
    
    # 状态
    is_active = models.BooleanField(default=True)
    is_system = models.BooleanField(default=False)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.get_template_type_display()})"

class NotificationPreference(models.Model):
    """用户通知偏好设置"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='notification_preferences')
    
    # 渠道偏好
    email_enabled = models.BooleanField(default=True)
    sms_enabled = models.BooleanField(default=False)
    push_enabled = models.BooleanField(default=True)
    in_app_enabled = models.BooleanField(default=True)
    
    # 通知类型偏好
    event_reminders = models.BooleanField(default=True)
    event_updates = models.BooleanField(default=True)
    registration_updates = models.BooleanField(default=True)
    system_alerts = models.BooleanField(default=True)
    organizer_messages = models.BooleanField(default=True)
    feedback_requests = models.BooleanField(default=True)
    promotional = models.BooleanField(default=False)
    
    # 频率限制
    email_frequency = models.CharField(max_length=20, choices=[
        ('immediate', 'Immediate'),
        ('daily', 'Daily Digest'),
        ('weekly', 'Weekly Digest'),
    ], default='immediate')
    
    quiet_hours_start = models.TimeField(null=True, blank=True)
    quiet_hours_end = models.TimeField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Notification Preference'
        verbose_name_plural = 'Notification Preferences'

    def __str__(self):
        return f"Preferences for {user.email}"

    @property
    def is_in_quiet_hours(self):
        """检查当前是否在静默时段"""
        if self.quiet_hours_start and self.quiet_hours_end:
            now = timezone.now().time()
            return self.quiet_hours_start <= now <= self.quiet_hours_end
        return False

class NotificationLog(models.Model):
    """通知发送日志"""
    notification = models.ForeignKey(Notification, on_delete=models.CASCADE, related_name='logs')
    channel = models.CharField(max_length=10, choices=[
        ('email', 'Email'),
        ('sms', 'SMS'),
        ('push', 'Push'),
        ('in_app', 'In-App'),
    ])
    status = models.CharField(max_length=20, choices=[
        ('pending', 'Pending'),
        ('sent', 'Sent'),
        ('failed', 'Failed'),
        ('delivered', 'Delivered'),
        ('read', 'Read'),
    ], default='pending')
    error_message = models.TextField(blank=True)
    provider_response = models.JSONField(default=dict, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['notification', 'channel']),
            models.Index(fields=['status']),
        ]

    def __str__(self):
        return f"{self.notification.title} - {self.channel} - {self.status}"