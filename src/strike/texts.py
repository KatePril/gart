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

REPORT_TARGET = "Ціль: {target}"
REPORT_IMPACT = "Влучання: {impact}"
REPORT_INTERCEPTED = "Снаряд перехоплено ППО (шанс перехоплення {chance}%)"
REPORT_NOT_INTERCEPTED = "Снаряд прорвався до цілі (шанс перехоплення {chance}%)"
REPORT_DAMAGE = "Завдано шкоди: {damage}"
REPORT_IMPACT_WASTED = "Влучання в уже знищений сектор: прямого удару немає"
REPORT_NO_DESTROYED = "Знищених секторів немає"
REPORT_DESTROYED = "Знищено: {sector}. {effect}"
REPORT_DESTRUCTION = "Руйнування: {before}% -> {after}%"
REPORT_NO_TARGETS = "Усі сектори вже знищено, удару не було"

TRAIT_EFFECTS = MappingProxyType(
    {
        "explosion": "Вибух завдав {damage} шкоди сусіднім секторам",
        "power_lost": "Втрачено живлення, ППО без живлення: {unpowered}",
        "air_cover_lost": "Прикриття від ППО втрачено",
        "command_lost": "Керування втрачено",
        "destroyed": "Без додаткових наслідків",
    }
)
