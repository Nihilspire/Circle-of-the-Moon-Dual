"""A room's name for people: its area and number."""
AREAS = ['Sealed Room', 'Catacomb', 'Abyss Stairway', 'Audience Room', 'Triumph Hallway', 'Machine Tower', 'Eternal Corridor', 'Chapel Tower', 'Underground Warehouse', 'Underground Gallery', 'Underground Waterway', 'Outer Wall', 'Observation Tower', 'Ceremonial Room', 'Battle Arena']
def area(a): return AREAS[a] if 0 <= a < len(AREAS) else 'no area'
def name(q, a): return '%s %d' % (area(a), q)
