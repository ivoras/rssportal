from django.contrib import admin

from .models import Feed, Group, Item, MagicCode, Star, UserPreference


@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "is_public", "position")


@admin.register(Feed)
class FeedAdmin(admin.ModelAdmin):
    list_display = ("title", "url", "group", "position", "last_fetched")


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ("title", "feed", "published_at")


@admin.register(MagicCode)
class MagicCodeAdmin(admin.ModelAdmin):
    list_display = ("email", "purpose", "created_at", "expires_at", "consumed_at", "attempts")


@admin.register(UserPreference)
class UserPreferenceAdmin(admin.ModelAdmin):
    list_display = ("user", "home_view")


@admin.register(Star)
class StarAdmin(admin.ModelAdmin):
    list_display = ("user", "item", "starred_at")
