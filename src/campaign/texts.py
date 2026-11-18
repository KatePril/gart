from types import MappingProxyType

HUB_HINT_LAUNCH = "Пробіл: почати падіння, Esc: меню"
HUB_HINT_COMPLETE = "Пробіл або Esc: повернутися в меню"
OPERATION_COMPLETE = "Операцію завершено: усі сектори знищено"

HUB_CAPTIONS = MappingProxyType(
    {
        "destruction": "Знищено",
        "attempts": "Спроби",
        "strikes": "Удари",
        "max_depth": "Макс. глибина",
        "total_stars": "Зірки",
        "tier_max": "Макс. рівень",
        "max_lives": "Життя",
        "mod_unlocked": "Модуль відкрито",
        "mode": "Режим",
        "hp": "ОМ",
        "operation_complete": OPERATION_COMPLETE,
    }
)
