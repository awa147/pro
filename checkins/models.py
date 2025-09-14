from django.db import models
from django.utils import timezone
from accounts.models import User
from events.models import Event, EventRegistration

class CheckIn(models.Model):
    """签到记录模型"""
    STATUS_CHOICES = [
        ('success', 'Success'),
        ('duplicate', 'Duplicate'),
        ('invalid', 'Invalid'),
        ('expired', 'Expired'),
        ('not_registered', 'Not Registered'),
    ]
    
    # 关联信息
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='checkins')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='checkins')
    registration = models.ForeignKey(EventRegistration, on_delete=models.CASCADE, 
                                   related_name='checkins', null=True, blank=True)
    
    # 签到信息
    checkin_time = models.DateTimeField(auto_now_add=True)
    checkin_method = models.CharField(max_length=20, choices=[
        ('qr_code', 'QR Code'),
        ('manual', 'Manual Entry'),
        ('nfc', 'NFC'),
        ('barcode', 'Barcode'),
    ], default='manual')
    
    # 状态和验证
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='success')
    verified_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                  related_name='verified_checkins')
    notes = models.TextField(blank=True)
    
    # 地理位置信息（可选）
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    
    # 设备信息
    device_type = models.CharField(max_length=50, blank=True)
    browser = models.CharField(max_length=100, blank=True)
    
    class Meta:
        ordering = ['-checkin_time']
        indexes = [
            models.Index(fields=['event', 'user']),
            models.Index(fields=['checkin_time']),
            models.Index(fields=['status']),
        ]
        unique_together = ['event', 'user']  # 每个用户在每个事件只能成功签到一次

    def __str__(self):
        return f"{self.user.email} - {self.event.title} - {self.checkin_time}"

    def save(self, *args, **kwargs):
        # 自动关联对应的报名记录
        if not self.registration and self.event and self.user:
            try:
                self.registration = EventRegistration.objects.get(
                    event=self.event, 
                    user=self.user,
                    status__in=['confirmed', 'waitlisted', 'attended']
                )
            except EventRegistration.DoesNotExist:
                pass
        
        super().save(*args, **kwargs)

class CheckInStation(models.Model):
    """签到站点模型"""
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='checkin_stations')
    name = models.CharField(max_length=100)
    location = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    
    # 权限控制
    allowed_users = models.ManyToManyField(User, blank=True, related_name='allowed_stations')
    is_active = models.BooleanField(default=True)
    
    # QR Code 信息
    qr_code = models.ImageField(upload_to='checkin/qrcodes/', blank=True)
    qr_code_data = models.CharField(max_length=255, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        unique_together = ['event', 'name']

    def __str__(self):
        return f"{self.name} - {self.event.title}"

class AttendanceRecord(models.Model):
    """考勤记录汇总"""
    event = models.OneToOneField(Event, on_delete=models.CASCADE, related_name='attendance')
    total_registrations = models.PositiveIntegerField(default=0)
    total_checkins = models.PositiveIntegerField(default=0)
    unique_attendees = models.PositiveIntegerField(default=0)
    checkin_rate = models.FloatField(default=0.0)  # 签到率
    
    # 时间分布
    first_checkin = models.DateTimeField(null=True, blank=True)
    last_checkin = models.DateTimeField(null=True, blank=True)
    peak_checkin_time = models.DateTimeField(null=True, blank=True)
    
    # 统计信息
    avg_checkin_duration = models.FloatField(null=True, blank=True)  # 平均签到时长（分钟）
    no_show_count = models.PositiveIntegerField(default=0)
    
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = 'Attendance Records'

    def __str__(self):
        return f"Attendance for {self.event.title}"

    def update_statistics(self):
        """更新考勤统计信息"""
        from django.db.models import Count, Min, Max, Avg
        
        checkins = CheckIn.objects.filter(event=self.event, status='success')
        registrations = EventRegistration.objects.filter(
            event=self.event, 
            status__in=['confirmed', 'attended']
        )
        
        self.total_registrations = registrations.count()
        self.total_checkins = checkins.count()
        self.unique_attendees = checkins.values('user').distinct().count()
        
        if self.total_registrations > 0:
            self.checkin_rate = (self.unique_attendees / self.total_registrations) * 100
        
        # 时间统计
        time_stats = checkins.aggregate(
            first=Min('checkin_time'),
            last=Max('checkin_time'),
            avg_duration=Avg('checkin_time')
        )
        
        self.first_checkin = time_stats['first']
        self.last_checkin = time_stats['last']
        
        self.save()

class BulkCheckIn(models.Model):
    """批量签到记录"""
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='bulk_checkins')
    processed_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='bulk_checkins')
    
    # 文件信息
    file = models.FileField(upload_to='checkin/bulk/')
    original_filename = models.CharField(max_length=255)
    
    # 处理结果
    total_records = models.PositiveIntegerField(default=0)
    successful = models.PositiveIntegerField(default=0)
    failed = models.PositiveIntegerField(default=0)
    errors = models.JSONField(default=list, blank=True)
    
    processed_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    status = models.CharField(max_length=20, choices=[
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ], default='processing')

    class Meta:
        ordering = ['-processed_at']

    def __str__(self):
        return f"Bulk Check-in for {self.event.title} by {self.processed_by.email}"