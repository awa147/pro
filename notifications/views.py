from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from django.utils import timezone
from django.db.models import Q, Count
from django.shortcuts import get_object_or_404
from .models import Notification, NotificationTemplate, NotificationPreference, NotificationLog
from .serializers import (
    NotificationSerializer, NotificationCreateSerializer, NotificationUpdateSerializer,
    NotificationTemplateSerializer, NotificationPreferenceSerializer,
    NotificationLogSerializer, BulkNotificationSerializer
)
from .tasks import send_notification_task, send_bulk_notifications_task
from accounts.models import User

class NotificationViewSet(viewsets.ModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        
        # 用户只能查看自己的通知
        queryset = Notification.objects.filter(recipient=user).select_related(
            'recipient', 'sender', 'event'
        )
        
        # 过滤参数
        is_read = self.request.query_params.get('is_read')
        notification_type = self.request.query_params.get('type')
        
        if is_read is not None:
            queryset = queryset.filter(is_read=is_read.lower() == 'true')
        
        if notification_type:
            queryset = queryset.filter(notification_type=notification_type)
        
        return queryset

    def get_serializer_class(self):
        if self.action == 'create':
            return NotificationCreateSerializer
        elif self.action in ['update', 'partial_update']:
            return NotificationUpdateSerializer
        return NotificationSerializer

    def perform_create(self, serializer):
        notification = serializer.save()
        
        # 如果是即时通知，立即发送
        if not notification.scheduled_for:
            send_notification_task.delay(notification.id)

    @action(detail=True, methods=['post'])
    def mark_as_read(self, request, pk=None):
        """标记通知为已读"""
        notification = self.get_object()
        notification.mark_as_read()
        return Response(NotificationSerializer(notification).data)

    @action(detail=False, methods=['post'])
    def mark_all_as_read(self, request):
        """标记所有通知为已读"""
        user = request.user
        unread_notifications = Notification.objects.filter(
            recipient=user, is_read=False
        )
        
        updated_count = unread_notifications.update(
            is_read=True,
            read_at=timezone.now()
        )
        
        return Response({
            'message': f'Marked {updated_count} notifications as read',
            'updated_count': updated_count
        })

    @action(detail=False, methods=['get'])
    def unread_count(self, request):
        """获取未读通知数量"""
        count = Notification.objects.filter(
            recipient=request.user, is_read=False
        ).count()
        
        return Response({'unread_count': count})

    @action(detail=False, methods=['post'])
    def send_bulk(self, request):
        """发送批量通知"""
        serializer = BulkNotificationSerializer(data=request.data)
        
        if serializer.is_valid():
            data = serializer.validated_data
            
            # 检查权限（只有管理员和组织者可以发送批量通知）
            if not request.user.is_staff:
                return Response(
                    {'error': 'Permission denied. Only staff can send bulk notifications.'},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            # 异步发送批量通知
            send_bulk_notifications_task.delay(
                data['recipient_ids'],
                data['title'],
                data['message'],
                data['notification_type'],
                data['priority'],
                data['send_email'],
                data['send_sms'],
                data['send_push'],
                data['send_in_app'],
                request.user.id
            )
            
            return Response({
                'message': f'Bulk notification scheduled for {len(data["recipient_ids"])} users'
            })
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class NotificationTemplateViewSet(viewsets.ModelViewSet):
    serializer_class = NotificationTemplateSerializer
    permission_classes = [permissions.IsAdminUser]

    def get_queryset(self):
        return NotificationTemplate.objects.all()

class NotificationPreferenceViewSet(viewsets.ModelViewSet):
    serializer_class = NotificationPreferenceSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return NotificationPreference.objects.filter(user=self.request.user)

    def get_object(self):
        """获取或创建用户偏好设置"""
        obj, created = NotificationPreference.objects.get_or_create(
            user=self.request.user
        )
        return obj

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

class NotificationLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = NotificationLogSerializer
    permission_classes = [permissions.IsAdminUser]

    def get_queryset(self):
        return NotificationLog.objects.select_related('notification')

class AdminNotificationViewSet(viewsets.ModelViewSet):
    """管理员通知管理视图"""
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAdminUser]

    def get_queryset(self):
        return Notification.objects.all().select_related('recipient', 'sender', 'event')

    @action(detail=True, methods=['post'])
    def resend(self, request, pk=None):
        """重新发送通知"""
        notification = self.get_object()
        
        if notification.is_sent:
            # 创建新的发送记录
            notification.id = None
            notification.is_sent = False
            notification.sent_at = None
            notification.read_at = None
            notification.is_read = False
            notification.save()
        
        send_notification_task.delay(notification.id)
        
        return Response(NotificationSerializer(notification).data)

    @action(detail=False, methods=['get'])
    def stats(self, request):
        """获取通知统计信息"""
        stats = {
            'total_notifications': Notification.objects.count(),
            'sent_notifications': Notification.objects.filter(is_sent=True).count(),
            'read_notifications': Notification.objects.filter(is_read=True).count(),
            'notification_types': Notification.objects.values('notification_type')
                .annotate(count=Count('id'))
                .order_by('-count'),
            'delivery_stats': NotificationLog.objects.values('channel', 'status')
                .annotate(count=Count('id'))
                .order_by('channel', 'status'),
        }
        
        return Response(stats)