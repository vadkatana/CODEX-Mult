# Toon Factory 2.0 · единая студия

14 декабря 2026 г. Codex №2 работает в `feature/toon-factory-v2`. Проверенная точка разделения [76332fe](https://github.com/vadkatana/CODEX-Mult/commit/76332fe53ca22c434215be76e50f32b39a4d305c). [PR 3](https://github.com/vadkatana/CODEX-Mult/pull/3) открыт как Draft из `feature/legacy-production` в `feature/toon-factory-studio`. Под ним [PR 2](https://github.com/vadkatana/CODEX-Mult/pull/2) в main. В основной ветке ac358e6 отсутствует производственная инфраструктура. Проверяйте вершины перед переносом.

**Художественная приёмка V1 не пройдена.** Все 5700 кадров под запретом до отдельного решения автора. По сообщению владельца у Codex №1 есть первые пять проб ANIMATION_LAB_V2. Они не входят в публичную проверку. Сохраняем их оригиналы, риги и все прошлые ревизии локально. Следующая цель после проверок на них — один фрагмент 10–15 с.

## Журнал Codex №2

* TF2-001. Проверены история PR, границы модулей, публичность индекса и регрессия. Устранена смена частоты короткой склейки на FFmpeg 7.1.5. Оба автономных запуска PowerShell находят корень без привязки к букве диска. Для комплекта на другом диске передайте настроенную папку явно. Результаты в [QUALITY](QUALITY.md).

[План](ROADMAP.md) · [Распределение](TASKS.md) · [Передача](HANDOFF.md) · [Архитектура](ARCHITECTURE.md) · [Исследование](RESEARCH.md)

* TF2-002. Выбран локальный стек Blender и Python с опциональным OpenTimelineIO 0.18.1. [Draft PR 4](https://github.com/vadkatana/CODEX-Mult/pull/4).
