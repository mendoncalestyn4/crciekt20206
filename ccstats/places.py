"""Where every side plays at home, for the map on the team page (round 9, N15). The scorecards don't name the ground, so a
home match is put at the home side's main town; national sides at their country. Latitude, longitude, town."""

from __future__ import annotations

COUNTRIES = {
    "Afghanistan": (34.0, 66.0), "Australia": (-25.0, 134.0), "Bangladesh": (23.8, 90.3), "Bermuda": (32.3, -64.8), "Canada": (56.0, -106.0),
    "England": (52.6, -1.4), "Hong Kong": (22.3, 114.2), "India": (22.0, 79.0), "Ireland": (53.2, -7.9), "Kenya": (0.3, 37.9), "Namibia": (-22.0, 17.0),
    "Nepal": (28.2, 84.0), "Netherlands": (52.2, 5.4), "New Zealand": (-41.8, 172.6), "Oman": (21.0, 57.0), "Pakistan": (29.8, 69.4),
    "Papua New Guinea": (-6.5, 144.5), "Scotland": (56.9, -4.2), "South Africa": (-30.0, 25.0), "Sri Lanka": (7.6, 80.7), "UAE": (24.0, 54.2),
    "USA": (39.5, -98.5), "Uganda": (1.3, 32.4), "Wales": (52.3, -3.7), "West Indies": (13.8, -61.2), "Zimbabwe": (-19.0, 29.8)}

_AT = {
    # Australia
    "Adelaide": (-34.92, 138.60), "Brisbane": (-27.49, 153.04), "Hobart": (-42.88, 147.37), "Melbourne": (-37.82, 144.98), "Perth": (-31.95, 115.89),
    "Sydney": (-33.89, 151.22), "Canberra": (-35.32, 149.13),
    # England and Wales
    "Birmingham": (52.46, -1.90), "Bristol": (51.48, -2.58), "Canterbury": (51.27, 1.08), "Cardiff": (51.49, -3.19), "Chelmsford": (51.73, 0.48),
    "Chester-le-Street": (54.85, -1.56), "Derby": (52.93, -1.47), "Hove": (50.83, -0.16), "Leeds": (53.82, -1.58), "Leicester": (52.61, -1.14),
    "London (Lord's)": (51.53, -0.17), "London (the Oval)": (51.48, -0.11), "Manchester": (53.46, -2.29), "Northampton": (52.24, -0.88),
    "Nottingham": (52.94, -1.13), "Southampton": (50.92, -1.32), "Taunton": (51.02, -3.10), "Worcester": (52.19, -2.23),
    # India
    "Agartala": (23.83, 91.29), "Ahmedabad": (23.09, 72.60), "Aizawl": (23.73, 92.72), "Bengaluru": (12.98, 77.60), "Chandigarh": (30.74, 76.78),
    "Chennai": (13.06, 80.28), "Cuttack": (20.48, 85.87), "Dehradun": (30.35, 78.10), "Delhi": (28.64, 77.24), "Dharamsala": (32.20, 76.33),
    "Dimapur": (25.81, 93.78), "Gangtok": (27.33, 88.61), "Guwahati": (26.14, 91.74), "Hyderabad": (17.41, 78.55), "Imphal": (24.82, 93.94),
    "Indore": (22.72, 75.88), "Itanagar": (27.10, 93.62), "Jaipur": (26.89, 75.80), "Kanpur": (26.48, 80.35), "Kolkata": (22.56, 88.34),
    "Lucknow": (26.81, 81.02), "Mohali": (30.69, 76.74), "Mumbai": (18.94, 72.83), "Nagpur": (21.01, 79.04), "Patna": (25.60, 85.14),
    "Porvorim": (15.53, 73.82), "Puducherry": (11.94, 79.81), "Pune": (18.67, 73.71), "Raipur": (21.20, 81.75), "Rajkot": (22.36, 70.71),
    "Ranchi": (23.31, 85.27), "Rohtak": (28.81, 76.39), "Shillong": (25.57, 91.88), "Srinagar": (34.07, 74.82), "Thiruvananthapuram": (8.57, 76.88),
    "Vadodara": (22.31, 73.18), "Visakhapatnam": (17.80, 83.35),
    # Ireland
    "Belfast": (54.60, -5.86), "Bready": (54.92, -7.40), "Cork": (51.87, -8.50), "Dublin": (53.42, -6.17),
    # New Zealand
    "Auckland": (-36.87, 174.77), "Christchurch": (-43.53, 172.62), "Dunedin": (-45.87, 170.53), "Hamilton": (-37.79, 175.28), "Napier": (-39.50, 176.91),
    "Wellington": (-41.30, 174.78),
    # Pakistan
    "Abbottabad": (34.15, 73.22), "Bahawalpur": (29.39, 71.68), "Faisalabad": (31.42, 73.09), "Hyderabad (Sindh)": (25.40, 68.37), "Islamabad": (33.70, 73.05),
    "Jamrud": (34.00, 71.38), "Karachi": (24.90, 67.08), "Lahore": (31.51, 74.33), "Larkana": (27.56, 68.21), "Mirpur": (33.15, 73.75), "Multan": (30.17, 71.52),
    "Peshawar": (34.01, 71.58), "Quetta": (30.20, 67.01), "Rawalpindi": (33.65, 73.08), "Sialkot": (32.50, 74.53),
    # South Africa
    "Benoni": (-26.19, 28.32), "Bloemfontein": (-29.12, 26.21), "Cape Town": (-33.97, 18.47), "Centurion": (-25.86, 28.20), "Durban": (-29.85, 31.03),
    "East London": (-33.00, 27.91), "Gqeberha": (-33.97, 25.61), "Johannesburg": (-26.13, 28.06), "Kimberley": (-28.74, 24.76), "Mbombela": (-25.47, 30.97),
    "Oudtshoorn": (-33.59, 22.20), "Paarl": (-33.73, 18.97), "Pietermaritzburg": (-29.60, 30.38), "Polokwane": (-23.90, 29.45), "Potchefstroom": (-26.71, 27.10),
    # West Indies
    "Antigua": (17.10, -61.78), "Barbados": (13.10, -59.62), "Guyana": (6.74, -58.17), "Jamaica": (17.98, -76.78), "St Kitts": (17.30, -62.72),
    "St Lucia": (14.08, -60.93), "Trinidad": (10.53, -61.41),
    # Zimbabwe
    "Bulawayo": (-20.17, 28.60), "Harare": (-17.81, 31.05), "Kwekwe": (-18.93, 29.81), "Masvingo": (-20.07, 30.83), "Mutare": (-18.97, 32.67),
    # Bangladesh, Sri Lanka, Afghanistan
    "Barishal": (22.70, 90.37), "Chattogram": (22.36, 91.77), "Cumilla": (23.46, 91.18), "Dhaka": (23.81, 90.36), "Khulna": (22.82, 89.55), "Mymensingh": (24.75, 90.40),
    "Rajshahi": (24.37, 88.61), "Rangpur": (25.74, 89.25), "Sylhet": (24.94, 91.87), "Colombo": (6.94, 79.87), "Dambulla": (7.86, 80.63), "Galle": (6.03, 80.22),
    "Jaffna": (9.67, 80.01), "Kandy": (7.28, 80.72)}

TOWNS = {
    "Adelaide Strikers": "Adelaide", "South Australia": "Adelaide", "Brisbane Heat": "Brisbane", "Queensland": "Brisbane", "Hobart Hurricanes": "Hobart", "Tasmania": "Hobart",
    "Melbourne Renegades": "Melbourne", "Melbourne Stars": "Melbourne", "Victoria": "Melbourne", "Perth Scorchers": "Perth", "Western Australia": "Perth",
    "Sydney Sixers": "Sydney", "Sydney Thunder": "Sydney", "New South Wales": "Sydney", "Prime Minister's XI": "Canberra",
    "Birmingham Phoenix": "Birmingham", "Warwickshire": "Birmingham", "London Spirit": "London (Lord's)", "Middlesex": "London (Lord's)", "MI London": "London (the Oval)",
    "Oval Invincibles": "London (the Oval)", "Surrey": "London (the Oval)", "Manchester Super Giants": "Manchester", "Manchester Originals": "Manchester", "Lancashire": "Manchester",
    "Southern Brave": "Southampton", "Hampshire": "Southampton", "SunRisers Leeds": "Leeds", "Northern Superchargers": "Leeds", "Yorkshire": "Leeds", "Trent Rockets": "Nottingham",
    "Nottinghamshire": "Nottingham", "Welsh Fire": "Cardiff", "Glamorgan": "Cardiff", "Derbyshire": "Derby", "Durham": "Chester-le-Street", "Essex": "Chelmsford",
    "Gloucestershire": "Bristol", "Kent": "Canterbury", "Leicestershire": "Leicester", "Northamptonshire": "Northampton", "Somerset": "Taunton", "Sussex": "Hove",
    "Worcestershire": "Worcester",
    "Chennai Super Kings": "Chennai", "Tamil Nadu": "Chennai", "Delhi Capitals": "Delhi", "Delhi": "Delhi", "Railways": "Delhi", "Services": "Delhi", "Gujarat Titans": "Ahmedabad",
    "Gujarat": "Ahmedabad", "Kolkata Knight Riders": "Kolkata", "Bengal": "Kolkata", "Lucknow Super Giants": "Lucknow", "Mumbai Indians": "Mumbai", "Mumbai": "Mumbai",
    "Punjab Kings": "Mohali", "Punjab": "Mohali", "Rajasthan Royals": "Jaipur", "Rajasthan": "Jaipur", "Royal Challengers Bengaluru": "Bengaluru", "Royal Challengers Bangalore": "Bengaluru",
    "Karnataka": "Bengaluru", "Sunrisers Hyderabad": "Hyderabad", "Hyderabad": "Hyderabad", "Andhra": "Visakhapatnam", "Arunachal Pradesh": "Itanagar", "Assam": "Guwahati",
    "Baroda": "Vadodara", "Bihar": "Patna", "Chandigarh": "Chandigarh", "Chhattisgarh": "Raipur", "Goa": "Porvorim", "Haryana": "Rohtak", "Himachal Pradesh": "Dharamsala",
    "Jammu and Kashmir": "Srinagar", "Jharkhand": "Ranchi", "Kerala": "Thiruvananthapuram", "Madhya Pradesh": "Indore", "Maharashtra": "Pune", "Manipur": "Imphal", "Meghalaya": "Shillong",
    "Mizoram": "Aizawl", "Nagaland": "Dimapur", "Odisha": "Cuttack", "Puducherry": "Puducherry", "Saurashtra": "Rajkot", "Sikkim": "Gangtok", "Tripura": "Agartala",
    "Uttar Pradesh": "Kanpur", "Uttarakhand": "Dehradun", "Vidarbha": "Nagpur",
    "Leinster Lightning": "Dublin", "Munster Reds": "Cork", "North West Warriors": "Bready", "Northern Knights": "Belfast",
    "Auckland Aces": "Auckland", "Canterbury Kings": "Christchurch", "Central Stags": "Napier", "Northern Brave": "Hamilton", "Otago Volts": "Dunedin", "Wellington Firebirds": "Wellington",
    "Hyderabad Kingsmen": "Hyderabad (Sindh)", "Islamabad United": "Islamabad", "Karachi Kings": "Karachi", "Lahore Qalandars": "Lahore", "Multan Sultans": "Multan",
    "Peshawar Zalmi": "Peshawar", "Quetta Gladiators": "Quetta", "Rawalpindiz": "Rawalpindi", "Abbottabad Region": "Abbottabad", "Bahawalpur Region": "Bahawalpur",
    "FATA Region": "Jamrud", "Faisalabad Region": "Faisalabad", "Hyderabad Region": "Hyderabad (Sindh)", "Islamabad Region": "Islamabad", "Karachi Region Blues": "Karachi",
    "Karachi Region Whites": "Karachi", "Lahore Region Blues": "Lahore", "Lahore Region Whites": "Lahore", "Larkana Region": "Larkana", "Azad Jammu and Kashmir Region": "Mirpur",
    "Multan Region": "Multan", "Peshawar Region": "Peshawar", "Quetta Region": "Quetta", "Rawalpindi Region": "Rawalpindi", "Sialkot Region": "Sialkot",
    "Durban's Super Giants": "Durban", "Dolphins": "Durban", "Joburg Super Kings": "Johannesburg", "Lions": "Johannesburg", "MI Cape Town": "Cape Town", "Western Province": "Cape Town",
    "Paarl Royals": "Paarl", "Boland": "Paarl", "Pretoria Capitals": "Centurion", "Titans": "Centurion", "SA Under-19s": "Centurion", "Sunrisers Eastern Cape": "Gqeberha", "Warriors": "Gqeberha",
    "Border": "East London", "Eastern Cape Iinyathi": "East London", "Eastern Storm": "Benoni", "Garden Route Badgers": "Oudtshoorn", "Knights": "Bloemfontein",
    "Limpopo Impalas": "Polokwane", "Mpumalanga Rhinos": "Mbombela", "North West Dragons": "Potchefstroom", "Northern Cape Heat": "Kimberley", "Tuskers": "Pietermaritzburg",
    "Antigua and Barbuda Falcons": "Antigua", "Barbados Royals": "Barbados", "Barbados Pride": "Barbados", "Guyana Amazon Warriors": "Guyana", "Guyana Harpy Eagles": "Guyana",
    "Jamaica Kingsmen": "Jamaica", "Jamaica Tallawahs": "Jamaica", "Jamaica Scorpions": "Jamaica", "Leeward Islands Hurricanes": "Antigua", "Saint Lucia Kings": "St Lucia",
    "Windward Islands Volcanoes": "St Lucia", "St Kitts and Nevis Patriots": "St Kitts", "Trinbago Knight Riders": "Trinidad", "Trinidad and Tobago Red Force": "Trinidad",
    "Mashonaland Eagles": "Harare", "Matabeleland Tuskers": "Bulawayo", "Mid West Rhinos": "Kwekwe", "Mountaineers": "Mutare", "Southern Rocks": "Masvingo",
    "Barishal Division": "Barishal", "Fortune Barishal": "Barishal", "Chattogram Division": "Chattogram", "Chattogram Challengers": "Chattogram", "Cumilla Victorians": "Cumilla",
    "Dhaka Division": "Dhaka", "Dhaka Metropolis": "Dhaka", "Khulna Division": "Khulna", "Khulna Tigers": "Khulna", "Mymensingh Division": "Mymensingh", "Rajshahi Division": "Rajshahi",
    "Rangpur Division": "Rangpur", "Rangpur Riders": "Rangpur", "Sylhet Division": "Sylhet", "Sylhet Strikers": "Sylhet", "Colombo Strikers": "Colombo", "Dambulla Sixers": "Dambulla",
    "Galle Marvels": "Galle", "Jaffna Kings": "Jaffna", "Kandy Falcons": "Kandy"}


def town_of(team: str) -> tuple[str, float, float] | None:
    """(town, latitude, longitude) of a league or domestic side's home, or None when it isn't known."""
    t = TOWNS.get(team)
    return (t, *_AT[t]) if t else None
