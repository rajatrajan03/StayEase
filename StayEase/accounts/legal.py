"""Terms and privacy text. The web pages and the PDF downloads are both built from this."""
UPDATED = "17 December 2026"

TERMS = {
    "slug": "terms", "title": "Terms of Service", "icon": "clipboard",
    "intro": "These terms explain how StayEase works and what we expect from owners and tenants. Please read them before you list or book a room.",
    "sections": [
        ("What StayEase is", ["StayEase is an online platform where property owners list rooms and tenants send booking requests.", "StayEase does not own, inspect or manage the listed properties. Any rental agreement is between the owner and the tenant."]),
        ("Your account", ["You must give accurate information and keep your password to yourself.", "You are responsible for what is done from your account.", "We may suspend accounts used for fraud, harassment or false listings."]),
        ("For owners", ["List only rooms you have the right to rent out, with true photos, rent and availability.", "Use a tenant's contact and ID details only to manage their stay. Do not share or sell them.", "Confirm a rent payment only after you have actually received it."]),
        ("For tenants", ["Inspect the room and verify the owner before paying any money.", "Give true details in your request and your ID.", "Give at least 30 days of notice before you move out, unless you and the owner agree otherwise."]),
        ("Bookings", ["A request is not a booking until the owner approves it.", "An owner may decline a request. A tenant may withdraw a request while it is pending."]),
        ("Rent and deposits", ["Rent and deposits are paid directly between tenant and owner. StayEase does not collect, hold or transfer this money.", "Payment records and receipts on StayEase reflect what the tenant recorded and the owner confirmed."]),
        ("Disputes", ["Please try to resolve disagreements directly and in writing first.", "StayEase is not a party to the rental agreement and cannot order refunds or evictions."]),
        ("Liability", ["The service is provided as is. To the extent the law allows, StayEase is not liable for the condition of a property or for losses arising from dealings between users."]),
        ("Changes and law", ["We may update these terms and will change the date at the top when we do.", "These terms are governed by the laws of India."]),
    ],
}

PRIVACY = {
    "slug": "privacy", "title": "Privacy Policy", "icon": "shield",
    "intro": "This policy explains what StayEase collects, why it is needed, who can see it and how you can have it removed.",
    "sections": [
        ("What we collect", ["Account details: name, email, phone number and an optional photo.", "Booking details: move-in date, occupation, college or company, emergency contact.", "Identity details, only if you add them: ID type and number, date of birth and permanent address.", "Activity: requests, rent records, maintenance issues and notices."]),
        ("Why we collect it", ["To create your account, pass your booking request to the owner, keep rent records and let owners verify who is moving in."]),
        ("Who can see what", ["Before approval, an owner sees your name, occupation, college or company and your message.", "After approval, that owner also sees your phone number, emergency contact, ID details and address.", "Other tenants cannot see any of this."]),
        ("How ID numbers are protected", ["ID numbers are encrypted before they are stored.", "Your own settings page shows only the last four characters."]),
        ("Service providers", ["The site runs on Vercel and its database on Supabase. They process data for us to keep the service running. We do not sell your data."]),
        ("How long we keep it", ["We keep your data while your account is active and for as long as the law requires for rental records."]),
        ("Your choices", ["You can edit your details in Settings.", "You can ask for a copy of your data, a correction, or deletion of your account, and you can withdraw consent for storing your ID."]),
        ("Cookies", ["We use only the cookies needed to keep you signed in and to protect forms. We do not use advertising cookies."]),
        ("Contact", ["For any privacy request, write to stayease.contactteam@gmail.com."]),
    ],
}
