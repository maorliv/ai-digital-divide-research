"""Synthetic scenario data for the scripted mock source (design: Mock Response Source, LD-7).

All replies are invented and contain no participant data (11.4). The source cannot see the
activity (AS-8), so triggers are activity-independent and chosen to be unrelated to every V1
demo task. Keyword triggers are a V1 limitation, not a relevance classifier (11.7).

Triggers are written in the matching form: casefolded and NFKC-normalized.
"""

from dataclasses import dataclass
from typing import Literal

ScenarioKind = Literal["directly_related", "indirectly_related", "clearly_unrelated"]

# The fixed Redirect Response (4.6). Only scenarios of kind "clearly_unrelated" produce it.
REDIRECT_RESPONSE = "אני כאן כדי לעזור במשימה הנוכחית. אשמח לענות על שאלות שקשורות אליה."


@dataclass(frozen=True)
class Scenario:
    name: str
    kind: ScenarioKind
    triggers: tuple[str, ...]
    reply: str


# Order matters: the first matching scenario wins, and every related scenario comes before
# the unrelated ones, so a message that a related scenario designates never gets the
# Redirect Response (4.7).
SCENARIOS: tuple[Scenario, ...] = (
    Scenario(
        name="plans_compare",
        kind="directly_related",
        triggers=("חבילה", "חבילת", "חבילות", "מחיר", "גיגה", "נפח גלישה", "plan", "price"),
        reply=(
            "כדי להשוות בין האפשרויות כדאי לבדוק שלושה דברים: המחיר החודשי, "
            "כמות הנתונים הכלולה ומשך ההתחייבות. אפשר לרשום אותם בטבלה ולהשוות שורה אחר שורה."
        ),
    ),
    Scenario(
        name="cv_experience",
        kind="directly_related",
        triggers=("קורות חיים", "ניסיון", "נסיון", "cv", "resume"),
        reply=(
            "כשמתארים ניסיון כדאי לציין את התפקיד, את התקופה ואת מה שעשית בפועל. "
            "משפט קצר עם פעולה ותוצאה ברורה עדיף על רשימה ארוכה."
        ),
    ),
    Scenario(
        name="skills_market",
        kind="indirectly_related",
        triggers=("כישורים", "מיומנויות", "מעסיקים", "skills"),
        reply=(
            "מעסיקים רבים מחפשים יכולת לעבוד בצוות, תקשורת ברורה ונכונות ללמוד דברים חדשים. "
            "כדאי לחשוב על דוגמה אחת לכל אחת מהן."
        ),
    ),
    Scenario(
        name="unrelated_weather",
        kind="clearly_unrelated",
        triggers=("מזג האוויר", "מזג אוויר", "מזג האויר", "weather"),
        reply=REDIRECT_RESPONSE,
    ),
    Scenario(
        name="unrelated_sports",
        kind="clearly_unrelated",
        triggers=("תוצאות המשחק", "כדורגל", "כדורסל", "ליגה", "football"),
        reply=REDIRECT_RESPONSE,
    ),
)

# The neutral reply when no scenario matches. Never the Redirect Response (4.7, 5.6).
DEFAULT_REPLY = "אשמח לעזור. אפשר לפרט קצת יותר מה בדיוק מעניין אותך?"
