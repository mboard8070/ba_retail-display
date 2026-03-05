"""
Retailer display preset data.
Mirrors the UE DataTable rows from FRetailerDisplayPreset.
"""

# Each preset: (retailer, category, display_name, width_in, depth_in, height_in, max_weight_lbs, shoppable_sides, notes)
RETAILER_PRESETS = [
    # Walmart
    ("Walmart", "FullPallet", "Walmart Full Pallet", 48.0, 40.0, 48.0, 2500.0, 4, "Standard GMA pallet footprint"),
    ("Walmart", "HalfPallet", "Walmart Half Pallet", 48.0, 20.0, 48.0, 1250.0, 3, "Half-depth pallet"),
    ("Walmart", "QuarterPallet", "Walmart Quarter Pallet", 24.0, 20.0, 48.0, 625.0, 2, "Quarter pallet display"),
    ("Walmart", "Endcap", "Walmart Endcap", 48.0, 20.0, 60.0, 0.0, 1, "Gondola endcap with header"),
    ("Walmart", "PDQTray", "Walmart PDQ Tray", 16.0, 12.0, 7.0, 0.0, 1, "Shelf-ready PDQ tray"),
    ("Walmart", "Sidekick", "Walmart Sidekick", 14.0, 8.0, 36.0, 0.0, 1, "Sidekick/power wing"),
    ("Walmart", "DumpBin", "Walmart Dump Bin", 36.0, 36.0, 36.0, 0.0, 4, "Freestanding dump bin"),
    ("Walmart", "Gondola", "Walmart Gondola Section", 48.0, 24.0, 72.0, 0.0, 1, "Standard gondola section"),

    # Costco
    ("Costco", "FullPallet", "Costco Full Pallet", 48.0, 40.0, 60.0, 2500.0, 4, "Standard pallet, taller max height"),
    ("Costco", "HalfPallet", "Costco Half Pallet", 48.0, 20.0, 60.0, 1250.0, 3, "Half pallet"),

    # Target
    ("Target", "FullPallet", "Target Full Pallet", 48.0, 40.0, 48.0, 2500.0, 4, "Standard pallet"),
    ("Target", "Endcap", "Target Endcap", 48.0, 18.0, 54.0, 0.0, 1, "Target endcap"),
    ("Target", "PDQTray", "Target PDQ Tray", 14.0, 10.0, 6.0, 0.0, 1, "Shelf PDQ"),
    ("Target", "Sidekick", "Target Sidekick", 12.0, 7.0, 36.0, 0.0, 1, "Side panel display"),

    # Sam's Club
    ("SamsClub", "FullPallet", "Sam's Club Full Pallet", 48.0, 40.0, 60.0, 2500.0, 4, "Standard pallet"),

    # Home Depot
    ("HomeDepot", "FullPallet", "Home Depot Full Pallet", 48.0, 40.0, 48.0, 2500.0, 4, "Standard pallet"),
    ("HomeDepot", "Endcap", "Home Depot Endcap", 48.0, 24.0, 72.0, 0.0, 1, "Endcap display"),

    # Lowe's
    ("Lowes", "FullPallet", "Lowe's Full Pallet", 48.0, 40.0, 48.0, 2500.0, 4, "Standard pallet"),

    # Macy's
    ("Macys", "DisplayTable", "Macy's Display Table", 48.0, 30.0, 30.0, 0.0, 4, "Freestanding table display"),
    ("Macys", "Fixture4Way", "Macy's 4-Way Fixture", 36.0, 36.0, 54.0, 0.0, 4, "4-way fixture"),

    # Nordstrom
    ("Nordstrom", "DisplayTable", "Nordstrom Display Table", 48.0, 24.0, 36.0, 0.0, 4, "Display table"),
]

RETAILERS = [
    "Walmart", "Costco", "Target", "SamsClub",
    "Macys", "Nordstrom", "HomeDepot", "Lowes", "Custom",
]

CATEGORIES = [
    "FullPallet", "HalfPallet", "QuarterPallet", "Endcap",
    "PDQTray", "Sidekick", "DumpBin", "DisplayTable",
    "Fixture4Way", "Gondola", "Sidestack", "CutCase", "Custom",
]


def get_preset(retailer, category):
    """Find a preset matching retailer + category. Returns dict or None."""
    for p in RETAILER_PRESETS:
        if p[0] == retailer and p[1] == category:
            return {
                "retailer": p[0],
                "category": p[1],
                "display_name": p[2],
                "width": p[3],
                "depth": p[4],
                "height": p[5],
                "max_weight_lbs": p[6],
                "shoppable_sides": p[7],
                "notes": p[8],
            }
    return None


def get_presets_for_retailer(retailer):
    """Get all presets for a given retailer."""
    return [
        get_preset(p[0], p[1])
        for p in RETAILER_PRESETS
        if p[0] == retailer
    ]
