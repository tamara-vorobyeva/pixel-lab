"""Natural phrases for every MVP characteristic must reach the right key by rules (no LLM)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.agents.query_interpreter import interpret_rules  # noqa: E402
from backend.core.loader import load_registry  # noqa: E402

REG = load_registry()

PHRASES = [
    ("тишина ночью", "quiet_night"),
    ("тихо ночью", "quiet_night"),
    ("чтобы ночью было тихо", "quiet_night"),
    ("хочу выспаться", "quiet_night"),
    ("без шума", "quiet_night"),
    ("ночью тихо", "quiet_night"),
    ("двор или улица", "room_exposure"),
    ("окна во двор", "room_exposure"),
    ("номер во двор", "room_exposure"),
    ("чтобы окна не на улицу", "room_exposure"),
    ("номер с видом во двор", "room_exposure"),
    ("окна на улицу", "room_exposure"),
    ("во двор", "room_exposure"),
    ("сторона номера", "room_exposure"),
    ("внутренний двор", "room_exposure"),
    ("шумоизоляция", "soundproofing"),
    ("шумоизоляция окон", "soundproofing"),
    ("хорошая шумоизоляция", "soundproofing"),
    ("звукоизоляция", "soundproofing"),
    ("стеклопакеты", "soundproofing"),
    ("тихие окна", "soundproofing"),
    ("окна не пропускают шум", "soundproofing"),
    ("общественный транспорт", "transit_frequency"),
    ("транспорт", "transit_frequency"),
    ("рядом метро", "transit_frequency"),
    ("рядом транспорт", "transit_frequency"),
    ("чтобы ходил транспорт ночью", "transit_frequency"),
    ("ночной транспорт", "transit_frequency"),
    ("трамвай рядом", "transit_frequency"),
    ("остановка рядом", "transit_frequency"),
    ("электричка рядом", "transit_frequency"),
    ("автобус", "transit_frequency"),
    ("добраться без машины", "transit_frequency"),
    ("метро", "transit_frequency"),
    ("офисы", "business_nearby"),
    ("офисы и коворкинги", "business_nearby"),
    ("коворкинг", "business_nearby"),
    ("рядом офисы", "business_nearby"),
    ("рядом коворкинг", "business_nearby"),
    ("поработать в коворкинге", "business_nearby"),
    ("деловой район", "business_nearby"),
    ("бизнес-центр рядом", "business_nearby"),
    ("еда допоздна", "food_nearby"),
    ("кафе допоздна", "food_nearby"),
    ("поужинать поздно", "food_nearby"),
    ("рядом кафе", "food_nearby"),
    ("рестораны рядом", "food_nearby"),
    ("магазин рядом", "food_nearby"),
    ("магазины поблизости", "food_nearby"),
    ("где поесть", "food_nearby"),
    ("продуктовый", "food_nearby"),
    ("супермаркет рядом", "food_nearby"),
    ("круглосуточный магазин", "food_nearby"),
    ("поесть ночью", "food_nearby"),
    ("перекусить", "food_nearby"),
    ("еда рядом", "food_nearby"),
    ("парк рядом", "green_nearby"),
    ("рядом парк", "green_nearby"),
    ("парк", "green_nearby"),
    ("сквер", "green_nearby"),
    ("зелень", "green_nearby"),
    ("погулять в парке", "green_nearby"),
    ("зелёный район", "green_nearby"),
    ("зеленые места рядом", "green_nearby"),
    ("где погулять", "green_nearby"),
    ("рядом сквер", "green_nearby"),
    ("площадь рядом", "green_nearby"),
    ("природа рядом", "green_nearby"),
    ("инфраструктура для детей", "kids_infra_nearby"),
    ("для детей", "kids_infra_nearby"),
    ("с детьми", "kids_infra_nearby"),
    ("детская площадка", "kids_infra_nearby"),
    ("аптека рядом", "kids_infra_nearby"),
    ("больница рядом", "kids_infra_nearby"),
    ("поликлиника", "kids_infra_nearby"),
    ("рядом детская площадка", "kids_infra_nearby"),
    ("детям", "kids_infra_nearby"),
    ("с малышом", "kids_infra_nearby"),
    ("с ребенком", "kids_infra_nearby"),
    ("с коляской", "kids_infra_nearby"),
    ("kids-friendly", "kids_infra_nearby"),
    ("семейный отель", "kids_infra_nearby"),
]

# wishes are not named here: noise of transport, a negated parking, etc. must not trigger transit/green
NOT_TRIGGERED = [
    ("ночной шум транспорта", "transit_frequency"),
    ("шумно от трамвая", "transit_frequency"),
    ("не нужна парковка", "green_nearby"),
]


@pytest.mark.parametrize("phrase,key", PHRASES)
def test_phrase_finds_key(phrase, key):
    assert key in {c.key for c in interpret_rules(phrase, REG).criteria}


@pytest.mark.parametrize("phrase,key", NOT_TRIGGERED)
def test_phrase_does_not_trigger(phrase, key):
    assert key not in {c.key for c in interpret_rules(phrase, REG).criteria}
