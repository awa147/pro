import django_filters
from django.utils import timezone
from .models import Event
from django.db.models import Avg
class EventFilter(django_filters.FilterSet):
    category = django_filters.CharFilter(field_name='category__name')
    event_type = django_filters.CharFilter(field_name='event_type')
    venue = django_filters.CharFilter(field_name='venue', lookup_expr='icontains')
    organizer = django_filters.CharFilter(field_name='organizer__email')
    
    start_date = django_filters.DateFilter(field_name='start_datetime', lookup_expr='gte')
    end_date = django_filters.DateFilter(field_name='start_datetime', lookup_expr='lte')
    
    status = django_filters.CharFilter(field_name='status')
    is_online = django_filters.BooleanFilter(field_name='is_online')
    is_featured = django_filters.BooleanFilter(field_name='is_featured')
    
    min_rating = django_filters.NumberFilter(method='filter_min_rating')
    
    class Meta:
        model = Event
        fields = ['category', 'event_type', 'venue', 'organizer', 'status', 
                 'is_online', 'is_featured', 'start_date', 'end_date']

    def filter_min_rating(self, queryset, name, value):
        """
        Filter events with average rating greater than or equal to the value
        """
        return queryset.annotate(
            avg_rating=Avg('feedbacks__rating')
        ).filter(avg_rating__gte=value)