from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser, AllowAny
from django_filters.rest_framework import DjangoFilterBackend
from django.utils import timezone
from django.db.models import Q, Count, Avg
from .models import Event, EventCategory, EventRegistration, EventFeedback
from .serializers import (
    EventSerializer, EventCategorySerializer,
    EventRegistrationSerializer, EventFeedbackSerializer
)
from .permissions import IsOrganizerOrReadOnly, IsEventApproved
from .filters import EventFilter

class EventCategoryViewSet(viewsets.ModelViewSet):
    queryset = EventCategory.objects.filter(is_active=True)
    serializer_class = EventCategorySerializer
    permission_classes = [IsAdminUser]
    pagination_class = None

class EventViewSet(viewsets.ModelViewSet):
    serializer_class = EventSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = EventFilter
    search_fields = ['title', 'description', 'venue', 'organizer__email']
    ordering_fields = ['start_datetime', 'created_at', 'registration_count']
    ordering = ['-start_datetime']

    def get_queryset(self):
        queryset = Event.objects.select_related('organizer', 'category').prefetch_related('images')
        
        # Different querysets based on user role and action
        if self.action == 'list':
            # Public events only for listing
            queryset = queryset.filter(status='approved', is_public=True)
        elif self.action in ['retrieve', 'upcoming', 'featured']:
            # Allow viewing approved events or user's own events
            if self.request.user.is_authenticated:
                queryset = queryset.filter(
                    Q(status='approved') | 
                    Q(organizer=self.request.user) |
                    Q(co_organizers=self.request.user)
                )
            else:
                queryset = queryset.filter(status='approved', is_public=True)
        elif self.request.user.is_staff:
            # Staff can see all events
            return queryset
        elif self.request.user.is_authenticated:
            # Users can see their own events and approved public events
            queryset = queryset.filter(
                Q(organizer=self.request.user) |
                Q(co_organizers=self.request.user) |
                Q(status='approved', is_public=True)
            )
        else:
            # Anonymous users only see approved public events
            queryset = queryset.filter(status='approved', is_public=True)
        
        return queryset

    def get_permissions(self):
        if self.action in ['list', 'retrieve', 'upcoming', 'featured', 'categories']:
            permission_classes = [AllowAny]
        elif self.action in ['create', 'my_events', 'my_registrations']:
            permission_classes = [IsAuthenticated]
        elif self.action in ['update', 'partial_update', 'destroy']:
            permission_classes = [IsOrganizerOrReadOnly]
        else:
            permission_classes = [IsAdminUser]
        
        return [permission() for permission in permission_classes]

    def perform_create(self, serializer):
        serializer.save(organizer=self.request.user)

    @action(detail=False, methods=['get'])
    def upcoming(self, request):
        """Get upcoming events"""
        queryset = self.get_queryset().filter(
            status='approved',
            start_datetime__gt=timezone.now()
        ).order_by('start_datetime')[:10]
        
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def featured(self, request):
        """Get featured events"""
        queryset = self.get_queryset().filter(
            status='approved',
            is_featured=True,
            start_datetime__gt=timezone.now()
        ).order_by('start_datetime')[:6]
        
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def my_events(self, request):
        """Get events organized by the current user"""
        queryset = self.get_queryset().filter(
            Q(organizer=request.user) | Q(co_organizers=request.user)
        ).distinct()
        
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def register(self, request, pk=None):
        """Register for an event"""
        event = self.get_object()
        
        if event.status != 'approved':
            return Response(
                {'error': 'Event is not available for registration'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        serializer = EventRegistrationSerializer(
            data=request.data,
            context={'request': request}
        )
        
        if serializer.is_valid():
            registration = serializer.save()
            return Response(
                EventRegistrationSerializer(registration).data,
                status=status.HTTP_201_CREATED
            )
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['get'])
    def registrations(self, request, pk=None):
        """Get event registrations (organizer only)"""
        event = self.get_object()
        
        if not (request.user == event.organizer or request.user in event.co_organizers.all() or request.user.is_staff):
            return Response(
                {'error': 'Permission denied'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        registrations = event.registrations.select_related('user')
        serializer = EventRegistrationSerializer(registrations, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['get'])
    def feedback(self, request, pk=None):
        """Get event feedback"""
        event = self.get_object()
        feedbacks = event.feedbacks.select_related('user')
        serializer = EventFeedbackSerializer(feedbacks, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def submit_feedback(self, request, pk=None):
        """Submit feedback for an event"""
        event = self.get_object()
        
        serializer = EventFeedbackSerializer(
            data=request.data,
            context={'request': request, 'event': event}
        )
        
        if serializer.is_valid():
            feedback = serializer.save(event=event, user=request.user)
            return Response(
                EventFeedbackSerializer(feedback).data,
                status=status.HTTP_201_CREATED
            )
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class EventRegistrationViewSet(viewsets.ModelViewSet):
    serializer_class = EventRegistrationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return EventRegistration.objects.filter(user=self.request.user).select_related('event', 'user')

    @action(detail=False, methods=['get'])
    def upcoming(self, request):
        """Get user's upcoming event registrations"""
        registrations = self.get_queryset().filter(
            event__start_datetime__gt=timezone.now(),
            status__in=['confirmed', 'waitlisted']
        ).order_by('event__start_datetime')
        
        serializer = self.get_serializer(registrations, many=True)
        return Response(serializer.data)

class EventFeedbackViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = EventFeedbackSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return EventFeedback.objects.filter(user=self.request.user).select_related('event')