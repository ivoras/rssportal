from django.urls import path

from . import views

app_name = "reader"

urlpatterns = [
    path("", views.home, name="home"),
    path("register/", views.register_view, name="register"),
    path("login/", views.login_view, name="login"),
    path("verify/", views.verify_view, name="verify"),
    path("logout/", views.logout_view, name="logout"),
    path("search/", views.search_view, name="search"),
    path("starred/", views.starred_view, name="starred"),
    path("feeds/", views.manage_feeds, name="manage_feeds"),
    path("groups/add/", views.add_group, name="add_group"),
    path("groups/<int:pk>/rename/", views.rename_group, name="rename_group"),
    path("groups/<int:pk>/delete/", views.delete_group, name="delete_group"),
    path("groups/<int:pk>/refresh/", views.refresh_group, name="refresh_group"),
    path("groups/reorder/", views.reorder_groups, name="reorder_groups"),
    path("feeds/add/", views.add_feed, name="add_feed"),
    path("feeds/<int:pk>/delete/", views.delete_feed, name="delete_feed"),
    path("feeds/<int:pk>/move/", views.move_feed, name="move_feed"),
    path("feeds/<int:pk>/refresh/", views.refresh_feed, name="refresh_feed"),
    path("feeds/reorder/", views.reorder_feeds, name="reorder_feeds"),
    path("api/item/<int:pk>/", views.item_detail_json, name="item_detail"),
    path("api/items/<int:pk>/star/", views.toggle_star, name="toggle_star"),
    path("api/stars/<int:pk>/note/", views.update_star_note, name="update_star_note"),
]
