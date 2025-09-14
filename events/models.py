from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone
from accounts.models import User

class EventCategory(models.Model):
    """活动分类模型"""
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    color = models.CharField(max_length=7, default='#3B82F6')  # Hex color
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = 'Event Categories'
        ordering = ['name']

    def __str__(self):
        return self.name

class Event(models.Model):
    """活动模型"""
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('pending', 'Pending Approval'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('cancelled', 'Cancelled'),
        ('completed', 'Completed'),
    ]

    EVENT_TYPE_CHOICES = [
        ('academic', 'Academic Seminar'),
        ('club', 'Club Activity'),
        ('cultural', 'Cultural Festival'),
        ('workshop', 'Workshop'),
        ('sports', 'Sports Event'),
        ('social', 'Social Gathering'),
        ('other', 'Other'),
    ]

    # Basic information
    title = models.CharField(max_length=200)
    description = models.TextField()
    short_description = models.CharField(max_length=300, blank=True)
    category = models.ForeignKey(EventCategory, on_delete=models.SET_NULL, null=True, related_name='events')
    event_type = models.CharField(max_length=20, choices=EVENT_TYPE_CHOICES, default='other')
    
    # Timing
    start_datetime = models.DateTimeField()
    end_datetime = models.DateTimeField()
    registration_deadline = models.DateTimeField(null=True, blank=True)
    
    # Location
    venue = models.CharField(max_length=200)
    address = models.TextField()
    location_map_url = models.URLField(blank=True)
    is_online = models.BooleanField(default=False)
    online_link = models.URLField(blank=True)
    
    # Media
    cover_image = models.ImageField(upload_to='events/covers/', blank=True)
    gallery_images = models.ManyToManyField('EventImage', blank=True,related_name='event_galleries')
    
    # Capacity and registration
    max_attendees = models.PositiveIntegerField(default=0)  # 0 means unlimited
    is_registration_required = models.BooleanField(default=True)
    registration_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    
    # Status and metadata
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    is_featured = models.BooleanField(default=False)
    is_public = models.BooleanField(default=True)
    
    # Organizer information
    organizer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='organized_events')
    co_organizers = models.ManyToManyField(User, blank=True, related_name='co_organized_events')
    contact_email = models.EmailField()
    contact_phone = models.CharField(max_length=20, blank=True)
    
    # System fields
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_events')

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'start_datetime']),
            models.Index(fields=['organizer', 'status']),
            models.Index(fields=['is_featured', 'start_datetime']),
        ]

    def __str__(self):
        return self.title

    @property
    def is_upcoming(self):
        return self.start_datetime > timezone.now() and self.status == 'approved'

    @property
    def is_ongoing(self):
        now = timezone.now()
        return self.start_datetime <= now <= self.end_datetime and self.status == 'approved'

    @property
    def is_past(self):
        return self.end_datetime < timezone.now()

    @property
    def registration_count(self):
        return self.registrations.filter(status='confirmed').count()

    @property
    def available_slots(self):
        if self.max_attendees == 0:
            return float('inf')
        return max(0, self.max_attendees - self.registration_count)

    @property
    def is_full(self):
        return self.max_attendees > 0 and self.registration_count >= self.max_attendees

class EventImage(models.Model):
    """活动图片模型"""
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='events/gallery/')
    caption = models.CharField(max_length=200, blank=True)
    is_primary = models.BooleanField(default=False)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_primary', 'uploaded_at']

    def __str__(self):
        return f"Image for {self.event.title}"

class EventRegistration(models.Model):
    """活动报名模型"""
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('confirmed', 'Confirmed'),
        ('waitlisted', 'Waitlisted'),
        ('cancelled', 'Cancelled'),
        ('attended', 'Attended'),
        ('no_show', 'No Show'),
    ]

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='registrations')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='event_registrations')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    registration_date = models.DateTimeField(auto_now_add=True)
    number_of_guests = models.PositiveIntegerField(default=0)
    special_requirements = models.TextField(blank=True)
    payment_status = models.BooleanField(default=False)
    payment_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    ticket_number = models.CharField(max_length=20, unique=True, blank=True)
    qr_code = models.ImageField(upload_to='qrcodes/', blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        unique_together = ['event', 'user']
        ordering = ['-registration_date']

    def __str__(self):
        return f"{self.user.email} - {self.event.title}"

class EventFeedback(models.Model):
    """活动反馈模型"""
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='feedbacks')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='event_feedbacks')
    rating = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.TextField(blank=True)
    would_recommend = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_anonymous = models.BooleanField(default=False)

    class Meta:
        unique_together = ['event', 'user']
        ordering = ['-created_at']

    def __str__(self):
        return f"Feedback for {self.event.title} by {self.user.email}"