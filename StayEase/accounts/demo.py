"""Public demo accounts and sample listings. Nothing here is secret."""
from datetime import date, timedelta

from django.contrib.auth.models import User
from django.db import transaction

DEMO_PASSWORD = "StayEaseDemo@2026"
DEMO_USERS = [
    ("owner@stayease.demo", "Rohit", "Sharma", "owner"),
    ("tenant@stayease.demo", "Aman", "Verma", "tenant"),
    ("priya@stayease.demo", "Priya", "Singh", "tenant"),
]
DEMO_EMAILS = {u[0] for u in DEMO_USERS}

R = "rooms/"
SAMPLES = [
    ("Green Leaf Residency", "Lucknow", "Uttar Pradesh", "Gomti Nagar", "Bright rooms five minutes from the IT park, with home food and fast wifi.",
     [("101", 6500, 3, "aesthetic-room-decor.jpg"), ("102", 8500, 2, "Elite_Modern_Bed_Room.-20180810092521157.jpg"), ("201", 11000, 1, "Italiano_Classic_Bed_Room-20180731103528777.jpg")]),
    ("Campus Corner PG", "Phagwara", "Punjab", "Near LPU Gate 2", "A student PG with study tables, laundry and a quiet reading area.",
     [("A1", 5500, 3, "images.jpeg"), ("A2", 7000, 2, "Elite_Classic_Bed_Room-20180705133711330.jpg")]),
    ("Riverside Homes", "Jalandhar", "Punjab", "Model Town", "Calm independent rooms for working professionals, with parking.",
     [("1", 9500, 2, "Romania_Modern_Bed_Room-20180819092202913.jpg"), ("2", 12500, 1, "Malson_Modern_Bed_Room-20180819090641741.jpg")]),
    ("The Courtyard Stay", "Hardoi", "Uttar Pradesh", "Civil Lines", "Family run house with a courtyard, morning tea and clean shared kitchens.",
     [("G1", 4500, 4, "images_1.jpeg"), ("G2", 6000, 2, "Rosalie_Modern_Bedroom.-20180810110047891.jpg")]),
    ("Metro Nest", "Noida", "Uttar Pradesh", "Sector 62", "Walk to the metro. Furnished rooms with work desks and power backup.",
     [("301", 10500, 2, "View_01-20200822103638797.jpg"), ("302", 14000, 1, "Elite_Modern_Bed_Room.-20180810092521157.jpg")]),
    ("Sunset Heights", "Chandigarh", "Chandigarh", "Sector 34", "Top floor rooms with balconies and a lot of evening light.",
     [("T1", 8000, 3, "Italiano_Classic_Bed_Room-20180731103528777.jpg"), ("T2", 9800, 2, "aesthetic-room-decor.jpg")]),
]


@transaction.atomic
def seed():
    from accounts.models import Notification, UserProfile
    from bookings.models import Booking
    from properties.models import Property, Room

    users = {}
    for email, first, last, role in DEMO_USERS:
        user, created = User.objects.get_or_create(username=email, defaults={"email": email, "first_name": first, "last_name": last})
        if created:
            user.set_password(DEMO_PASSWORD)
            user.save()
        UserProfile.objects.get_or_create(user=user, defaults={"role": role})
        users[email] = user
    owner = users["owner@stayease.demo"]
    if Property.objects.filter(owner=owner).exists():
        more(owner)
        enrich(owner)
        return
    rooms = []
    for name, city, state, landmark, text, items in SAMPLES:
        prop = Property.objects.create(owner=owner, name=name, city=city, state=state, landmark=landmark,
            address=landmark, description=text, main_image=R + items[0][3], is_active=True, is_paid_listing=True)
        for number, rent, capacity, image in items:
            rooms.append(Room.objects.create(property=prop, room_number=number, rent=rent, capacity=capacity, image=R + image))
    today = date.today()
    plan = [(0, "tenant@stayease.demo", "confirmed"), (0, "priya@stayease.demo", "confirmed"), (1, "priya@stayease.demo", "pending"),
            (3, "tenant@stayease.demo", "pending"), (5, "priya@stayease.demo", "cancelled")]
    for i, email, status in plan:
        Booking.objects.create(room=rooms[i], tenant=users[email], move_in_date=today + timedelta(days=7 + i), status=status)
    Notification.objects.create(user=owner, message="Priya sent a booking request for Room 102.")
    Notification.objects.create(user=owner, message="Aman sent a booking request for Room A1.")
    Notification.objects.create(user=users["tenant@stayease.demo"], message="Your booking for Room 101 has been approved.")
    more(owner)
    enrich(owner)


MORE = [
    ("Amber Residency", "Jaipur", "Rajasthan", "Malviya Nagar"), ("Lakeside Living", "Bhopal", "Madhya Pradesh", "Arera Colony"),
    ("Orchid House", "Dehradun", "Uttarakhand", "Rajpur Road"), ("Scholars Hub", "Kota", "Rajasthan", "Talwandi"),
    ("Cyber Nest", "Gurugram", "Haryana", "Sector 45"), ("The Banyan", "Pune", "Maharashtra", "Kothrud"),
    ("Harbour View", "Mumbai", "Maharashtra", "Andheri East"), ("Silicon Stay", "Bengaluru", "Karnataka", "HSR Layout"),
    ("Charminar Homes", "Hyderabad", "Telangana", "Madhapur"), ("Marina Residency", "Chennai", "Tamil Nadu", "Adyar"),
    ("Gangotri Living", "Varanasi", "Uttar Pradesh", "Lanka"), ("Awadh Heights", "Lucknow", "Uttar Pradesh", "Indira Nagar"),
    ("Capital Comforts", "Delhi", "Delhi", "Laxmi Nagar"), ("Maple Court", "Chandigarh", "Chandigarh", "Sector 22"),
    ("Doaba Residency", "Phagwara", "Punjab", "Law Gate"), ("Palm Grove", "Indore", "Madhya Pradesh", "Vijay Nagar"),
    ("Riverfront Rooms", "Ahmedabad", "Gujarat", "Navrangpura"), ("Hillcrest Stay", "Shimla", "Himachal Pradesh", "Summer Hill"),
]
PHOTOS = ["aesthetic-room-decor.jpg", "Elite_Modern_Bed_Room.-20180810092521157.jpg", "Italiano_Classic_Bed_Room-20180731103528777.jpg", "images.jpeg",
          "Elite_Classic_Bed_Room-20180705133711330.jpg", "Romania_Modern_Bed_Room-20180819092202913.jpg", "Malson_Modern_Bed_Room-20180819090641741.jpg",
          "images_1.jpeg", "Rosalie_Modern_Bedroom.-20180810110047891.jpg", "View_01-20200822103638797.jpg"]


def more(owner):
    """Add the larger set of sample buildings. Skips any that already exist."""
    from properties.models import Property, Room

    have = set(Property.objects.filter(owner=owner).values_list("name", flat=True))
    looks = [
        ("shared", "any", True, "Wifi,Study table,Wardrobe,Laundry", "Good light through the day and plenty of storage."),
        ("shared", "boys", True, "Wifi,AC,Attached bathroom,Geyser", "Cool, quiet room with its own bathroom."),
        ("private", "any", False, "Wifi,AC,Balcony,Power backup,Parking", "A room to yourself with a small balcony."),
        ("shared", "girls", True, "Wifi,Laundry,Geyser,Study table", "Secure floor with homely food twice a day."),
        ("studio", "any", False, "Wifi,AC,Attached bathroom,Power backup,Wardrobe", "Self-contained studio for working professionals."),
    ]
    for n, (name, city, state, area) in enumerate(MORE):
        if name in have:
            continue
        prop = Property.objects.create(owner=owner, name=name, city=city, state=state, landmark=area, address=f"{area}, {city}",
            description=f"Managed rooms in {area}, {city}, with housekeeping, fast wifi and a caretaker on site.",
            main_image="rooms/" + PHOTOS[n % len(PHOTOS)], is_active=True, is_paid_listing=True)
        rooms = []
        for k in range(6 + n % 4):
            t, g, food, amenities, text = looks[(n + k) % len(looks)]
            rooms.append(Room(property=prop, room_number=str((k // 3 + 1) * 100 + k % 3 + 1),
                rent=4500 + ((n * 7 + k * 13) % 19) * 500, capacity=1 if t != "shared" else 2 + k % 3,
                room_type=t, gender=g, food_included=food, amenities=amenities, description=text,
                image="rooms/" + PHOTOS[(n + k) % len(PHOTOS)]))
        Room.objects.bulk_create(rooms)


def operations(owner):
    """Sample IDs, rent history, payout details and a notice. Safe to run again."""
    from datetime import date as d

    from accounts.crypto import encrypt
    from accounts.models import Identity, PayoutDetails
    from bookings.models import Booking, RentPayment
    from properties.models import Notice, Property

    PayoutDetails.objects.get_or_create(user=owner, defaults={"upi_id": "stayease.demo@okaxis", "account_name": "Rohit Sharma"})
    fake = {"tenant@stayease.demo": ("pan", "ABCDE1234F", "Civil Lines", "Hardoi", "Uttar Pradesh", "241001"),
            "priya@stayease.demo": ("passport", "K1234567", "Sector 17", "Chandigarh", "Chandigarh", "160017")}
    for email, (kind, number, address, city, state, pin) in fake.items():
        user = User.objects.filter(username=email).first()
        if user:
            Identity.objects.get_or_create(user=user, defaults={"date_of_birth": d(2003, 5, 14), "address": address, "city": city, "state": state,
                "pincode": pin, "id_type": kind, "id_number_encrypted": encrypt(number), "id_last4": number[-4:]})
    stays = list(Booking.objects.filter(room__property__owner=owner, status="confirmed").order_by("id")[:2])
    if stays and not RentPayment.objects.exists():
        first = d.today().replace(day=1)
        y, m = first.year, first.month
        months = []
        for _ in range(6):
            months.append(d(y, m, 1))
            y, m = (y - 1, 12) if m == 1 else (y, m - 1)
        rows = []
        for i, b in enumerate(stays):
            for k, month in enumerate(months):
                if k == 0 and i == 0:
                    continue
                rows.append(RentPayment(booking=b, month=month, amount=b.rent_amount, method="upi",
                    reference=f"4{month:%Y%m}{i}{k}88", status="submitted" if k == 0 else "confirmed"))
        RentPayment.objects.bulk_create(rows)
        b = stays[0]
        Booking.objects.filter(pk=b.pk).update(move_in_date=months[-1])
    prop = Property.objects.filter(owner=owner, name="Green Leaf Residency").first()
    if prop and not Notice.objects.filter(property__owner=owner).exists():
        Notice.objects.create(property=prop, title="Water tank cleaning on Sunday", body="Water supply will be off from 7 to 10 in the morning this Sunday. Please store what you need the night before.")


def enrich(owner):
    """Fill in room details and applications for the sample data. Safe to run again."""
    operations(owner)
    from bookings.models import Booking, BookingDetail, ServiceRequest
    from properties.models import Room

    stay = Booking.objects.filter(tenant__username="tenant@stayease.demo", status="confirmed").first()
    if stay and not ServiceRequest.objects.exists():
        ServiceRequest.objects.create(booking=stay, category="wifi", description="Wifi drops every evening between 8 and 10.", status="progress")
        ServiceRequest.objects.create(booking=stay, category="plumbing", priority="urgent", description="The bathroom tap is leaking.")

    looks = [
        ("shared", "any", True, "Wifi,Study table,Wardrobe,Laundry", "Good light through the day and a big shared wardrobe."),
        ("shared", "boys", True, "Wifi,AC,Attached bathroom,Geyser", "Cool, quiet room with its own bathroom."),
        ("private", "any", False, "Wifi,AC,Balcony,Power backup,Parking", "A room to yourself with a small balcony."),
        ("shared", "girls", True, "Wifi,Laundry,Geyser,Study table", "Close to the kitchen, homely food twice a day."),
    ]
    for i, room in enumerate(Room.objects.filter(property__owner=owner, amenities="").order_by("id")):
        t, g, food, amenities, text = looks[i % len(looks)]
        if room.capacity == 1:
            t = "private"
        room.room_type, room.gender, room.food_included, room.amenities, room.description = t, g, food, amenities, text
        room.save()

    people = {
        "tenant@stayease.demo": ("98765 01234", "student", "Lovely Professional University", "Sunita Verma", "98765 05678", "Final year CSE student. Quiet, mostly out during the day."),
        "priya@stayease.demo": ("98111 02345", "working", "Infosys, Chandigarh", "Rakesh Singh", "98111 06789", "Just joined work here and looking for a calm place close to office."),
    }
    for booking in Booking.objects.filter(tenant__username__in=people, detail__isnull=True):
        phone, job, org, ename, ephone, note = people[booking.tenant.username]
        BookingDetail.objects.create(booking=booking, phone=phone, occupation=job, organisation=org,
            stay_months=11, emergency_name=ename, emergency_phone=ephone, message=note)
