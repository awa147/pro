from django.utils import timezone
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.conf import settings
from .models import Notification, NotificationTemplate

def send_notification(recipient, title, message, notification_type='message', 
                     priority='medium', sender=None, event=None, **kwargs):
    """发送通知的通用工具函数"""
    notification = Notification.objects.create(
        title=title,
        message=message,
        notification_type=notification_type,
        priority=priority,
        recipient=recipient,
        sender=sender,
        event=event,
        **kwargs
    )
    
    # 立即发送
    from .tasks import send_notification_task
    send_notification_task.delay(notification.id)
    
    return notification

def render_notification_template(template_name, context, template_type='email'):
    """渲染通知模板"""
    try:
        template = NotificationTemplate.objects.get(
            name=template_name,
            template_type=template_type,
            is_active=True
        )
        
        # 渲染内容
        rendered_content = template.content.format(**context)
        rendered_subject = template.subject.format(**context) if template.subject else ""
        
        return rendered_subject, rendered_content
        
    except NotificationTemplate.DoesNotExist:
        # 使用默认模板
        if template_type == 'email':
            subject = context.get('subject', 'Notification')
            message = context.get('message', '')
            return subject, message
        
        return "", context.get('message', '')

def get_user_notification_stats(user):
    """获取用户通知统计"""
    stats = {
        'total': Notification.objects.filter(recipient=user).count(),
        'unread': Notification.objects.filter(recipient=user, is_read=False).count(),
        'read': Notification.objects.filter(recipient=user, is_read=True).count(),
        'by_type': Notification.objects.filter(recipient=user)
            .values('notification_type')
            .annotate(count=Count('id'))
            .order_by('-count')
    }
    return stats

def should_send_notification(user, notification_type):
    """检查是否应该发送特定类型的通知"""
    try:
        preferences = user.notification_preferences
        
        if notification_type == 'event_reminder':
            return preferences.event_reminders
        elif notification_type == 'event_update':
            return preferences.event_updates
        elif notification_type in ['registration_confirmed', 'registration_waitlisted', 'registration_cancelled']:
            return preferences.registration_updates
        elif notification_type == 'system_alert':
            return preferences.system_alerts
        elif notification_type == 'organizer_invite':
            return preferences.organizer_messages
        elif notification_type == 'feedback_request':
            return preferences.feedback_requests
        elif notification_type == 'promotional':
            return preferences.promotional
        
        return True  # 默认发送
        
    except NotificationPreference.DoesNotExist:
        return True  # 如果没有偏好设置，默认发送

def schedule_event_reminders(event):
    """为事件安排提醒通知"""
    from .tasks import send_notification_task
    
    if not event.start_datetime or event.status != 'approved':
        return
    
    registrations = EventRegistration.objects.filter(
        event=event,
        status='confirmed'
    )
    
    # 24小时前提醒
    reminder_24h = event.start_datetime - timezone.timedelta(hours=24)
    
    for registration in registrations:
        notification = Notification.objects.create(
            title=f"Reminder: {event.title}",
            message=f"Don't forget! {event.title} starts in 24 hours.",
            notification_type='event_reminder',
            recipient=registration.user,
            event=event,
            send_email=True,
            send_in_app=True,
            scheduled_for=reminder_24h
        )