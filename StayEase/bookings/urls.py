from django.urls import path
from . import views

urlpatterns = [
    path("", views.booking_list, name="booking_list"),
    path("update/<int:booking_id>/<str:status>/", views.update_booking_status, name="update_booking_status"),
    path("book-room/<int:room_id>/", views.book_room, name="book_room"),
    path("withdraw/<int:booking_id>/", views.withdraw_request, name="withdraw_request"),
]
