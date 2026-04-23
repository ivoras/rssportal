from __future__ import annotations

import json
from datetime import date, timedelta
from types import SimpleNamespace

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Exists, Max, OuterRef, Prefetch
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .forms import CodeForm, EmailForm, GroupNameForm, RegisterForm
from .models import Feed, Group, Item, MagicCode, Star, UserPreference
from .search import search_items
from .utils import (
    generate_code,
    hash_code,
    parse_and_store,
    rate_limited_send,
    send_magic_email,
    verify_code,
)

User = get_user_model()
REFRESH_COOLDOWN = timedelta(seconds=60)


def get_visible_groups(user):
    if user.is_authenticated:
        return Group.objects.filter(owner=user).order_by("position", "name")
    return Group.objects.filter(is_public=True).order_by("position", "name")


def can_view_item(user, item: Item) -> bool:
    g = item.feed.group
    if g.is_public:
        return True
    return user.is_authenticated and g.owner_id == user.id


def get_or_create_prefs(user):
    prefs, _ = UserPreference.objects.get_or_create(user=user, defaults={"home_view": "groups"})
    return prefs


def _persist_home_view(request, v: str):
    if request.user.is_authenticated:
        prefs = get_or_create_prefs(request.user)
        prefs.home_view = v
        prefs.save(update_fields=["home_view"])
    else:
        request.session["rp_home_view"] = v
    resp = redirect("reader:home")
    if not request.user.is_authenticated:
        resp.set_cookie("rp_view", v, max_age=365 * 24 * 3600, samesite="Lax")
    return resp


def _persist_home_density(request, d: str):
    if request.user.is_authenticated:
        prefs = get_or_create_prefs(request.user)
        prefs.home_density = d
        prefs.save(update_fields=["home_density"])
    else:
        request.session["rp_home_density"] = d
    resp = redirect("reader:home")
    if not request.user.is_authenticated:
        resp.set_cookie("rp_density", d, max_age=365 * 24 * 3600, samesite="Lax")
    return resp


def _current_home_view(request) -> str:
    if request.user.is_authenticated:
        return get_or_create_prefs(request.user).home_view
    return request.session.get("rp_home_view") or request.COOKIES.get("rp_view") or "groups"


def _current_home_density(request) -> str:
    if request.user.is_authenticated:
        return get_or_create_prefs(request.user).home_density
    return (
        request.session.get("rp_home_density")
        or request.COOKIES.get("rp_density")
        or "cards"
    )


def _annotate_starred(qs, user):
    if not user.is_authenticated:
        return qs
    star_sub = Star.objects.filter(user=user, item_id=OuterRef("pk"))
    return qs.annotate(is_starred=Exists(star_sub))


def _starred_virtual_group(user, limit=30):
    if not user.is_authenticated:
        return None
    qs = (
        Item.objects.filter(star_rows__user=user)
        .select_related("feed", "feed__group")
        .order_by("-star_rows__starred_at")
        .distinct()[:limit]
    )
    qs = _annotate_starred(qs, user)
    items = list(qs)
    if not items:
        return None
    count = Star.objects.filter(user=user).count()
    return SimpleNamespace(
        id=None,
        is_virtual=True,
        is_public=False,
        name="Starred",
        recent_items=items,
        star_count=count,
    )


def _recent_items_for_group(group, user, limit=30):
    qs = (
        Item.objects.filter(feed__group=group)
        .select_related("feed", "feed__group")
        .order_by("-published_at")[:limit]
    )
    return list(_annotate_starred(qs, user))


def _recent_items_for_feed(feed, user, limit=30):
    qs = (
        Item.objects.filter(feed=feed)
        .select_related("feed", "feed__group")
        .order_by("-published_at")[:limit]
    )
    return list(_annotate_starred(qs, user))


def _fmt_mon_day(d: date) -> str:
    return f"{d.strftime('%b')} {d.day}"


def day_bucket_label(d: date, today: date) -> str:
    if d == today:
        return "Today"
    if d == today - timedelta(days=1):
        return "Yesterday"
    if d >= today - timedelta(days=6):
        return f"{d.strftime('%A')}, {_fmt_mon_day(d)}"
    if d.year == today.year:
        return _fmt_mon_day(d)
    return f"{_fmt_mon_day(d)}, {d.year}"


def _bucket_items_all_visible(user, groups, page=1, per_page=300):
    gids = [g.id for g in groups]
    cutoff = timezone.now() - timedelta(days=90)
    qs = (
        Item.objects.filter(
            feed__group_id__in=gids,
            published_at__isnull=False,
            published_at__gte=cutoff,
        )
        .select_related("feed", "feed__group")
        .order_by("-published_at")
    )
    qs = _annotate_starred(qs, user)
    paginator = Paginator(qs, per_page)
    page_obj = paginator.get_page(page)
    today = timezone.localdate()
    buckets: list[tuple[str, list]] = []
    current_label = None
    current_list: list = []
    for item in page_obj.object_list:
        if item.published_at:
            d = timezone.localtime(item.published_at).date()
        else:
            d = today
        label = day_bucket_label(d, today)
        if label != current_label:
            if current_label is not None:
                buckets.append((current_label, current_list))
            current_label = label
            current_list = []
        current_list.append(item)
    if current_label is not None:
        buckets.append((current_label, current_list))
    return buckets, page_obj


@require_GET
def home(request):
    v = request.GET.get("view")
    if v in ("groups", "all", "feeds"):
        return _persist_home_view(request, v)

    d = request.GET.get("density")
    if d in ("cards", "compact"):
        return _persist_home_density(request, d)

    view_mode = _current_home_view(request)
    density = _current_home_density(request)
    groups = list(
        get_visible_groups(request.user).prefetch_related(
            Prefetch(
                "feeds",
                queryset=Feed.objects.order_by("position", "id").annotate(
                    total_item_count=Count("items")
                ),
            )
        )
    )
    page = int(request.GET.get("page") or 1)

    context = {
        "view_mode": view_mode,
        "density": density,
        "anonymous_banner": not request.user.is_authenticated,
        "groups_enriched": [],
        "feeds_enriched": [],
        "day_buckets": [],
        "page_obj": None,
    }

    # Compact density always renders feeds-as-cards with their items listed
    # inside. The view-mode toggle only controls how those feed cards are
    # grouped (by group, flat, or flat in chronological recency order).
    if density == "compact":
        compact_limit = 15
        if view_mode == "groups":
            enriched = []
            for g in groups:
                for f in g.feeds.all():
                    f.recent_items = _recent_items_for_feed(
                        f, request.user, limit=compact_limit
                    )
                g.recent_items = []
                enriched.append(g)
            context["groups_enriched"] = enriched
            return render(request, "reader/home.html", context)

        feeds_enriched = []
        for g in groups:
            for f in g.feeds.all():
                f.recent_items = _recent_items_for_feed(
                    f, request.user, limit=compact_limit
                )
                feeds_enriched.append(f)
        if view_mode == "all":
            # Flat list, ordered by most-recent item across all feeds so the
            # freshest feed cards float to the top. Feeds with no items sink.
            def _sort_key(f):
                pub = f.recent_items[0].published_at if f.recent_items else None
                # (has_items_flag, timestamp_or_0). Using timestamp keeps
                # comparison safe across tz-aware/naive datetimes.
                ts = pub.timestamp() if pub is not None else 0
                return (1 if f.recent_items else 0, ts)

            feeds_enriched.sort(key=_sort_key, reverse=True)
        context["feeds_enriched"] = feeds_enriched
        return render(request, "reader/home.html", context)

    if view_mode == "all":
        buckets, page_obj = _bucket_items_all_visible(request.user, groups, page=page)
        context["day_buckets"] = buckets
        context["page_obj"] = page_obj
        return render(request, "reader/home.html", context)

    if view_mode == "feeds":
        feeds_enriched = []
        for g in groups:
            for f in g.feeds.all():
                f.recent_items = _recent_items_for_feed(f, request.user)
                feeds_enriched.append(f)
        context["feeds_enriched"] = feeds_enriched
        return render(request, "reader/home.html", context)

    enriched = []
    for g in groups:
        g.recent_items = _recent_items_for_group(g, request.user)
        enriched.append(g)
    context["groups_enriched"] = enriched
    return render(request, "reader/home.html", context)


@require_http_methods(["GET", "POST"])
def register_view(request):
    if request.user.is_authenticated:
        return redirect("reader:home")
    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data["email"].lower().strip()
            if User.objects.filter(email__iexact=email).exists():
                messages.error(request, "Already registered — use Login.")
                return redirect("reader:login")
            if rate_limited_send(email):
                messages.warning(request, "Please wait a minute before requesting another code.")
                return redirect("reader:register")
            code = generate_code()
            MagicCode.objects.create(
                email=email,
                purpose="register",
                pending_display_name=form.cleaned_data["display_name"].strip(),
                code_hash=hash_code(code),
                expires_at=timezone.now() + timedelta(minutes=15),
            )
            send_magic_email(email, code)
            messages.info(request, "Check your email for the 6-digit code.")
            return redirect(f"/verify/?email={email}")
    else:
        form = RegisterForm(initial={"email": request.GET.get("email", "")})
    return render(request, "reader/register.html", {"form": form})


@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated:
        return redirect("reader:home")
    if request.method == "POST":
        form = EmailForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data["email"].lower().strip()
            if not User.objects.filter(email__iexact=email).exists():
                messages.info(request, "No account for this email — register first.")
                return redirect(f"/register/?email={email}")
            if rate_limited_send(email):
                messages.warning(request, "Please wait a minute before requesting another code.")
                return redirect("reader:login")
            code = generate_code()
            MagicCode.objects.create(
                email=email,
                purpose="login",
                code_hash=hash_code(code),
                expires_at=timezone.now() + timedelta(minutes=15),
            )
            send_magic_email(email, code)
            messages.info(request, "Check your email for the 6-digit code.")
            return redirect(f"/verify/?email={email}")
    else:
        form = EmailForm()
    return render(request, "reader/login.html", {"form": form})


@require_http_methods(["GET", "POST"])
def verify_view(request):
    if request.user.is_authenticated:
        return redirect("reader:home")
    email = (request.GET.get("email") or request.POST.get("email") or "").lower().strip()
    if request.method == "POST":
        form = CodeForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data["email"].lower().strip()
            code = form.cleaned_data["code"].strip()
            mc = (
                MagicCode.objects.filter(email=email, consumed_at__isnull=True)
                .order_by("-created_at")
                .first()
            )
            if not mc or mc.expires_at < timezone.now():
                messages.error(request, "Code expired or invalid. Request a new one.")
                return redirect("reader:login")
            if mc.attempts >= 5:
                messages.error(request, "Too many attempts. Request a new code.")
                return redirect("reader:login")
            if not verify_code(code, mc.code_hash):
                mc.attempts += 1
                mc.save(update_fields=["attempts"])
                messages.error(request, "Wrong code.")
                return render(
                    request,
                    "reader/verify.html",
                    {"form": CodeForm(initial={"email": email})},
                )
            mc.consumed_at = timezone.now()
            mc.save(update_fields=["consumed_at"])
            if mc.purpose == "register":
                user = User.objects.create_user(
                    username=email,
                    email=email,
                    first_name=mc.pending_display_name[:120],
                )
            else:
                user = User.objects.get(email__iexact=email)
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            messages.success(request, "Welcome!")
            return redirect("reader:home")
    else:
        if not email:
            return redirect("reader:login")
        form = CodeForm(initial={"email": email})
    return render(request, "reader/verify.html", {"form": form})


@require_POST
def logout_view(request):
    logout(request)
    return redirect("reader:home")


@require_GET
def search_view(request):
    q = (request.GET.get("q") or "").strip()
    starred_only = request.GET.get("in") == "starred"
    if starred_only and not request.user.is_authenticated:
        return redirect(f"{reverse('reader:login')}?next={request.get_full_path()}")
    results = []
    if q and getattr(settings, "FTS5_AVAILABLE", False):
        results = search_items(request.user, q, starred_only=starred_only, limit=100)
    return render(
        request,
        "reader/search.html",
        {
            "query": q,
            "results": results,
            "starred_only": starred_only,
            "fts_available": getattr(settings, "FTS5_AVAILABLE", False),
        },
    )


@require_GET
def item_detail_json(request, pk):
    item = get_object_or_404(Item.objects.select_related("feed"), pk=pk)
    if not can_view_item(request.user, item):
        raise Http404()
    return JsonResponse(
        {
            "id": item.id,
            "title": item.title,
            "link": item.link,
            "description_html": item.description_html,
            "image_url": item.image_url,
            "audio_url": item.audio_url,
            "audio_mime": item.audio_mime,
            "duration": item.duration,
            "author": item.author,
            "published_at": item.published_at.isoformat() if item.published_at else None,
            "feed_title": item.feed.title or item.feed.url,
        }
    )


def _user_feed(user, pk):
    return get_object_or_404(Feed.objects.select_related("group"), pk=pk, group__owner=user)


@login_required
@require_GET
def manage_feeds(request):
    groups = (
        Group.objects.filter(owner=request.user)
        .prefetch_related(Prefetch("feeds", queryset=Feed.objects.order_by("position", "id")))
        .order_by("position", "name")
    )
    return render(
        request,
        "reader/manage_feeds.html",
        {"groups": groups, "all_groups": groups},
    )


@login_required
@require_POST
def add_group(request):
    form = GroupNameForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Invalid group name.")
        return redirect("reader:manage_feeds")
    name = form.cleaned_data["name"].strip()
    agg = Group.objects.filter(owner=request.user).aggregate(m=Max("position"))
    pos = (agg["m"] or 0) + 1
    try:
        Group.objects.create(owner=request.user, name=name, position=pos)
        messages.success(request, f'Group "{name}" created.')
    except IntegrityError:
        messages.error(request, "A group with that name already exists.")
    return redirect("reader:manage_feeds")


@login_required
@require_POST
def rename_group(request, pk):
    group = get_object_or_404(Group, pk=pk, owner=request.user)
    try:
        data = json.loads(request.body.decode() or "{}")
    except json.JSONDecodeError:
        data = {}
    name = (data.get("name") or request.POST.get("name") or "").strip()
    if not name:
        return JsonResponse({"ok": False, "error": "name required"}, status=400)
    group.name = name[:120]
    try:
        group.save(update_fields=["name"])
    except IntegrityError:
        return JsonResponse({"ok": False, "error": "duplicate name"}, status=400)
    return JsonResponse({"ok": True})


@login_required
@require_POST
def delete_group(request, pk):
    group = get_object_or_404(Group, pk=pk, owner=request.user)
    group.delete()
    messages.success(request, "Group deleted.")
    return redirect("reader:manage_feeds")


@login_required
@require_POST
def reorder_groups(request):
    data = json.loads(request.body.decode())
    order = data.get("order") or []
    with transaction.atomic():
        for pos, gid in enumerate(order):
            Group.objects.filter(pk=gid, owner=request.user).update(position=pos)
    return JsonResponse({"ok": True})


@login_required
@require_POST
def add_feed(request):
    url = (request.POST.get("url") or "").strip()
    try:
        gid = int(request.POST.get("group_id") or request.POST.get("group") or 0)
    except ValueError:
        gid = 0
    group = get_object_or_404(Group, pk=gid, owner=request.user)
    if not url:
        messages.error(request, "URL required.")
        return redirect("reader:manage_feeds")
    if Feed.objects.filter(group=group, url=url).exists():
        messages.warning(request, "That feed is already in this group.")
        return redirect("reader:manage_feeds")
    agg = Feed.objects.filter(group=group).aggregate(m=Max("position"))
    pos = (agg["m"] or 0) + 1
    feed = Feed.objects.create(group=group, url=url, position=pos)
    try:
        c, u = parse_and_store(feed)
        messages.success(request, f"Added feed (+{c} new, ~{u} updated).")
    except Exception:
        messages.info(request, "Feed saved; run fetch or refresh to load items.")
    return redirect("reader:manage_feeds")


@login_required
@require_POST
def delete_feed(request, pk):
    feed = _user_feed(request.user, pk)
    feed.delete()
    messages.success(request, "Feed removed.")
    return redirect("reader:manage_feeds")


@login_required
@require_POST
def move_feed(request, pk):
    feed = _user_feed(request.user, pk)
    data = json.loads(request.body.decode())
    new_gid = int(data["group_id"])
    new_group = get_object_or_404(Group, pk=new_gid, owner=request.user)
    old_gid = feed.group_id
    position = data.get("position")
    with transaction.atomic():
        feed.group = new_group
        if position is not None:
            feed.position = int(position)
        else:
            agg = Feed.objects.filter(group=new_group).exclude(pk=feed.pk).aggregate(m=Max("position"))
            feed.position = (agg["m"] or -1) + 1
        feed.save()
        _renumber_feeds(Feed.objects.filter(group_id=old_gid).order_by("position", "id"))
        _renumber_feeds(Feed.objects.filter(group=new_group).order_by("position", "id"))
    return JsonResponse({"ok": True})


@login_required
@require_POST
def reorder_feeds(request):
    data = json.loads(request.body.decode())
    gid = int(data["group_id"])
    order = [int(x) for x in data.get("order") or []]
    group = get_object_or_404(Group, pk=gid, owner=request.user)
    with transaction.atomic():
        for pos, fid in enumerate(order):
            Feed.objects.filter(pk=fid, group=group).update(position=pos)
    return JsonResponse({"ok": True})


def _renumber_feeds(qs):
    for i, f in enumerate(qs):
        Feed.objects.filter(pk=f.pk).update(position=i)


@login_required
@require_POST
def refresh_feed(request, pk):
    feed = _user_feed(request.user, pk)
    if feed.last_fetched and timezone.now() - feed.last_fetched < REFRESH_COOLDOWN:
        retry = REFRESH_COOLDOWN - (timezone.now() - feed.last_fetched)
        return JsonResponse(
            {"ok": False, "error": "rate_limited", "retry_after": int(retry.total_seconds())},
            status=429,
        )
    try:
        c, u = parse_and_store(feed)
        feed.refresh_from_db()
        return JsonResponse(
            {
                "ok": True,
                "created": c,
                "updated": u,
                "last_fetched": feed.last_fetched.isoformat() if feed.last_fetched else None,
            }
        )
    except Exception as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=502)


@login_required
@require_POST
def refresh_group(request, pk):
    group = get_object_or_404(Group, pk=pk, owner=request.user)
    feeds = list(group.feeds.order_by("position", "id"))
    total_c = total_u = 0
    skipped = 0
    errors: list[str] = []
    for feed in feeds:
        if feed.last_fetched and timezone.now() - feed.last_fetched < REFRESH_COOLDOWN:
            skipped += 1
            continue
        try:
            c, u = parse_and_store(feed)
            total_c += c
            total_u += u
        except Exception as e:
            errors.append(str(e))
    return JsonResponse(
        {
            "ok": True,
            "created": total_c,
            "updated": total_u,
            "skipped": skipped,
            "errors": errors,
        }
    )


@login_required
@require_http_methods(["GET", "POST"])
def starred_view(request):
    stars = (
        Star.objects.filter(user=request.user)
        .select_related("item", "item__feed", "item__feed__group")
        .order_by("-starred_at")
    )
    paginator = Paginator(stars, 50)
    page_obj = paginator.get_page(int(request.GET.get("page") or 1))
    return render(request, "reader/starred.html", {"page_obj": page_obj})


@require_POST
def toggle_star(request, pk):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "login"}, status=401)
    item = get_object_or_404(Item.objects.select_related("feed__group"), pk=pk)
    if not can_view_item(request.user, item):
        raise Http404()
    star = Star.objects.filter(user=request.user, item=item).first()
    if star:
        star.delete()
        starred = False
    else:
        try:
            Star.objects.create(user=request.user, item=item)
            starred = True
        except IntegrityError:
            starred = True
    return JsonResponse({"starred": starred})


@login_required
@require_POST
def update_star_note(request, pk):
    star = get_object_or_404(Star, pk=pk, user=request.user)
    data = json.loads(request.body.decode())
    star.note = (data.get("note") or "")[:500]
    star.save(update_fields=["note"])
    return JsonResponse({"ok": True})
