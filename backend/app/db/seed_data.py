"""Static demo content for the seed script."""

CATEGORIES = [
    # name, slug, lucide icon
    ("Plumbing", "plumbing", "Wrench"),
    ("Electrical", "electrical", "Zap"),
    ("AC and appliances", "ac-and-appliances", "AirVent"),
    ("Carpentry", "carpentry", "Hammer"),
    ("Painting", "painting", "PaintRoller"),
]

AREAS = [
    "Baneshwor",
    "Lalitpur (Patan)",
    "Bhaktapur",
    "Kirtipur",
    "Budhanilkantha",
    "Thamel",
    "Koteshwor",
    "Chabahil",
]

STREETS = {
    "Baneshwor": ["Shantinagar Marg", "Min Bhawan Road", "Old Baneshwor Chowk"],
    "Lalitpur (Patan)": ["Jhamsikhel Road", "Pulchowk Marg", "Mangal Bazaar Lane"],
    "Bhaktapur": ["Suryabinayak Road", "Dattatreya Square Lane", "Kamalbinayak Marg"],
    "Kirtipur": ["Naya Bazaar Road", "TU Gate Lane", "Panga Marg"],
    "Budhanilkantha": ["Chapali Road", "Golfutar Marg", "Narayanthan Lane"],
    "Thamel": ["Chaksibari Marg", "JP Road", "Satghumti Lane"],
    "Koteshwor": ["Jadibuti Road", "Tinkune Marg", "Kalimati Dol Lane"],
    "Chabahil": ["Gaurighat Road", "Mitrapark Marg", "Dhumbarahi Lane"],
}

SERVICES = [
    {
        "category": "plumbing",
        "name": "Kitchen sink leak repair",
        "duration": 60,
        "price": 1800,
        "description": (
            "A technician finds where your kitchen sink is leaking, whether it's the trap, the "
            "waste pipe, or the tap connections, and fixes it on the spot. Most leaks are sorted "
            "in one visit."
        ),
        "included": [
            "Finding the leak",
            "Replacing washers and seals",
            "Tightening or resealing joints",
            "Testing after repair",
        ],
    },
    {
        "category": "plumbing",
        "name": "Geyser servicing",
        "duration": 90,
        "price": 2500,
        "description": (
            "Full service for electric storage geysers up to 50 litres. We drain and descale the "
            "tank, check the heating element and thermostat, and make sure the safety valve works."
        ),
        "included": [
            "Draining and descaling the tank",
            "Heating element and thermostat check",
            "Safety valve test",
            "Leak check on inlet and outlet",
        ],
    },
    {
        "category": "plumbing",
        "name": "Bathroom tap replacement",
        "duration": 45,
        "price": 1200,
        "description": (
            "Replace a worn or dripping bathroom tap with one you've bought, or with a standard "
            "fitting the technician brings (charged separately)."
        ),
        "included": [
            "Removing the old tap",
            "Fitting the new tap with fresh seals",
            "Checking water pressure and leaks",
        ],
    },
    {
        "category": "electrical",
        "name": "Wiring safety check",
        "duration": 120,
        "price": 3000,
        "description": (
            "A licensed electrician inspects your distribution board, earthing, sockets, and "
            "visible wiring, then gives you a written list of anything unsafe."
        ),
        "included": [
            "Distribution board and MCB inspection",
            "Earthing test",
            "Socket and switch check in every room",
            "Written summary of issues found",
        ],
    },
    {
        "category": "electrical",
        "name": "Ceiling fan installation",
        "duration": 60,
        "price": 1500,
        "description": (
            "Mount and wire a new ceiling fan on an existing hook or point, including the "
            "regulator. Bring your own fan."
        ),
        "included": [
            "Checking the ceiling hook",
            "Assembling and mounting the fan",
            "Wiring the fan and regulator",
            "Balance and speed test",
        ],
    },
    {
        "category": "electrical",
        "name": "Inverter battery check",
        "duration": 45,
        "price": 1000,
        "description": (
            "Check the health of your inverter and its battery before the next load-shedding "
            "season: water level, terminals, charging, and backup time."
        ),
        "included": [
            "Battery water top-up",
            "Terminal cleaning",
            "Charging and backup test",
        ],
    },
    {
        "category": "ac-and-appliances",
        "name": "Split AC servicing",
        "duration": 90,
        "price": 2800,
        "description": (
            "Deep clean of the indoor and outdoor units of one split AC, with a gas pressure "
            "check so it cools properly through the summer."
        ),
        "included": [
            "Filter and coil cleaning",
            "Outdoor unit wash",
            "Drain pipe flush",
            "Gas pressure check",
        ],
    },
    {
        "category": "ac-and-appliances",
        "name": "Washing machine repair",
        "duration": 90,
        "price": 2200,
        "description": (
            "Diagnosis and repair for front- and top-loading washing machines that won't drain, "
            "spin, or start. Spare parts are quoted before fitting."
        ),
        "included": [
            "Fault diagnosis",
            "Drain and filter cleaning",
            "Minor repairs on the spot",
            "Quote for any spare parts",
        ],
    },
    {
        "category": "ac-and-appliances",
        "name": "Refrigerator gas refill",
        "duration": 120,
        "price": 4500,
        "description": (
            "For fridges that have stopped cooling. We find and seal the leak, then recharge the "
            "refrigerant to the right pressure."
        ),
        "included": [
            "Leak detection and sealing",
            "Refrigerant recharge",
            "Cooling test",
        ],
    },
    {
        "category": "carpentry",
        "name": "Door lock and hinge repair",
        "duration": 60,
        "price": 1400,
        "description": (
            "Fix doors that stick, sag, or won't lock. Covers one door: hinge alignment, lock "
            "repair, or fitting a new lock you provide."
        ),
        "included": [
            "Hinge tightening or replacement",
            "Lock repair or fitting",
            "Planing a sticking door",
        ],
    },
    {
        "category": "carpentry",
        "name": "Modular kitchen cabinet fix",
        "duration": 120,
        "price": 3200,
        "description": (
            "Repair loose shutters, broken channels, and sagging shelves in modular kitchen "
            "cabinets. Hardware is charged separately."
        ),
        "included": [
            "Shutter alignment",
            "Drawer channel repair",
            "Shelf support fixing",
        ],
    },
    {
        "category": "painting",
        "name": "Single room repaint",
        "duration": 480,
        "price": 12000,
        "description": (
            "Two coats of interior emulsion for one room up to 12 by 12 feet, including minor "
            "crack filling and furniture covering. Paint is charged separately."
        ),
        "included": [
            "Furniture and floor covering",
            "Crack filling and sanding",
            "Primer and two coats of paint",
            "Clean-up after the job",
        ],
    },
]

TECHNICIANS = [
    # full name, phone, skill category slugs
    ("Ram Bahadur Tamang", "9841000101", ["plumbing"]),
    ("Suresh Shrestha", "9841000102", ["plumbing", "carpentry"]),
    ("Prakash Bhandari", "9841000103", ["plumbing", "electrical"]),
    ("Dipak Gurung", "9841000104", ["electrical"]),
    ("Nabin Rai", "9841000105", ["electrical", "ac-and-appliances"]),
    ("Kiran Magar", "9841000106", ["ac-and-appliances"]),
    ("Sanjay Lama", "9841000107", ["carpentry"]),
    ("Hari Prasad Adhikari", "9841000108", ["painting"]),
    ("Bimal Khadka", "9841000109", ["painting", "carpentry"]),
]

ADMIN = {
    "email": "admin@kaam.np",
    "full_name": "Ops Desk",
    "phone": "015550142",
    "password": "Admin@1234",
}

CUSTOMERS = [
    {"email": "aarati@example.com", "full_name": "Aarati Shrestha", "phone": "9801234567"},
    {"email": "bikash@example.com", "full_name": "Bikash Thapa", "phone": "9812345678"},
    {"email": "sujata@example.com", "full_name": "Sujata Maharjan", "phone": None},
    {"email": "rohan@example.com", "full_name": "Rohan Karki", "phone": "9845678901"},
]
CUSTOMER_PASSWORD = "Customer@1234"

NOTES = [
    "The leak is under the sink, gate code 4412",
    "Please call when you reach the main road",
    "Parking available inside the compound",
    "Dog in the house, he's friendly",
    "Third floor, no lift",
    "Ring the second bell",
]
