"""Generate visibly synthetic inputs for manual checks of the staff archive."""

from pathlib import Path

EXAMPLES = {
    "Осмотр.txt": """СИНТЕТИЧЕСКИЙ ПРИМЕР
Плановый осмотр насосной станции проводится ежемесячно.
Учебная КНС‑3. Проверка клапана DN 200 и привода 7,5 кВт.
Замена повреждённой запорной арматуры.
Вілейка. Агляд калодзежа.
Ссылка для проверки поиска ГОСТ 123.4-2025.""",
    "Сравнение.txt": """СИНТЕТИЧЕСКИЙ ПРИМЕР
Учебная КНС-30. Проверка клапана DN2000 и привода 75 кВт.
КНС-03. Обозначение Ду 200.
Ссылка для проверки поиска ГОСТ 123.4-2024.
Температура воды измеряется в резервуаре.""",
}

if __name__ == "__main__":
    directory = Path(__file__).resolve().parents[1] / "artifacts" / "search-examples"
    directory.mkdir(exist_ok=True, parents=True)
    for name, text in EXAMPLES.items():
        path = directory / name
        if not path.exists():
            path.write_text(text, encoding="utf-8")
        print(path)
