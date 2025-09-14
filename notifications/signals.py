from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.utils import timezone
from events.models import Event, EventRegistration
from accounts.models import User
from .models import Notification
from .tasks import send_notification_task

@receiver(post_save, sender=EventRegistration)
def handle_registration_notification(sender, instance, created, **kwargs):
    """处理报名相关的通知"""
    if created:
        # 报名确认通知
        notification = Notification.objects.create(
            title="Registration Confirmed",
            message=f"Your registration for {instance.event.title} has been confirmed.",
            notification_type='registration_confirmed',
            recipient=instance.user,
            event=instance.event,
            send_email=True,
            send_in_app=True
        )
        send_notification_task.delay(notification.id)
    
    elif instance.status_changed():
        # 状态变更通知
        if instance.status == 'waitlisted':
            notification = Notification.objects.create(
                title="Waitlisted for Event",
                message=f"You have been waitlisted for {instance.event.title}.",
                notification_type='registration_waitlisted',
                recipient=instance.user,
                event=instance.event,
                send_email=True,
                send_in_app=True
            )
        elif instance.status == 'cancelled':
            notification = Notification.objects.create(
                title="Registration Cancelled",
                message=f"Your registration for {instance.event.title} has been cancelled.",
                notification_type='registration_cancelled',
                recipient=instance.user,
                event=instance.event,
                send_email=True,
                send_in_app=True
            )
        send_notification_task.delay(notification.id)

@receiver(post_save, sender=Event)
def handle_event_notification(sender, instance, created, **kwargs):
    """处理事件相关的通知"""
    if not created and instance.status_changed():
        if instance.status == 'cancelled':
            # 事件取消通知
            registrations = EventRegistration.objects.filter(
                event=instance,
                status__in=['confirmed', 'waitlisted']
            )
            
            for registration in registrations:
                notification = Notification.objects.create(
                    title="Event Cancelled",
                    message=f"The event {instance.title} has been cancelled.",
                    notification_type='event_cancelled',
                    recipient=registration.user,
                    event=instance,
                    send_email=True,
                    send_in_app=True
                )
                send_notification_task.delay(notification.id)
        
        elif instance.status == 'approved' and instance.start_datetime:
            # 事件提醒通知（在开始前24小时发送）
            reminder_time = instance.start_datetime - timezone.timedelta(hours=24)
            
            registrations = EventRegistration.objects.filter(
                event=instance,
                status='confirmed'
            )
            
            for registration in registrations:
                notification = Notification.objects.create(
                    title="Event Reminder",
                    message=f"Reminder: {instance.title} starts in 24 hours.",
                    notification_type='event_reminder',
                    recipient=registration.user,
                    event=instance,
                    send_email=True,
                    send_in_app=True,
                    scheduled_for=reminder_time
                )

@receiver(post_save, sender=User)
def create_notification_preferences(sender, instance, created, **kwargs):
    """创建用户时自动创建通知偏好设置"""
    if created:
        from .models import NotificationPreference
        NotificationPreference.objects.get_or_create(user=instance)