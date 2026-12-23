"""Famous real matches, as their scorecards say (totals, balls, the last innings' falls of wicket; the earlier innings' falls spread evenly)."""
ev = lambda r, w: [round(r * (i + 1) / (w + .5)) for i in range(w)]
o = lambda x: int(x) * 6 + round((x - int(x)) * 10)
# name, kind, section, innings [(team, runs, wickets, overs, falls or None)], winner, margin ("runs", n) / ("wickets", n) / "tie" / "draw" / "innings", stakes, what people say of it (0 to 10)
T, O, W = ("multi", "Tests", "Test"), ("one", "ODIs", "ODI"), ("t20", "T20Is", "T20I")
REAL = [
 ("Edgbaston 2005: England beat Australia by 2 runs", *T, [("Eng", 407, 10, 79.2, None), ("Aus", 308, 10, 76, None), ("Eng", 182, 10, 52.1, None), ("Aus", 279, 10, 64.3, [47, 48, 82, 107, 134, 136, 137, 175, 220, 279])], "Eng", ("runs", 2), "level", 10),
 ("Headingley 2019: Stokes, England by 1 wicket", *T, [("Aus", 179, 10, 52.1, None), ("Eng", 67, 10, 27.5, None), ("Aus", 246, 10, 75.2, None), ("Eng", 362, 9, 125.4, [15, 15, 141, 159, 245, 253, 261, 286, 286])], "Eng", ("wickets", 1), "level", 10),
 ("Headingley 1981: Botham, England by 18 runs after following on", *T, [("Aus", 401, 9, 155.2, None), ("Eng", 174, 10, 50.5, None), ("Eng", 356, 10, 87.3, None), ("Aus", 111, 10, 36.1, [13, 56, 58, 58, 65, 68, 74, 75, 110, 111])], "Eng", ("runs", 18), "level", 10),
 ("Kolkata 2001: Laxman, India by 171 runs after following on", *T, [("Aus", 445, 10, 131.5, None), ("Ind", 171, 10, 58.1, None), ("Ind", 657, 7, 178, None), ("Aus", 212, 10, 68.3, [74, 106, 116, 166, 166, 167, 173, 174, 191, 212])], "Ind", ("runs", 171), "level", 9.5),
 ("Gabba 2021: India by 3 wickets, the decider", *T, [("Aus", 369, 10, 115.2, None), ("Ind", 336, 10, 111.4, None), ("Aus", 294, 10, 75.5, None), ("Ind", 329, 7, 97, [18, 132, 167, 228, 265, 318, 325])], "Ind", ("wickets", 3), "decider", 9.5),
 ("Wellington 2023: New Zealand by 1 run after following on", *T, [("Eng", 435, 8, 87.1, None), ("NZ", 209, 10, 53.2, None), ("NZ", 483, 10, 162.3, None), ("Eng", 256, 10, 74.2, [39, 53, 59, 80, 80, 201, 202, 215, 251, 256])], "NZ", ("runs", 1), "level", 10),
 ("Barbados 1999: Lara, West Indies by 1 wicket", *T, [("Aus", 490, 10, 156.1, None), ("WI", 329, 10, 103.2, None), ("Aus", 146, 10, 50.1, None), ("WI", 311, 9, 120.1, [72, 77, 78, 105, 238, 248, 248, 302, 302])], "WI", ("wickets", 1), "", 10),
 ("Durban 2019: Kusal Perera, Sri Lanka by 1 wicket", *T, [("SA", 235, 10, 59.4, None), ("SL", 191, 10, 59.2, None), ("SA", 259, 10, 79.1, None), ("SL", 304, 9, 85.3, [42, 42, 52, 110, 110, 206, 206, 215, 226])], "SL", ("wickets", 1), "", 10),
 ("Lord's 2000: England by 2 wickets", *T, [("WI", 267, 10, 89.3, None), ("Eng", 134, 10, 48.2, None), ("WI", 54, 10, 26.4, None), ("Eng", 191, 8, 73.1, [3, 95, 119, 120, 140, 149, 160, 160])], "Eng", ("wickets", 2), "level", 9),
 ("Old Trafford 2005: Australia hold on, 9 down", *T, [("Eng", 444, 10, 113.2, None), ("Aus", 302, 10, 84.5, None), ("Eng", 280, 6, 61.5, None), ("Aus", 371, 9, 108, [25, 96, 129, 165, 182, 263, 264, 340, 354])], "", "draw", "", 9),
 ("Cardiff 2009: England hold on, 9 down", *T, [("Eng", 435, 10, 106.5, None), ("Aus", 674, 6, 181, None), ("Eng", 252, 9, 105, [13, 17, 31, 46, 70, 127, 159, 221, 233])], "", "draw", "", 8.5),
 ("Sydney 2021: India bat 131 overs to draw, 5 down", *T, [("Aus", 338, 10, 105.4, None), ("Ind", 244, 10, 100.4, None), ("Aus", 312, 6, 87, None), ("Ind", 334, 5, 131, [71, 92, 102, 250, 272])], "", "draw", "", 7.5),
 ("Lahore 2006: 1,089 runs for 8 wickets, drawn", *T, [("Pak", 679, 7, 143.3, None), ("Ind", 410, 1, 77.2, [410])], "", "draw", "", 1.5),
 ("Bengaluru 2018: India by an innings and 262", *T, [("Ind", 474, 10, 104.5, None), ("Afg", 109, 10, 27.5, None), ("Afg", 103, 10, 38.4, None)], "Ind", "innings", "", 1),
 ("World Cup final 2019: tied, super over tied", *O, [("NZ", 241, 8, 50, None), ("Eng", 241, 10, 50, [28, 59, 71, 86, 196, 203, 220, 227, 240, 241])], "Eng", "super over", "final", 10),
 ("World Cup semi-final 1999: tied", *O, [("Aus", 213, 10, 49.2, None), ("SA", 213, 10, 49.4, [48, 53, 53, 61, 145, 175, 183, 196, 198, 213])], "", "tie", "semi", 10),
 ("Johannesburg 2006: South Africa chase 435 by 1 wicket", *O, [("Aus", 434, 4, 50, None), ("SA", 438, 9, 49.5, [3, 190, 284, 299, 327, 355, 399, 423, 433])], "SA", ("wickets", 1), "decider", 10),
 ("World Cup final 2011: India by 6 wickets, 10 balls left", *O, [("SL", 274, 6, 50, None), ("Ind", 277, 4, 48.2, [0, 31, 114, 223])], "Ind", ("wickets", 6), "final", 7),
 ("World Cup final 2023: Australia by 6 wickets, 42 balls left", *O, [("Ind", 240, 10, 50, None), ("Aus", 241, 4, 43, [16, 41, 47, 239])], "Aus", ("wickets", 6), "final", 5),
 ("World Cup final 2003: Australia by 125 runs", *O, [("Aus", 359, 2, 50, None), ("Ind", 234, 10, 39.2, [4, 58, 59, 147, 187, 208, 209, 223, 226, 234])], "Aus", ("runs", 125), "final", 3),
 ("Bengaluru 2011: India and England tied on 338", *O, [("Ind", 338, 10, 49.5, None), ("Eng", 338, 8, 50, [68, 111, 281, 281, 285, 289, 307, 325])], "", "tie", "", 9.5),
 ("Port of Spain 2007: India beat Bermuda by 257 runs", *O, [("Ind", 413, 5, 50, None), ("Ber", 156, 10, 43.1, ev(156, 10))], "Ind", ("runs", 257), "", 1),
 ("World T20 final 2007: India by 5 runs", *W, [("Ind", 157, 5, 20, None), ("Pak", 152, 10, 19.3, [2, 26, 53, 65, 76, 77, 104, 138, 141, 152])], "Ind", ("runs", 5), "final", 10),
 ("World T20 final 2016: West Indies by 4 wickets, 2 balls left", *W, [("Eng", 155, 9, 20, None), ("WI", 161, 6, 19.4, [1, 5, 11, 86, 104, 107])], "WI", ("wickets", 4), "final", 10),
 ("Melbourne 2022: India beat Pakistan off the last ball", *W, [("Pak", 159, 8, 20, None), ("Ind", 160, 6, 20, [7, 10, 26, 31, 144, 158])], "Ind", ("wickets", 4), "", 9.5),
 ("T20 World Cup final 2024: India by 7 runs", *W, [("Ind", 176, 7, 20, None), ("SA", 169, 8, 20, [7, 12, 70, 106, 151, 156, 168, 168])], "Ind", ("runs", 7), "final", 9.5),
 ("T20 World Cup final 2021: Australia by 8 wickets, 7 balls left", *W, [("NZ", 172, 4, 20, None), ("Aus", 173, 2, 18.5, [15, 107])], "Aus", ("wickets", 8), "final", 5),
 ("T20 World Cup semi-final 2022: England by 10 wickets", *W, [("Ind", 168, 6, 20, None), ("Eng", 170, 0, 16, [])], "Eng", ("wickets", 10), "semi", 2),
 ("Colombo 2018 final: six off the last ball", *W, [("Ban", 166, 8, 20, None), ("Ind", 168, 6, 20, [32, 32, 83, 98, 133, 162])], "Ind", ("wickets", 4), "final", 10),
]
def innings(r): return [(t, runs, o(ov), falls if falls is not None else ev(runs, min(w, 9) if w < 10 else 10)) for t, runs, w, ov, falls in r[4]]
