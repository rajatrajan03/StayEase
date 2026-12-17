from django.urls import path
from . import ops, views

urlpatterns = [
    path("", views.booking_list, name="booking_list"),
    path("update/<int:booking_id>/<str:status>/", views.update_booking_status, name="update_booking_status"),
    path("book-room/<int:room_id>/", views.book_room, name="book_room"),
    path("<int:booking_id>/", views.booking_detail, name="booking_detail"),
    path("<int:booking_id>/move-in/", views.move_in, name="move_in"),
    path("maintenance/", views.maintenance, name="maintenance"),
    path("maintenance/<int:request_id>/<str:status>/", views.maintenance_status, name="maintenance_status"),
    path("rent/", ops.rent, name="rent"),
    path("rent/<int:payment_id>/receipt/", ops.receipt, name="receipt"),
    path("rent/<int:payment_id>/receipt.pdf", ops.receipt_pdf, name="receipt_pdf"),
    path("rent/<int:payment_id>/<str:status>/", ops.rent_decide, name="rent_decide"),
    path("<int:booking_id>/move-out/", ops.move_out, name="move_out"),
    path("<int:booking_id>/move-out/complete/", ops.move_out_complete, name="move_out_complete"),
    path("notices/", ops.notices, name="notices"),
    path("notices/<int:notice_id>/delete/", ops.notice_delete, name="notice_delete"),
    path("tenants/", ops.tenants, name="tenants"),
    path("reports/", ops.reports, name="reports"),
    path("identity/", ops.identity, name="identity"),
    path("payout/", ops.payout, name="payout"),
    path("withdraw/<int:booking_id>/", views.withdraw_request, name="withdraw_request"),
]
