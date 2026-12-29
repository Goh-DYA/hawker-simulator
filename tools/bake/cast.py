"""Who eats, cooks and cleans at the hawker centre.

Looks are picked at run time from the guest's ID alone, never from the persona, so a health goal or
habit is never tied to how someone looks.
"""

from __future__ import annotations

from humans import Look

CHINESE = (1.0, 0.0, 0.0)
MALAY = (0.85, 0.15, 0.0)
INDIAN = (0.25, 0.3, 0.45)
EURASIAN = (0.45, 0.0, 0.55)

TAN = ("#efcaa2", 1.02)
BROWN = ("#edc9a8", 1.75)
DEEP = ("#e8c3a0", 1.4)

BLACK = "#221a16"
SOFT_BLACK = "#2c211b"
BROWN_HAIR = "#5b3c28"
GREY = "#a9a9ab"
WHITE = "#d8d8d8"

FLATS = ("toigo_flats", "#3a2c26")
BALLET = ("toigo_ballet_flats", None)
DARK_SHOES = ("shoes01", "#2f2b2a")
SNEAKERS = ("shoes06", "#bdb8ad")
RUNNERS = ("shoes05", "#6d7680")
LOAFERS = ("shoes03", "#4a3426")

GUESTS: tuple[Look, ...] = (
    Look("wei", 1, 0.5, CHINESE, "young_asian_male", "short02", BLACK, (("male_casualsuit06", "#e9e4d8/#2f3338"), SNEAKERS), 0.45, 0.55),
    Look("hui", 0, 0.5, CHINESE, "young_asian_female", "long01", SOFT_BLACK, (("female_casualsuit01", "#f1d7d2/#3c4a63"), SNEAKERS), 0.4, 0.5),
    Look("nurul", 0, 0.5, MALAY, "young_asian_female", None, BLACK, (("toigo_fisherman_sweater", "#7d9aa6"), ("toigo_long_full_skirt", "#8aa3ad"), FLATS), 0.48, 0.45, skin_tone=TAN, extras=(("headscarf", "#d3a2a4"),)),
    Look("ravi", 1, 0.55, INDIAN, "young_african_male", "short01", BLACK, (("male_casualsuit04", "#eae6dc:check:#4a6a93/#8a7d62"), LOAFERS), 0.5, 0.48, skin_tone=BROWN, extras=(("glasses", "#1a1a1a"),)),
    Look("ahseng", 1, 1.0, CHINESE, "old_asian_male", "short04", WHITE, (("male_casualsuit04", "#e4d8bb:print:#3a6d5c/#5b5a55"), LOAFERS), 0.52, 0.35, extras=(("glasses", "#7a5a30"),)),
    Look("meiling", 0, 0.95, CHINESE, "old_asian_female", "bob01", GREY, (("female_casualsuit01", "#94506a:print:#ecd3c0/#2e2c30"), FLATS), 0.6, 0.3),
    Look("priya", 0, 0.58, INDIAN, "young_african_female", "braid01", BLACK, (("toigo_shift_dress", "#cf6a35"), FLATS), 0.52, 0.45, skin_tone=BROWN, extras=(("tote", "#e9e0c9"),)),
    Look("daniel", 1, 0.5, EURASIAN, "young_caucasian_male", "short03", BROWN_HAIR, (("namuhekam_male_polo_shirt", "#3f7d6b"),), 0.45, 0.48, extras=(("bermudas", "#a3936f"), ("slippers", "#2f4f73"),)),
    Look("jun", 1, 0.42, CHINESE, "young_asian_male", "short03", BLACK, (("male_casualsuit04", "#46505c"), RUNNERS), 0.4, 0.5, extras=(("backpack", "#c0562f"),)),
    Look("siti", 0, 0.75, MALAY, "middleage_asian_female", None, BLACK, (("toigo_fisherman_sweater", "#8c5a7b"), ("toigo_long_full_skirt", "#9a6a8a"), FLATS), 0.62, 0.38, skin_tone=TAN, extras=(("headscarf", "#e7dccb"),)),
    Look("kumar", 1, 0.78, INDIAN, "middleage_african_male", "short04", "#4a4543", (("male_casualsuit01", None), LOAFERS), 0.68, 0.5, skin_tone=BROWN),
    Look("xin", 0, 0.5, CHINESE, "young_asian_female", "toigo_blunt_bob_with_bangs", BLACK, (("toigo_basic_tucked_t-shirt", "#ece8df"), ("toigo_wool_pants", "#7a7f68"), SNEAKERS), 0.42, 0.42, extras=(("tote", "#2f4d3f"),)),
    Look("boonlay", 1, 0.85, CHINESE, "middleage_asian_male", "short01", GREY, (("namuhekam_male_polo_shirt", "#b8482f"),), 0.7, 0.42, extras=(("bermudas", "#4a5560"), ("slippers", "#3a3f42"),)),
    Look("farid", 1, 0.5, MALAY, "young_asian_male", "short04", BLACK, (("namuhekam_male_polo_shirt", "#d9b13f"), RUNNERS), 0.5, 0.52, skin_tone=TAN, extras=(("bermudas", "#2f3642"),)),
    Look("grace", 0, 0.62, CHINESE, "middleage_asian_female", "ponytail01", BLACK, (("female_elegantsuit01", None), BALLET), 0.45, 0.5),
    Look("kai", 1, 0.55, CHINESE, "young_asian_male", "short02", BLACK, (("namuhekam_male_polo_shirt", "#27405e"), ("toigo_wool_pants", "#8f8265"), SNEAKERS), 0.48, 0.48),
    Look("lakshmi", 0, 0.9, INDIAN, "old_african_female", "braid01", GREY, (("toigo_basic_tucked_t-shirt", "#3f7f78"), ("toigo_long_full_skirt", "#b5533f"), FLATS), 0.62, 0.32, skin_tone=BROWN),
    Look("sarah", 0, 0.5, EURASIAN, "young_caucasian_female", "ponytail01", BROWN_HAIR, (("joepal_crude_t-shirt_female", "#7fa8c9"), ("toigo_wool_pants", "#3d4654"), SNEAKERS), 0.45, 0.55, extras=(("backpack", "#46536b"),)),
    Look("tan", 1, 0.95, CHINESE, "old_asian_male", "short01", GREY, (("male_casualsuit06", "#f4f2ea/#6f7480"),), 0.42, 0.3, extras=(("slippers", "#7a4a2c"),)),
    Look("mei", 0, 0.5, CHINESE, "young_asian_female", "bob02", SOFT_BLACK, (("joepal_crude_t-shirt_female", "#e8e2d4"), SNEAKERS), 0.4, 0.45, extras=(("bermudas", "#5b7898"),)),
    Look("haziq", 1, 0.62, MALAY, "middleage_asian_male", "short03", BLACK, (("male_casualsuit04", "#2f6d73:print:#e8d9a8/#3a3634"), LOAFERS), 0.62, 0.5, skin_tone=TAN),
    Look("aisyah", 0, 0.5, MALAY, "young_asian_female", None, BLACK, (("toigo_fisherman_sweater", "#e5dccb"), ("toigo_wool_pants", "#5a6472"), SNEAKERS), 0.45, 0.45, skin_tone=TAN, extras=(("headscarf", "#4f6f63"), ("glasses", "#2a2a2a"))),
    Look("lim", 0, 0.8, CHINESE, "middleage_asian_female", "toigo_curled_under_bob", "#3b2c25", (("female_casualsuit01", "#e0b04a:stripe:#f6f0e2"), FLATS), 0.62, 0.38),
    Look("arjun", 1, 0.5, INDIAN, "young_african_male", "short02", BLACK, (("namuhekam_male_polo_shirt", "#e6e2d8"), ("cortu_cargo_pants", "#6b7280"), SNEAKERS), 0.45, 0.48, skin_tone=BROWN, extras=(("backpack", "#2b2f36"),)),
    Look("joan", 0, 0.55, CHINESE, "young_asian_female", "toigo_inverted_bob", BROWN_HAIR, (("toigo_basic_tucked_t-shirt", "#c55b4a"), ("toigo_wool_pants", "#d2c5a8"), FLATS), 0.45, 0.5),
    Look("david", 1, 0.7, EURASIAN, "middleage_caucasian_male", "short03", "#6b4a30", (("male_casualsuit04", "#b9c8d6:stripe:#eef1f2/#a3916d"), LOAFERS), 0.6, 0.48),
)


def _cook(name: str, base: str, apron: str, cap: str | None, shirt: str) -> Look:
    """A stallholder: one of a few bodies in a plain tee, an apron and usually a cap."""
    bodies = {
        "uncle": (1, 0.8, CHINESE, "middleage_asian_male", "short01", GREY, 0.66, 0.42, None),
        "auntie": (0, 0.82, CHINESE, "middleage_asian_female", "bob01", "#332721", 0.64, 0.36, None),
        "son": (1, 0.52, CHINESE, "young_asian_male", "short02", BLACK, 0.5, 0.55, None),
        "daughter": (0, 0.52, CHINESE, "young_asian_female", "ponytail01", BLACK, 0.45, 0.45, None),
        "makcik": (0, 0.78, MALAY, "middleage_asian_female", None, BLACK, 0.64, 0.38, TAN),
        "pakcik": (1, 0.78, MALAY, "middleage_asian_male", "short04", BLACK, 0.66, 0.46, TAN),
        "anna": (1, 0.7, INDIAN, "middleage_african_male", "short01", BLACK, 0.58, 0.55, BROWN),
        "akka": (0, 0.66, INDIAN, "middleage_african_female", "braid01", BLACK, 0.6, 0.42, BROWN),
        "ahgong": (1, 0.98, CHINESE, "old_asian_male", "short04", WHITE, 0.5, 0.34, None),
    }
    gender, age, race, skin, hair, colour, weight, height, tone = bodies[base]
    outfit = "male_casualsuit06" if gender else "female_casualsuit01"
    extras = [("apron", apron)]
    if hair is None:
        extras.append(("headscarf", cap or "#e7dccb"))
    elif cap:
        extras.append(("cap", cap))
    return Look(name, gender, age, race, skin, hair, colour, ((outfit, shirt), DARK_SHOES), weight, height, skin_tone=tone, extras=tuple(extras))


VENDORS: tuple[Look, ...] = (
    _cook("sunrise-roost", "uncle", "#3c6e71", "#3c6e71", "#f4f1e8"),
    _cook("coconut-lime", "makcik", "#d98e32", "#3a7d44", "#f2e8cf"),
    _cook("kopi-canopy", "ahgong", "#6f4e37", None, "#f4f1e8"),
    _cook("cinder-wok", "son", "#22223b", "#c44536", "#f1eee6"),
    _cook("mee-pok-junction", "auntie", "#d96c2f", "#205072", "#eef0ee"),
    _cook("tiffin-lantern", "anna", "#e8dcc4", "#e07a5f", "#3d405b"),
    _cook("sweet-monsoon", "daughter", "#b5179e", "#b5179e", "#fff1f0"),
    _cook("satay-meridian", "pakcik", "#30251c", "#c65d2e", "#f2b84b"),
    _cook("pick-and-mix", "auntie", "#4d908e", "#4d908e", "#f6e8b1"),
    _cook("jade-ladle", "daughter", "#3b6aae", "#3b6aae", "#eef2f6"),
    _cook("tamarind-leaf", "akka", "#606c38", "#606c38", "#fefae0"),
    _cook("bamboo-basket", "uncle", "#c84630", "#f0ece2", "#f4f1e8"),
    _cook("longan-moon", "auntie", "#7e57c2", "#f6ebd9", "#f6ebd9"),
    _cook("lesung-corner", "makcik", "#2f5d3a", "#ef8a9e", "#f7d9de"),
    _cook("straits-hearth", "makcik", "#2a9d8f", "#264653", "#f4a261"),
    _cook("herbal-cauldron", "ahgong", "#5c3d2e", "#5c3d2e", "#ece4d6"),
    _cook("peppercorn-plate", "son", "#8e2a43", "#23262a", "#f3e9d7"),
    _cook("harbour-ember", "pakcik", "#1d3557", "#e63946", "#f1faee"),
)

CREW: tuple[Look, ...] = (
    Look("crew-0", 0, 0.88, CHINESE, "old_asian_female", "bob01", GREY, (("female_casualsuit01", "#e9742b"), DARK_SHOES), 0.55, 0.34, extras=(("cap", "#1f5d4c"), ("apron", "#1f5d4c"))),
    Look("crew-1", 1, 0.9, CHINESE, "old_asian_male", "short04", GREY, (("male_casualsuit04", "#e9742b"), DARK_SHOES), 0.5, 0.38, extras=(("cap", "#1f5d4c"), ("apron", "#1f5d4c"))),
    Look("crew-2", 1, 0.6, INDIAN, "middleage_african_male", "short01", BLACK, (("male_casualsuit04", "#e9742b"), DARK_SHOES), 0.5, 0.5, skin_tone=BROWN, extras=(("cap", "#1f5d4c"), ("apron", "#1f5d4c"))),
)
