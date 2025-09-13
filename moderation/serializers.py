from rest_framework import serializers
from .models import ProductReview, ProductNote


class ProductReviewSerializer(serializers.ModelSerializer):
    """Product review serializer"""
    
    author_name = serializers.CharField(source='author.nickname', read_only=True)
    pros_list = serializers.ListField(source='get_pros_list', read_only=True)
    cons_list = serializers.ListField(source='get_cons_list', read_only=True)
    usage_tips_list = serializers.ListField(source='get_usage_tips_list', read_only=True)
    star_range = serializers.ListField(source='get_star_range', read_only=True)
    filled_stars = serializers.ListField(source='get_filled_stars', read_only=True)
    empty_stars = serializers.ListField(source='get_empty_stars', read_only=True)
    
    class Meta:
        model = ProductReview
        fields = [
            'id', 'title', 'content', 'rating', 'pros', 'cons', 'usage_tips',
            'pros_list', 'cons_list', 'usage_tips_list', 'author_name',
            'star_range', 'filled_stars', 'empty_stars', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class ProductNoteSerializer(serializers.ModelSerializer):
    """Product note serializer (admin only)"""
    
    author_name = serializers.CharField(source='author.nickname', read_only=True)
    resolved_by_name = serializers.CharField(source='resolved_by.nickname', read_only=True)
    note_type_display = serializers.CharField(source='get_note_type_display', read_only=True)
    priority_class = serializers.CharField(source='get_priority_display_class', read_only=True)
    type_class = serializers.CharField(source='get_type_display_class', read_only=True)
    
    class Meta:
        model = ProductNote
        fields = [
            'id', 'title', 'content', 'note_type', 'note_type_display',
            'priority', 'priority_class', 'type_class', 'is_resolved',
            'author_name', 'resolved_by_name', 'resolved_at', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']