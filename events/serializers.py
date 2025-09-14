from rest_framework import serializers
from django.utils import timezone
from .models import Event, EventCategory, EventRegistration, EventFeedback, EventImage
from accounts.serializers import UserSerializer

class EventCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = EventCategory
        fields = '__all__'

class EventImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = EventImage
        fields = ['id', 'image', 'caption', 'is_primary', 'uploaded_at']

class EventSerializer(serializers.ModelSerializer):
    organizer = UserSerializer(read_only=True)
    category = EventCategorySerializer(read_only=True)
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=EventCategory.objects.filter(is_active=True),
        source='category', write_only=True
    )
    registration_count = serializers.IntegerField(read_only=True)
    available_slots = serializers.IntegerField(read_only=True)
    is_upcoming = serializers.BooleanField(read_only=True)
    is_ongoing = serializers.BooleanField(read_only=True)
    is_past = serializers.BooleanField(read_only=True)
    is_full = serializers.BooleanField(read_only=True)
    images = EventImageSerializer(many=True, read_only=True)

    class Meta:
        model = Event
        fields = [
            'id', 'title', 'description', 'short_description', 'category', 'category_id',
            'event_type', 'start_datetime', 'end_datetime', 'registration_deadline',
            'venue', 'address', 'location_map_url', 'is_online', 'online_link',
            'cover_image', 'max_attendees', 'is_registration_required', 'registration_fee',
            'status', 'is_featured', 'is_public', 'organizer', 'co_organizers',
            'contact_email', 'contact_phone', 'created_at', 'updated_at',
            'registration_count', 'available_slots', 'is_upcoming', 'is_ongoing',
            'is_past', 'is_full', 'images'
        ]
        read_only_fields = ['organizer', 'created_at', 'updated_at', 'approved_at', 'approved_by']

    def validate(self, data):
        # Validate datetime logic
        if data['start_datetime'] >= data['end_datetime']:
            raise serializers.ValidationError("End datetime must be after start datetime")
        
        if data.get('registration_deadline') and data['registration_deadline'] > data['start_datetime']:
            raise serializers.ValidationError("Registration deadline must be before event start time")
        
        return data

    def create(self, validated_data):
        # Set the organizer to the current user
        validated_data['organizer'] = self.context['request'].user
        return super().create(validated_data)

class EventRegistrationSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    event = EventSerializer(read_only=True)
    event_id = serializers.PrimaryKeyRelatedField(
        queryset=Event.objects.filter(status='approved'),
        source='event', write_only=True
    )

    class Meta:
        model = EventRegistration
        fields = [
            'id', 'event', 'event_id', 'user', 'status', 'registration_date',
            'number_of_guests', 'special_requirements', 'payment_status',
            'payment_amount', 'ticket_number', 'qr_code', 'notes'
        ]
        read_only_fields = ['user', 'registration_date', 'ticket_number', 'qr_code']

    def validate(self, data):
        event = data['event']
        user = self.context['request'].user
        
        # Check if user already registered
        if EventRegistration.objects.filter(event=event, user=user).exists():
            raise serializers.ValidationError("You have already registered for this event")
        
        # Check registration deadline
        if event.registration_deadline and timezone.now() > event.registration_deadline:
            raise serializers.ValidationError("Registration deadline has passed")
        
        # Check if event is full
        if event.is_full:
            raise serializers.ValidationError("Event is full")
        
        # Check guest count
        if data.get('number_of_guests', 0) > 5:  # Max 5 guests
            raise serializers.ValidationError("Maximum 5 guests allowed per registration")
        
        return data

    def create(self, validated_data):
        validated_data['user'] = self.context['request'].user
        return super().create(validated_data)

class EventFeedbackSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    event = EventSerializer(read_only=True)

    class Meta:
        model = EventFeedback
        fields = ['id', 'event', 'user', 'rating', 'comment', 'would_recommend', 'created_at', 'is_anonymous']
        read_only_fields = ['user', 'created_at']

    def validate(self, data):
        event = self.context['event']
        user = self.context['request'].user
        
        # Check if user attended the event
        if not EventRegistration.objects.filter(event=event, user=user, status='attended').exists():
            raise serializers.ValidationError("You must attend the event to provide feedback")
        
        # Check if feedback already exists
        if EventFeedback.objects.filter(event=event, user=user).exists():
            raise serializers.ValidationError("You have already provided feedback for this event")
        
        return data