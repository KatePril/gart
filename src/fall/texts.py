from types import MappingProxyType

MSG_RESPAWN = "Носій знищено — повернення на чекпоінт"
MSG_RUN_OVER = "Останнє життя втрачено — забіг спочатку"
GATE_TITLE = "Ворота пуску"
GATE_POWER = "Потужність удару: {power:.0f} (рівень T{tier})"
GATE_HINT = "Пробіл: вийти на удар · Esc: падати далі"

HUD_CAPTIONS = MappingProxyType(
    {
        "depth": "Глибина",
        "xp": "XP",
        "tier": "Рівень",
        "lives": "Життя",
        "mod": "Мод",
        "mod_ready": "готовий (E)",
        "next_tier": "До рівня",
        "tier_cap": "максимум",
        "power": "Прогноз удару",
        "speed": "Швидкість",
        "stars": "Зірки",
        "checkpoint": "Чекпоінт",
        "slowed": "Сповільнення",
        "invulnerable": "Невразливість",
        "fps": "FPS",
        "yes": "так",
        "no": "ні",
        "meters": "м",
        "speed_unit": "м/с",
        "seconds": "с",
        "gate": "ПУСК",
        "band": "Ярус",
    }
)
