from celery import shared_task
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings
from django.template.loader import render_to_string
from .models import Notification, NotificationLog
from accounts.models import User

@shared_task
def send_notification_task(notification_id):
    """发送单个通知任务"""
    try:
        notification = Notification.objects.get(id=notification_id)
        
        # 检查通知是否应该发送
        if not notification.should_send_now:
            return
        
        # 检查用户偏好
        preferences = notification.recipient.notification_preferences
        
        # 发送邮件
        if notification.send_email and preferences.email_enabled and not preferences.is_in_quiet_hours:
            send_email_notification(notification)
        
        # 发送应用内通知（总是发送，不受偏好限制）
        if notification.send_in_app:
            create_in_app_notification(notification)
        
        # 标记为已发送
        notification.mark_as_sent()
        
    except Notification.DoesNotExist:
        pass

@shared_task
def send_bulk_notifications_task(recipient_ids, title, message, notification_type, 
                               priority, send_email, send_sms, send_push, 
                               send_in_app, sender_id):
    """发送批量通知任务"""
    try:
        sender = User.objects.get(id=sender_id)
        recipients = User.objects.filter(id__in=recipient_ids)
        
        for recipient in recipients:
            notification = Notification.objects.create(
                title=title,
                message=message,
                notification_type=notification_type,
                priority=priority,
                recipient=recipient,
                sender=sender,
                send_email=send_email,
                send_sms=send_sms,
                send_push=send_push,
                send_in_app=send_in_app
            )
            
            # 立即发送
            send_notification_task.delay(notification.id)
            
    except Exception as e:
        # 记录错误
        pass

@shared_task
def send_scheduled_notifications():
    """发送所有到期的定时通知"""
    now = timezone.now()
    scheduled_notifications = Notification.objects.filter(
        scheduled_for__lte=now,
        is_sent=False
    )
    
    for notification in scheduled_notifications:
        send_notification_task.delay(notification.id)

@shared_task
def cleanup_expired_notifications():
    """清理过期的通知"""
    now = timezone.now()
    expired_notifications = Notification.objects.filter(
        expires_at__lte=now,
        is_read=False
    )
    
    # 标记为已读（而不是删除，保留历史记录）
    expired_notifications.update(is_read=True, read_at=now)

def send_email_notification(notification):
    """发送邮件通知"""
    try:
        subject = notification.title
        message = notification.message
        
        # 使用模板渲染
        context = {
            'notification': notification,
            'recipient': notification.recipient,
            'event': notification.event,
        }
        
        html_message = render_to_string('notifications/email_template.html', context)
        
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[notification.recipient.email],
            html_message=html_message,
            fail_silently=False,
        )
        
        # 记录发送日志
        NotificationLog.objects.create(
            notification=notification,
            channel='email',
            status='sent',
            sent_at=timezone.now()
        )
        
    except Exception as e:
        # 记录失败日志
        NotificationLog.objects.create(
            notification=notification,
            channel='email',
            status='failed',
            error_message=str(e)
        )

def create_in_app_notification(notification):
    """创建应用内通知"""
    # 应用内通知已经通过模型创建，这里只需要记录日志
    NotificationLog.objects.create(
        notification=notification,
        channel='in_app',
        status='sent',
        sent_at=timezone.now()
    )