"""Keyword tables that propose a region and category for imported news cards."""

from re import sub
from urllib.parse import urlparse


REGION_KEYWORDS = (
    ("Nederland", (
        "nederland", "nederlandse", "amsterdam", "den haag", "rotterdam", "bijlmer", "enschede",
        "volendam", "schoof", "rutte", "lubbers", "van agt", "beatrix", "fortuyn", "van gogh",
        "tweede kamer", "koninginnedag", "kroningsoproer", "toeslagenaffaire", "bromfietsers",
    )),
    ("Latijns-Amerika", (
        "latijns-amerika", "chili", "argentin", "brazilië", "mexico", "cuba", "nicaragua", "haïti",
        "grenada", "guyana", "colombia", "peru", "venezuela", "bolivia", "panama", "falkland",
        "pinochet", "allende", "sandinist",
    )),
    ("Verenigde Staten", (
        "verenigde staten", "amerikaanse", "new york", "washington", "californië",
        "colorado", "pennsylvania", "nixon", "reagan", "trump", "kennedy", "obama", "kent state",
        "watergate", "three mile island", "mount st. helens", "challenger", "columbine", "katrina",
        "lehman brothers", "9/11", "apple", "google", "microsoft", "chatgpt", "openai", "pentagon",
        "roe v. wade", "dobbs", "bush", "clinton",
    )),
    ("Afrika", (
        "afrika", "zuid-afrika", "soweto", "mandela", "ethiopië", "rwanda", "somalië", "nigeria",
        "kenia", "tanzania", "oeganda", "entebbe", "libië", "soedan", "congo", "ghana", "zimbabwe",
        "algerije", "marokko", "tunesië", "egypte", "suez", "haile selassie", "tutsi", "apartheid",
    )),
    ("Midden-Oosten", (
        "midden-oosten", "irak", "iran", "israël", "israel", "palestijn", "gaza", "libanon", "syrië",
        "saudi", "koeweit", "jordanië", "jemen", "assad", "hamas", "teheran", "beiroet", "camp david",
        "sadat", "turkije", "cyprus", "srebrenica", "joegoslavië", "kosovo", "bosnië", "servië",
        "kroatië",
    )),
    ("Azië", (
        "azië", "china", "chinese", "japan", "japanse", "india", "indiase", "pakistan", "bangladesh",
        "vietnam", "cambodja", "korea", "indonesië", "sumatra", "bali", "filipijnen", "thailand",
        "sri lanka", "myanmar", "afghanistan", "singapore", "maleisië", "taiwan", "hongkong", "tibet",
        "bhopal", "rode khmer", "sihanouk", "gandhi",
    )),
    ("Europa", (
        "europa", "europese", "de eu", "sovjet", "rusland", "russische", "duitsland", "berlijn",
        "poolse", "polen", "solidarność", "groot-brittannië", "verenigd koninkrijk", "britse", "vk",
        "frankrijk", "franse", "spanje", "portugal", "portugese", "italië", "griekenland", "oekraïne",
        "tsjernobyl", "engeland", "ierland", "schotland", "noorwegen", "zweden", "denemarken",
        "belgië", "zwitserland", "oostenrijk", "hongarije", "tsjechië", "slowakije", "roemenië",
        "bulgarije", "albanië", "malta", "luxemburg", "schengen", "maastricht", "helsinki", "thatcher",
        "gorbatsjov", "milaan", "cortina",
    )),
)

INTERNATIONAL_REGION = "Internationaal"

CATEGORY_KEYWORDS = (
    ("Ramp en ongeval", (
        "ramp", "aardbeving", "tsunami", "brand", "explosie", "ontploffing", "overstroming", "orkaan",
        "natuurramp", "kernramp", "kernongeval", "kernsmelting", "vliegramp", "neerstort", "instort",
        "bijlmer", "vuurwerk", "gifgas", "hittegolf", "droogte",
    )),
    ("Conflict en geweld", (
        "oorlog", "invasie", "aanslag", "bombard", "gijzel", "genocide", "moord", "schietpartij",
        "rebellen", "geweld", "terroris", "militaire", "troepen", "staatsgreep", "burgeroorlog",
        "navo", "srebrenica", "apartheid", "opstand", "rellen", "protesten", "boycot",
        "wapenstilstand", "vredesakkoord", "veiligheidsraad", "commando",
    )),
    ("Gezondheid", (
        "who", "pandemie", "epidemie", "sars", "covid", "aids", "h1n1", "virus", "ziekte", "zorg",
        "euthanasie", "vaccin", "gezondheid", "medisch", "ivf", "griep",
    )),
    ("Wetenschap en technologie", (
        "wetenschap", "onderzoek", "computer", "internet", "telefoon", "iphone", "kunstmatige",
        "ai-verordening", "genoom", "dna", "ruimte", "telescoop", "arpanet", "compact disc", "cd-",
        "webb", "chatgpt", "wikipedia", "google", "apple", "ibm", "voyager", "apollo", "space shuttle",
        "maanlanding", "satelliet", "technolog", "software", "atoom",
    )),
    ("Economie", (
        "econom", "financi", "bank", "schuld", "crisis", "handel", "olie", "euro", "wto", "beurs",
        "faillissement", "inflatie", "werkloos", "belasting", "toeslagen", "pensioen", "munt",
    )),
    ("Milieu en klimaat", (
        "klimaat", "milieu", "ozon", "kyoto", "emissie", "earth day", "cop26", "glasgow", "steenkool",
        "broeikas", "duurzaam", "natuur", "plastic", "kernenergie", "energie",
    )),
    ("Sport", (
        "olympische", "spelen", "fifa", "wereldkampioenschap", "tour de france", "voetbal", "tennis",
        "formule 1", "atletiek", "zwemmen", "schaatsen",
    )),
    ("Politiek en bestuur", (
        "kabinet", "verkiezing", "president", "premier", "parlement", "grondwet", "verdrag", "wet",
        "regering", "troonsbestijging", "aftreden", "ontslag", "soevereiniteit", "onafhankelijkheid",
        "referendum", "kamer", "minister", "democratie", "dictatuur", "staatshoofd", "koning",
        "brexit", "toetreding", "ambassade",
    )),
    ("Cultuur en media", (
        "film", "muziek", "concert", "televisie", "boek", "festival", "première", "star wars",
        "live aid", "tentoonstelling", "toneel", "kunst", "krant", "persvrijheid", "media",
    )),
)

DEFAULT_CATEGORY = "Maatschappij"


def _haystack(texts: tuple[str, ...]) -> str:
    return " ".join(sub(r"\s+", " ", text).strip().lower() for text in texts)


def classify_region(*texts: str) -> str:
    """Propose a region from the card text; editors can correct the staging row."""
    haystack = _haystack(texts)
    for region, keywords in REGION_KEYWORDS:
        if any(keyword in haystack for keyword in keywords):
            return region
    return INTERNATIONAL_REGION


def classify_category(*texts: str) -> str:
    """Propose a category from the card text; editors can correct the staging row."""
    haystack = _haystack(texts)
    for category, keywords in CATEGORY_KEYWORDS:
        if any(keyword in haystack for keyword in keywords):
            return category
    return DEFAULT_CATEGORY


def source_kind_for(url: str) -> str:
    """Classify a source link by host for the card's provenance metadata."""
    host = urlparse(url).netloc.lower()
    if "wikipedia.org" in host or "britannica.com" in host:
        return "Encyclopedie"
    if (
        host.endswith(".gov")
        or ".gov." in host
        or host.endswith(".europa.eu")
        or host.endswith(".un.org")
        or host.endswith(".int")
    ):
        return "Institutionele bron"
    if host.endswith(".org"):
        return "Organisatie"
    return "Overige bron"

