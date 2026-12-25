"""Canonical policy text used for the web pages and PDF downloads."""

UPDATED = "23 December 2026"
CONTACT = "stayease.contactteam@gmail.com"

TERMS = {
    "slug": "terms",
    "title": "Terms of Service",
    "pdf_route": "download_terms_pdf",
    "intro": (
        "These terms apply when you use StayEase to find a room, manage a stay, "
        "or list a property. They explain the responsibilities of StayEase, property owners and tenants."
    ),
    "sections": [
        ("The role of StayEase", [
            "StayEase provides the platform for property listings, booking requests and records related to a stay. Property owners supply listing information and decide whether to approve booking requests.",
            "StayEase does not own, inspect or manage listed properties. The owner and tenant make their rental agreement directly and are responsible for its terms, including access to the room, rent, deposits and house rules.",
        ]),
        ("Accounts and eligibility", [
            "Use the service only if you can legally enter into an agreement. Give accurate information when you register and keep your contact details up to date. Keep your password and verification codes private and contact us if you suspect someone else is using your account.",
            "If you act on behalf of a property owner or another person, you must have their permission and the authority to make commitments on their behalf.",
        ]),
        ("Listing and managing a property", [
            "List only properties you are entitled to offer. Use current photos and describe the room, sharing arrangements, rent, amenities and availability accurately. Tell prospective tenants about deposits, additional charges, restrictions and house rules before they agree to move in.",
            "Owners are responsible for the accommodation, required permissions and applicable rental, safety and other legal requirements. Review incoming requests and keep listings up to date when a room or its terms change.",
            "You may upload only content you own or have permission to use. You allow StayEase to store, display and resize your listing materials as needed to publish and operate the listing.",
        ]),
        ("Requests, approval and move-in", [
            "A booking request is pending until the owner approves it. An owner can decline a request, and a tenant can withdraw it while it is pending. Approval records the booking on StayEase. The owner and tenant should confirm the agreed terms and move-in arrangements directly.",
            "Before paying, verify the owner and the property, inspect the room where possible and get details about the rent, deposit and refund terms in writing. Provide accurate booking details and share only the information needed to arrange your stay.",
        ]),
        ("Rent, deposits and receipts", [
            "Tenants pay rent and deposits directly to the owner using their agreed method. StayEase does not collect, hold or transfer those payments. Check the recipient and amount before paying, and keep your payment confirmation.",
            "A rent entry on StayEase records the payment details submitted by the tenant. Owners should confirm a payment only after receiving it. A receipt reflects the confirmed record and does not represent a transfer made by StayEase. Deposit deductions and refunds are handled between the parties under their agreement and applicable law.",
        ]),
        ("Maintenance and moving out", [
            "Tenants can record maintenance issues through the booking dashboard. The owner is responsible for following up and for handling repairs under the rental agreement and applicable law.",
            "The move-out form requires at least 30 days of notice. If you and the owner agree to a different arrangement, document it directly. Agree on the handover, outstanding rent and any deposit refund with the owner.",
        ]),
        ("Acceptable use and personal information", [
            "Do not post misleading listings, impersonate another person, harass users, seek access to accounts or records you are not authorised to use, or use StayEase to facilitate unlawful activity.",
            "If you receive another person's contact or identity information through a booking, use it only to arrange or manage the stay or to meet legal obligations. Do not sell that information or use it for marketing. The Privacy Policy describes how StayEase handles information on the platform.",
        ]),
        ("Enforcement and disputes", [
            "StayEase may restrict accounts or remove listings if there is a reasonable basis to suspect fraud, abuse, serious safety concerns or a breach of these terms.",
            "Raise rental, refund or property issues with the other party in writing. You can report false listings, account misuse or platform problems to StayEase. StayEase does not decide rental disputes or order refunds, deposit deductions or evictions.",
        ]),
        ("Service responsibility and applicable law", [
            "StayEase aims to keep the service available and accurate, but interruptions and listing errors can occur. To the extent permitted by law, StayEase is not responsible for the condition of listed properties or losses arising from agreements and conduct between owners and tenants.",
            "Indian law governs these terms. Nothing in these terms limits rights or remedies that cannot be waived under applicable law.",
        ]),
        ("Updates and contact", [
            "When we revise these terms, we will publish the new version here and update the date at the top of the page.",
            f"Questions about these terms or reports about the service can be sent to {CONTACT}.",
        ]),
    ],
}

PRIVACY = {
    "slug": "privacy",
    "title": "Privacy Policy",
    "pdf_route": "download_privacy_pdf",
    "intro": (
        "This policy explains what information StayEase uses when you create an account, "
        "list a property or arrange a stay, when that information is shared, and how to make a privacy request."
    ),
    "sections": [
        ("Account and profile information", [
            "When you register or update your profile, we collect information such as your name, email address, role, phone number and any profile photo you submit. If you sign in with Google or GitHub, we receive the account information that provider makes available for sign-in, such as your name and email address.",
            "We use account information to recognise you, sign you in, send account messages, help you regain access and protect against unauthorised use. Where SMS verification is available and you request it, we use your mobile number to send and check a verification code.",
        ]),
        ("Listings, booking and stay records", [
            "Owners supply property addresses, room details, prices, amenities, availability and photos. Public listings display the information needed to describe the property and its rooms. Owners can also add an account name and UPI ID so tenants can identify the payment recipient.",
            "When you send a booking request, we record your planned move-in date and length of stay, occupation, college or employer, phone number, emergency contact and any message you provide. Provide an emergency contact only if they have agreed to their details being used for that purpose.",
            "Once a stay is arranged, we may record arrival details, food preferences, maintenance requests, move-out information, in-app notices and rent records. A rent record can include the amount, payment method, a reference and the owner's decision. Rent and deposit payments are made outside StayEase.",
        ]),
        ("Identity and move-in information", [
            "If you add identity information, we collect your date of birth, residential address, ID type and ID number. We use this information to support the move-in process and allow the confirmed property's owner to verify the tenant's details.",
            "StayEase encrypts ID numbers before storing them. Your settings display a masked number. The owner of a confirmed booking may see the full number and related identity details where those details are provided. Avoid putting identity numbers, passwords or bank credentials in messages or maintenance descriptions.",
        ]),
        ("What owners and tenants can see", [
            "While the request is pending, its owner can see the tenant's name, occupation, college or employer, planned stay and any booking message. Once the owner confirms the booking, the owner can also see the tenant's phone number and emergency contact, and any identity or move-in details made available for the stay.",
            "Users outside the booking do not have access to its private details through the booking area. When a tenant views payment instructions for an eligible booking, they can see the UPI details the owner supplied for that purpose.",
        ]),
        ("Service providers and other disclosures", [
            "We use Vercel for hosting and Supabase for the database. When you choose a sign-in provider or request an email or SMS feature, the relevant provider processes the information needed for that service. For example, where SMS verification is enabled, Twilio processes the phone number used to deliver and verify the code.",
            "We may disclose information when required by law or a valid legal process. We do not sell personal information.",
        ]),
        ("Cookies and security", [
            "StayEase uses cookies to keep you signed in, remember your session and protect forms from unauthorised requests. Blocking these cookies can affect sign-in and other account features. A third-party sign-in service may apply its own cookie policy when you use it.",
            "We use account controls and access restrictions to protect private records and may retain records of failed logins to detect repeated attempts. Contact us if you suspect someone has accessed your account or booking information without permission.",
        ]),
        ("Retention and your choices", [
            "We keep information needed to operate your account and manage bookings and related records. We may retain certain information after account closure where necessary for outstanding bookings, disputes, security or legal recordkeeping requirements.",
            "Use Settings to update the details available there. You can contact us to request access to your information, ask for a correction or deletion, or withdraw consent where processing relies on it. We may need to confirm your identity before acting on your request. Some records may need to be retained where the law permits or requires it.",
        ]),
        ("Privacy requests and updates", [
            f"For privacy questions, requests or complaints, email {CONTACT}. Include enough information to identify your account and explain your request. Do not include an ID number in your email.",
            "We will post updates to this policy on this page and change the date at the top.",
        ]),
    ],
}
