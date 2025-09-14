from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from django.utils import timezone
from django.db.models import Q, Count
from .models import CheckIn, CheckInStation, AttendanceRecord, BulkCheckIn
from .serializers import (
    CheckInSerializer, CheckInCreateSerializer, CheckInStationSerializer,
    AttendanceRecordSerializer, BulkCheckInSerializer
)
from events.models import Event, EventRegistration
from accounts.models import User

class CheckInViewSet(viewsets.ModelViewSet):
    serializer_class = CheckInSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        
        # 组织者可以查看自己活动的签到记录
        if user.is_staff:
            return CheckIn.objects.all().select_related('event', 'user', 'registration')
        
        # 普通用户只能查看自己的签到记录
        # 组织者可以查看自己组织活动的签到记录
        organizer_events = Event.objects.filter(
            Q(organizer=user) | Q(co_organizers=user)
        )
        
        return CheckIn.objects.filter(
            Q(user=user) | Q(event__in=organizer_events)
        ).select_related('event', 'user', 'registration')

    @action(detail=False, methods=['post'])
    def create_checkin(self, request):
        """创建签到记录"""
        serializer = CheckInCreateSerializer(data=request.data, context={'request': request})
        
        if serializer.is_valid():
            data = serializer.validated_data
            event = data['event']
            user = data['user']
            
            # 检查权限（必须是组织者或工作人员）
            if not (request.user.is_staff or 
                   event.organizer == request.user or 
                   request.user in event.co_organizers.all()):
                return Response(
                    {'error': 'Permission denied. Only event organizers can check in attendees.'},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            # 创建签到记录
            checkin = CheckIn.objects.create(
                event=event,
                user=user,
                registration=data.get('registration'),
                checkin_method=data.get('checkin_method', 'manual'),
                verified_by=request.user,
                latitude=data.get('latitude'),
                longitude=data.get('longitude'),
                notes=data.get('notes', ''),
                ip_address=self.get_client_ip(request),
                device_type=request.META.get('HTTP_USER_AGENT', '')[:50],
                browser=self.get_browser_info(request)
            )
            
            # 更新报名状态为已参加
            if data.get('registration'):
                registration = data['registration']
                registration.status = 'attended'
                registration.save()
            
            # 更新考勤统计
            self.update_attendance_record(event)
            
            return Response(
                CheckInSerializer(checkin).data,
                status=status.HTTP_201_CREATED
            )
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['get'])
    def event_stats(self, request, event_id=None):
        """获取活动的签到统计"""
        try:
            event = Event.objects.get(id=event_id)
        except Event.DoesNotExist:
            return Response({'error': 'Event not found'}, status=status.HTTP_404_NOT_FOUND)
        
        # 检查权限
        if not (request.user.is_staff or 
               event.organizer == request.user or 
               request.user in event.co_organizers.all()):
            return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)
        
        stats = {
            'total_registrations': EventRegistration.objects.filter(
                event=event, status__in=['confirmed', 'attended']
            ).count(),
            'total_checkins': CheckIn.objects.filter(event=event, status='success').count(),
            'unique_attendees': CheckIn.objects.filter(
                event=event, status='success'
            ).values('user').distinct().count(),
            'checkin_methods': CheckIn.objects.filter(
                event=event, status='success'
            ).values('checkin_method').annotate(count=Count('id')),
            'recent_checkins': CheckInSerializer(
                CheckIn.objects.filter(event=event, status='success').order_by('-checkin_time')[:10],
                many=True
            ).data
        }
        
        return Response(stats)

    def get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip

    def get_browser_info(self, request):
        return request.META.get('HTTP_USER_AGENT', 'Unknown')[:100]

    def update_attendance_record(self, event):
        """更新考勤记录"""
        record, created = AttendanceRecord.objects.get_or_create(event=event)
        record.update_statistics()

class CheckInStationViewSet(viewsets.ModelViewSet):
    serializer_class = CheckInStationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        
        if user.is_staff:
            return CheckInStation.objects.all().select_related('event')
        
        # 组织者只能查看自己活动的签到站
        organizer_events = Event.objects.filter(
            Q(organizer=user) | Q(co_organizers=user)
        )
        return CheckInStation.objects.filter(event__in=organizer_events).select_related('event')

    def perform_create(self, serializer):
        station = serializer.save()
        
        # 自动生成QR码数据（简化版）
        if not station.qr_code_data:
            station.qr_code_data = f"checkin_station_{station.id}"
            station.save()

class AttendanceRecordViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AttendanceRecordSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        
        if user.is_staff:
            return AttendanceRecord.objects.all().select_related('event')
        
        # 组织者只能查看自己活动的考勤记录
        organizer_events = Event.objects.filter(
            Q(organizer=user) | Q(co_organizers=user)
        )
        return AttendanceRecord.objects.filter(event__in=organizer_events).select_related('event')

class BulkCheckInViewSet(viewsets.ModelViewSet):
    serializer_class = BulkCheckInSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        
        if user.is_staff:
            return BulkCheckIn.objects.all().select_related('event', 'processed_by')
        
        # 组织者只能查看自己活动的批量签到记录
        organizer_events = Event.objects.filter(
            Q(organizer=user) | Q(co_organizers=user)
        )
        return BulkCheckIn.objects.filter(event__in=organizer_events).select_related('event', 'processed_by')

    def perform_create(self, serializer):
        serializer.save(processed_by=self.request.user)