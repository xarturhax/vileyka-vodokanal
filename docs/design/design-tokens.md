# Токены «Контура»

Семантические CSS-переменные задаются в общем слое стилей. Компонент использует смысловое имя, например `--color-action` для основного действия. Значения ниже фиксируют светлую тему на основе варианта A. Отдельная тёмная тема требует проверки оборудования и рабочих условий.

~~~css
:root {
  color-scheme: light;
  --color-surface: #ffffff;
  --color-surface-muted: #f4f7fb;
  --color-surface-selected: #edf4ff;
  --color-surface-address: #eaf3ff;
  --color-text: #122137;
  --color-text-muted: #52647a;
  --color-border: #dce3eb;
  --color-control-border: #65768a;
  --color-action: #104fd9;
  --color-on-action: #ffffff;
  --color-focus: #bc3900;
  --color-status-success: #067658;
  --color-status-warning: #9b5200;
  --color-status-error: #bb3021;
  --color-map-water: #0860e3;
  --color-map-sewer: #008377;

  --font-ui: "Golos Text", Arial, sans-serif;
  --font-code: "IBM Plex Mono", monospace;
  --text-caption: 0.75rem;
  --text-compact: 0.875rem;
  --text-body: 1rem;
  --text-lead: 1.125rem;
  --text-section: 1.5rem;
  --text-public-title: clamp(1.875rem, 3.8vw, 4rem);
  --line-ui: 1.45;
  --line-reading: 1.55;

  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-5: 20px;
  --space-6: 24px;
  --space-8: 32px;
  --space-10: 40px;
  --space-12: 48px;
  --radius-control: 6px;
  --radius-map-panel: 10px;
  --border-thin: 1px;
  --focus-width: 3px;
  --focus-offset: 3px;
  --shadow-map-panel: 0 2px 6px #19345616, 0 8px 26px #19345615;
  --motion-feedback: 150ms;
  --motion-easing: ease-out;
}

@media (prefers-reduced-motion: reduce) {
  :root { --motion-feedback: 0ms; }
}
~~~

- Размер текста в реестре обычно 14 px, основной текст для жителей 16 px. Размер 12 px оставляйте для подписей. В датах и числах используйте табличные цифры. Шрифты с кириллицей поставляйте локально с лицензиями.
- Диапазоны сетки ориентированы на содержимое. До 760 px используйте одну колонку и боковые поля 16–20 px. От 761 px разделяйте список и содержимое при достаточной ширине. От 1150 px основной список карты занимает примерно четверть, а публичные страницы используют две колонки с общим контейнером до 1340 px. Проверяйте границы на длинных адресах.
- Светлая линия отделяет строки. Для полей и других элементов, где граница определяет область управления, используйте `--color-control-border`. При насыщенном фоне проверяйте различимость фокуса.
- Высота основного управления в рабочей версии от 40 px, для частых действий на телефоне от 44 px. Набор иконок 24 px, стандартный размер в строке 16–20 px. Учитывайте размер области нажатия отдельно.
