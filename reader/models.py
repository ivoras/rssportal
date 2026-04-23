from django.contrib.auth import get_user_model
from django.db import models

User = get_user_model()


class Group(models.Model):
    name = models.CharField(max_length=120)
    owner = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="feed_groups",
    )
    is_public = models.BooleanField(default=False)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["position", "name"]
        unique_together = [("owner", "name")]

    def __str__(self) -> str:
        return self.name


class Feed(models.Model):
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="feeds")
    url = models.URLField(max_length=1000)
    title = models.CharField(max_length=300, blank=True)
    position = models.PositiveIntegerField(default=0)
    etag = models.CharField(max_length=200, blank=True)
    last_modified = models.CharField(max_length=200, blank=True)
    last_fetched = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True)

    class Meta:
        ordering = ["position", "id"]
        constraints = [
            models.UniqueConstraint(fields=["group", "url"], name="uniq_feed_url_per_group"),
        ]

    def __str__(self) -> str:
        return self.title or self.url


class Item(models.Model):
    feed = models.ForeignKey(Feed, on_delete=models.CASCADE, related_name="items")
    guid = models.CharField(max_length=500, db_index=True)
    title = models.CharField(max_length=500)
    link = models.URLField(max_length=1000)
    description_html = models.TextField(blank=True)
    summary_text = models.TextField(blank=True)
    published_at = models.DateTimeField(null=True, blank=True, db_index=True)
    author = models.CharField(max_length=200, blank=True)
    image_url = models.URLField(max_length=1000, blank=True)
    audio_url = models.URLField(max_length=1000, blank=True)
    audio_mime = models.CharField(max_length=80, blank=True)
    audio_length = models.BigIntegerField(null=True, blank=True)
    duration = models.CharField(max_length=40, blank=True)

    class Meta:
        unique_together = [("feed", "guid")]
        ordering = ["-published_at"]

    def __str__(self) -> str:
        return self.title[:80]


class MagicCode(models.Model):
    PURPOSE_CHOICES = [("register", "register"), ("login", "login")]
    email = models.EmailField(db_index=True)
    purpose = models.CharField(max_length=10, choices=PURPOSE_CHOICES)
    pending_display_name = models.CharField(max_length=120, blank=True)
    code_hash = models.CharField(max_length=128)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)


class UserPreference(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="prefs")
    home_view = models.CharField(
        max_length=10,
        default="groups",
        choices=[("groups", "groups"), ("all", "all"), ("feeds", "feeds")],
    )
    home_density = models.CharField(
        max_length=10,
        default="cards",
        choices=[("cards", "cards"), ("compact", "compact")],
    )


class Star(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="stars")
    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name="star_rows")
    starred_at = models.DateTimeField(auto_now_add=True)
    note = models.CharField(max_length=500, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "item"], name="uniq_star_user_item"),
        ]
        ordering = ["-starred_at"]
        indexes = [
            models.Index(fields=["user", "-starred_at"]),
        ]
