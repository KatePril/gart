from types import MappingProxyType

HINT_SELECT = "Клік або A/D: обрати ціль · ВИСТРІЛ або Пробіл: підтвердити"
HINT_AIM_X = "Влучте в жовту мітку · Клік або Пробіл: зупинити приціл по горизонталі"
HINT_AIM_Y = "Клік або Пробіл: зупинити приціл по вертикалі"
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
        "explain_title": "Чому такий шанс перехоплення",
        "insight_strike": "Якщо снаряд долетить",
        "insight_destroy": "Що дасть знищення цілі",
        "fire": "ВИСТРІЛ",
        "accuracy": "Точність",
        "skip": "Пробіл або клік: пропустити",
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

FORECAST_LEGEND = (
    "% на секторі — шанс, що ППО зіб'є снаряд",
    "Генератори живлять ППО: без живлення ППО вдвічі слабша",
    "Лінія — шлях снаряда від найближчої точки; сині мітки — ППО, що його обстрілює",
    "Пунктир — що знищити спершу",
)
FORECAST_BASE = "База: +{value}"
FORECAST_NEAR = "ППО біля цілі: {count} → +{value}"
FORECAST_PATH = "ППО на шляху: {count} → +{value}"
FORECAST_UNPOWERED = "з них без живлення: {count} (вдвічі слабші)"
FORECAST_NO_AIR_DEFENSE = "На шляху й біля цілі немає ППО"
FORECAST_TARGET_BONUS = "Захист цілі: +{value}"
FORECAST_TIER = "Рівень снаряда T{tier}: −{value}"
FORECAST_TOTAL = "Разом: {value}% (від 0 до 80%)"
FORECAST_COMMAND_LOST = "Командний центр знищено — ППО не працює"
FORECAST_SUPPORT_TIP = "Спершу знищіть підсвічений сектор ({label}) — шанс впаде до {chance}%"

TRAIT_EFFECTS = MappingProxyType(
    {
        "explosion": "Вибух завдав {damage} шкоди сусіднім секторам",
        "power_lost": "Втрачено живлення, ППО без живлення: {unpowered}",
        "air_cover_lost": "Прикриття від ППО втрачено",
        "command_lost": "Керування втрачено",
        "destroyed": "Без додаткових наслідків",
    }
)

INSIGHT_HP = "HP: {hp} / {max_hp}"
INSIGHT_ARMOR = "Броня: {armor}% (гасить осколки й вибухи)"
INSIGHT_DAMAGE = "Шкода цілі: {damage}"
INSIGHT_KILLS = "Ціль буде знищена"
INSIGHT_SURVIVES = "Ціль вистоїть: залишиться {hp} HP"
INSIGHT_CHAIN = "Також буде знищено: {names}"
INSIGHT_GAIN = "Руйнування: +{gain}%"
INSIGHT_EFFECTS = MappingProxyType(
    {
        "air_cover": "Зникне прикриття ППО: шанс перехоплення впаде для {count} секторів",
        "power_supply": "Знеструмить ППО: {count} (стануть вдвічі слабші)",
        "explosion": "Вибух складу: {damage} шкоди сусіднім секторам",
        "command": "ППО по всій карті перестане працювати",
        "none": "Особливих наслідків немає",
    }
)
