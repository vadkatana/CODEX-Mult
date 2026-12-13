# Toon Factory · Phase 1
Локальная воспроизводимая студия. Цель этапа — редактируемый оригинальный комиксный атлет из references/Главный герой.png. Белая круглая голова, чёрные глаза и резкие брови, около 4,65 головы в росте, чёрная майка, графитовые брюки, туфли, холодные плоские тени. Оригиналы references доступны только для чтения по правилам проекта.

Работать в R:\ToonFactory. На C осталось около 1 ГБ. i5-7600K, 16 ГБ по заданию, RX 580. Eevee, без CUDA, OptiX, HIP. Не менять драйверы и системную конфигурацию. Не запускать содержимое third_party. Не перезаписывать ручные правки blend, хранить версии отдельно. Перед изменением читать docs/PROJECT_STATE.md. Не повторять анализ без изменения исходников.

## PowerShell 7
Из корня проекта
- ./scripts/run.ps1 front — быстрый тест, 4 сэмпла
- ./scripts/run.ps1 all — пересобирает assets/characters/character.blend и студийные PNG, 12 сэмплов
- ./scripts/run.ps1 sample — девять кадров для проверки
- ./scripts/sheets.ps1 — сводные листы после all и sample
- ./scripts/run.ps1 take — 120 PNG и scenes/take.blend, 8 сэмплов. Пропускает существующие PNG. После правок использовать отдельную пустую папку для новой серии, иначе смешаются версии. При обрыве проверить последний PNG и переместить повреждённый в temp.
- ./scripts/encode.ps1 — пересобрать exports/test.mp4 и проверить FFprobe
- ./scripts/check.ps1 — повторное открытие файлов и измерение дрейфа

Blender C:\Program Files\Blender Foundation\Blender 5.2\blender.exe со встроенным Python. FFmpeg и FFprobe в R:\ToonFactory\tools\bin. Переменные TEMP, TMP и BLENDER_USER_RESOURCES задаются при запуске. Системные Python 3.11.9 и Git 2.56 в PATH.

scripts/build.py последовательно загружает engine в общий контекст Blender. rendering/core — поверхности и NPR, character/body — сечения и веса, character/face — ключи формы, rigging/rig — арматура, animation/pose — ориентация костей, rendering/studio — драйверы, свет и камера, animation/take — движение. Текущее состояние — тестовая сцена и ролик собраны, художественная приёмка открыта.

## Phase 3 · основной способ производства
Рабочий каталог R:\ToonFactory. Для новых видео прочитать catalog/director.json и catalog/studio.json. Сохранить только новый JSON в stories/ с новым id. Примеры — stories/tram.json и stories/relay.json. Не писать генератор для нового сюжета. Подробный формат в docs/story_format.md. При необходимости расширять общие модули engine/studio и общий каталог.

PowerShell 7 — python -B director.py validate stories/tram.json, затем preview с тем же путём. Проверить previews/, checks.json и timings.json. После визуальной проверки выполнить render. Результаты находятся в каталоге ревизии projects/<id>/<отпечаток>/. Не заменять вручную кадры между ревизиями. Python API, отмена, возобновление и ограничения описаны в docs/studio_api.md. Для QA использовать scripts/studio_check.ps1 и scripts/studio_rig.ps1 с путём каталога ревизии. Исходники Phase 1/2 сохранены, ночной комплект по-прежнему читает engine/night/street.py.

## Phase 4 · основной процесс для новых роликов
Работать в R:\ToonFactory. Сначала прочитать docs/PROJECT_STATE.md, docs/cinema.md, catalog/cinema.json, catalog/studio.json. Обычное описание пользователя переводить в новый JSON version=2 в stories/, без генератора для конкретной истории. Пример stories/tram_v2.json. Указывать пробные голоса по catalog/silero.json только на уровне ролика. Постоянного кастинга нет. Не использовать системную озвучку для V2, платные API не подключать. При синтезе проверить ударения русского текста и длительности реплик. Оригинальные сценарии V1, их 24 FPS и герой остаются в прежних ревизиях. Движок V2 находится в engine/cinema, переиспользует engine/studio. Не заменять старые сборки вручную.

Перед рендером выполнить python -B director.py validate <json>, shots, audio, board. Проверить кадры, checks.json и alignment.json. Затем render профиля fast в 30 FPS, scripts/studio_check.ps1 и tests/cinema/quality.py через локальный CPU-интерпретатор. Согласовать качество до запуска Full HD. Отдельно проверять фактический MP4, профиль, тайминг и совпадение исходного сценария с ревизией. Результаты и оговорки зафиксированы в docs/phase4_report.md. Для совместимости тестировать python -B tests/cinema/contracts.py. Управление окружением и тяжёлые временные файлы оставлять на R.

