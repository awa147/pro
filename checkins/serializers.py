from rest_framework import serializers
from django.utils import timezone
from .models import CheckIn, CheckInStation, AttendanceRecord, BulkCheckIn
from events.serializers import EventSerializer
from accounts.serializers import UserSerializer
from events.models import Event
from accounts.models import User
class CheckInSerializer(serializers.ModelSerializer):
    event = EventSerializer(read_only=True)
    user = UserSerializer(read_only=True)
    event_id = serializers.PrimaryKeyRelatedField(
        queryset=Event.objects.filter(status='approved'),
        source='event', write_only=True
    )
    user_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        source='user', write_only=True
    )

    class Meta:
        model = CheckIn
        fields = [
            'id', 'event', 'event_id', 'user', 'user_id', 'registration',
            'checkin_time', 'checkin_method', 'status', 'verified_by',
            'notes', 'latitude', 'longitude', 'ip_address',
            'device_type', 'browser'
        ]
        read_only_fields = [
            'checkin_time', 'status', 'verified_by', 'registration',
            'ip_address', 'device_type', 'browser'
        ]

class CheckInCreateSerializer(serializers.Serializer):
    """创建签到记录的序列化器"""
    event_id = serializers.IntegerField()
    user_id = serializers.IntegerField(required=False)
    ticket_number = serializers.CharField(required=False)
    qr_code_data = serializers.CharField(required=False)
    checkin_method = serializers.CharField(default='manual')
    latitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True)

    def validate(self, data):
        from events.models import Event, EventRegistration
        from accounts.models import User
        
        event_id = data.get('event_id')
        user_id = data.get('user_id')
        ticket_number = data.get('ticket_number')
        qr_code_data = data.get('qr_code_data')

        # 获取事件
        try:
            event = Event.objects.get(id=event_id, status='approved')
        except Event.DoesNotExist:
            raise serializers.ValidationError("Event not found or not approved")
        
        data['event'] = event

        # 验证用户身份
        user = None
        if user_id:
            try:
                user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                raise serializers.ValidationError("User not found")
        elif ticket_number:
            try:
                registration = EventRegistration.objects.get(
                    ticket_number=ticket_number,
                    event=event,
                    status__in=['confirmed', 'waitlisted']
                )
                user = registration.user
            except EventRegistration.DoesNotExist:
                raise serializers.ValidationError("Invalid ticket number")
        elif qr_code_data:
            # 这里可以添加QR码解析逻辑
            # 暂时简单处理，假设QR码包含用户ID或票号
            try:
                if qr_code_data.isdigit():
                    user = User.objects.get(id=int(qr_code_data))
                else:
                    registration = EventRegistration.objects.get(
                        ticket_number=qr_code_data,
                        event=event,
                        status__in=['confirmed', 'waitlisted']
                    )
                    user = registration.user
            except (User.DoesNotExist, EventRegistration.DoesNotExist, ValueError):
                raise serializers.ValidationError("Invalid QR code data")
        else:
            raise serializers.ValidationError("Either user_id, ticket_number, or qr_code_data is required")

        if not user:
            raise serializers.ValidationError("Unable to identify user")

        data['user'] = user

        # 检查用户是否已报名
        try:
            registration = EventRegistration.objects.get(
                event=event,
                user=user,
                status__in=['confirmed', 'waitlisted']
            )
            data['registration'] = registration
        except EventRegistration.DoesNotExist:
            raise serializers.ValidationError("User is not registered for this event")

        # 检查是否已签到
        if CheckIn.objects.filter(event=event, user=user, status='success').exists():
            raise serializers.ValidationError("User has already checked in")

        return data

class CheckInStationSerializer(serializers.ModelSerializer):
    event = EventSerializer(read_only=True)
    event_id = serializers.PrimaryKeyRelatedField(
        queryset=Event.objects.filter(status='approved'),
        source='event', write_only=True
    )
    qr_code_url = serializers.SerializerMethodField()

    class Meta:
        model = CheckInStation
        fields = [
            'id', 'event', 'event_id', 'name', 'location', 'description',
            'is_active', 'qr_code', 'qr_code_url', 'qr_code_data',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['qr_code_data', 'created_at', 'updated_at']

    def get_qr_code_url(self, obj):
        if obj.qr_code:
            return obj.qr_code.url
        return None

class AttendanceRecordSerializer(serializers.ModelSerializer):
    event = EventSerializer(read_only=True)

    class Meta:
        model = AttendanceRecord
        fields = [
            'id', 'event', 'total_registrations', 'total_checkins',
            'unique_attendees', 'checkin_rate', 'first_checkin',
            'last_checkin', 'peak_checkin_time', 'avg_checkin_duration',
            'no_show_count', 'updated_at'
        ]
        read_only_fields = '__all__'

class BulkCheckInSerializer(serializers.ModelSerializer):
    event = EventSerializer(read_only=True)
    processed_by = UserSerializer(read_only=True)

    class Meta:
        model = BulkCheckIn
        fields = [
            'id', 'event', 'processed_by', 'file', 'original_filename',
            'total_records', 'successful', 'failed', 'errors',
            'processed_at', 'completed_at', 'status'
        ]
        read_only_fields = [
            'processed_by', 'total_records', 'successful', 'failed',
            'errors', 'processed_at', 'completed_at', 'status'
        ]