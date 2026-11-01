from types import MappingProxyType

HINT_SELECT = "A/D: обрати ціль, Пробіл: підтвердити"
HINT_AIM_X = "Пробіл: зупинити приціл по горизонталі"
HINT_AIM_Y = "Пробіл: зупинити приціл по вертикалі"
HINT_REPORT = "Пробіл: повернутися до штабу"

HINTS = MappingProxyType(
    {
        "select": HINT_SELECT,
        "aim_x": HINT_AIM_X,
        "aim_y": HINT_AIM_Y,
        "report": HINT_REPORT,
    }
)

STRIKE_CAPTIONS = MappingProxyType(
    {
        "tier": "Рівень снаряда",
        "power": "Потужність",
        "cursor": "Курсор",
        "target": "Ціль",
        "slider_x": "Приціл X",
        "slider_y": "Приціл Y",
        "impact": "Влучання",
        "hp": "ОМ",
        "forecast": "Перех.",
        "intercept_chance": "Шанс перехоплення",
        "intercepted": "Снаряд перехоплено ППО",
        "not_intercepted": "Снаряд прорвався до цілі",
        "direct_damage": "Прямий удар",
        "splash_pool": "Осколки",
        "hits": "Ураження",
        "destroyed": "Знищено",
        "destruction": "Руйнування",
        "source_direct": "прямий",
        "source_splash": "осколки",
        "source_explosion": "вибух",
    }
)
