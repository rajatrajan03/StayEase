from django.urls import path
from . import views

urlpatterns = [
    path("", views.booking_list, name="booking_list"),
    path("update/<int:booking_id>/<str:status>/", views.update_booking_status, name="update_booking_status"),
    path("book-room/<int:room_id>/", views.book_room, name="book_room"),
    path("<int:booking_id>/", views.booking_detail, name="booking_detail"),
    path("<int:booking_id>/move-in/", views.move_in, name="move_in"),
    path("maintenance/", views.maintenance, name="maintenance"),
    path("maintenance/<int:request_id>/<str:status>/", views.maintenance_status, name="maintenance_status"),
    path("withdraw/<int:booking_id>/", views.withdraw_request, name="withdraw_request"),
]
