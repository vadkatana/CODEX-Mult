# Toon Factory · Studio

[Координация Toon Factory 2.0](docs/coordination/PROJECT_STATE.md) · [Задачи](docs/coordination/TASKS.md) · [Передача на Windows](docs/coordination/HANDOFF.md)

**Toon Factory 2.0** проверяется в отдельном worktree через `REVIEW_STUDIO_V2.cmd`. [Команды установки и границы проверки](docs/coordination/HANDOFF.md). Рабочую установку переключать не требуется.

**Production** открывает локальные авторские пакеты и Character Lab. [Руководство по постановке](docs/production.md) описывает импорт, проверку монтажной карты, сборку и экспорт. Художественные показы используют STANDARD 1280 × 720, 30 FPS, 16:9, Eevee 8 и MP4 H.264. FAST предназначен только для технических проверок.

**Локальная веб-студия** для постановки, озвучки и рендера мультфильмов через Director Engine. На подготовленном Windows-компьютере откройте **`start-studio.cmd`** в корне проекта. При первом запуске установка интерфейса требует интернета. Затем студия откроется в браузере на [127.0.0.1:7865](http://127.0.0.1:7865). На новом компьютере сначала выполните bootstrap по инструкции ниже.

[Руководство Studio](docs/studio_manual.md) · [Проверки и ограничения](docs/phase5_report.md) · [Состояние проекта](docs/PROJECT_STATE.md)

![Редактор с кадром «Последнего трамвая», планами, таймлайном и инспектором камеры](docs/media/studio.jpg)

Выберите «Проекты» → «Новый проект», добавьте актёров, движения, реплики и камеры. В центре рендера начните с раскадровки и кадра FAST. Кнопка «Экспорт MP4» доступна в завершённом задании. Студия сохраняет проекты и очередь на компьютере. Исходные JSON в `stories/` остаются образцами.

## Director Engine · Phase 4.1

База Studio — **ac358e6**. Предыдущий релиз Phase 4 отмечен тегом **v0.4.0**. Локальный Director Engine создаёт анимацию из JSON в Blender Eevee с русской озвучкой Silero на CPU. Для работы над ригом можно сразу открыть [героя](assets/characters/character_v2.blend) и [сцену трамвая](assets/animations/tram_v2.blend) в Blender 5.2.1. [Эталонный ролик](docs/media/tram_v2.mp4) длится 10 секунд, 640 × 360, 300 кадров. В этой ветке доступна [лаборатория движения](docs/animation.md) и [сравнение с исходной версией](docs/media/motion_compare.mp4). Для включения в Story V2 добавьте в сцену `"locomotion": {}`.

## Установка на другом ПК

Windows 10/11 x64, AVX2, видеокарта и драйвер с поддержкой Blender 5.2, интернет для первой установки, Git for Windows и 64-битный Windows PowerShell 5.1 или PowerShell 7. Рекомендуются 16 ГБ RAM и от 9 ГиБ свободного места для установки плюс место для кадров. Выберите диск сами. Короткий путь уменьшит риск ограничения длины имён в Windows. Не используйте синхронизируемые каталоги для локального окружения.

Для проверки этой ветки откройте PowerShell в выбранной родительской папке и выполните команды. Если доступ закрыт, сначала примите приглашение владельца. При запросе Git Credential Manager войдите под своим аккаунтом.

```powershell
git clone https://github.com/vadkatana/CODEX-Mult.git ToonFactory
Set-Location ToonFactory
git switch feature/toon-factory-studio
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\bootstrap.ps1
. .\scripts\activate.ps1
.\start-studio.cmd
```

ExecutionPolicy действует только на этот процесс. Если политика текущего терминала запрещает локальные скрипты, откройте PowerShell через powershell.exe -NoProfile -ExecutionPolicy Bypass и в нём выполните активацию. Для повторного запуска достаточно перейти в корень и выполнить `. .\scripts\activate.ps1`. При переносе рабочего дерева клонируйте его заново и повторите bootstrap. Виртуальное окружение и tools/runtime.json между компьютерами не копируются.

Скрипт определяет CPU, RAM, GPU и свободное место, проверяет версии Python, PowerShell и Blender, находит встроенный Python Blender. Если инструментов нет, загружает проверенные по SHA-256 дистрибутивы. Python устанавливается на уровне текущего пользователя, без изменения системного PATH. Остальное разворачивается локально в tools. Временные файлы лежат в temp. При нестандартной установке передайте -BlenderPath и -PythonPath с полными путями к exe. Для повторного использования уже проверенных загрузок есть -DownloadCache с путём каталога. Повторный запуск проверяет установку. -VerifyOnly запрещает загрузки. При несовпадении SHA-256 остановитесь и проверьте источник. Не отключайте проверку. Список [загрузок](setup/downloads.json), условия [использования голосов](docs/phase4_report.md) и [источники движения](docs/animation.md#источник-и-права) приведены отдельно.

После слияния ветки Studio в main шаг переключения ветки можно пропустить. Для повторного запуска Studio достаточно `start-studio.cmd`. Команды ниже предназначены для проверки движка разработчиками.

## Проверка без рендера

```powershell
python -B setup/verify.py
python -B tests/studio/validate.py
python -B tests/cinema/contracts.py
python -B director.py validate stories/tram_v2.json
python -B director.py shots stories/tram_v2.json
python -B director.py audio stories/tram_v2.json
& $env:TOON_BLENDER -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$PWD/setup/check_blends.py"
```

Ожидаются 300 кадров, семь планов и четыре реплики. Проверка audio синтезирует локальные WAV и виземы. Для сверки импортированных WAV и MP3 выполните python -B director.py audio tests/cinema/import.json. Скрипт setup/check_blends.py проверяет модели и пути без рендера. Если встроенный Python не найден, проверьте целостность каталога Blender. При ошибке загрузки библиотек PyTorch проверьте [Microsoft Visual C++ x64](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist). Драйверы и системные компоненты скрипт не заменяет.

## Работа

Исходники — engine, scripts и director.py. Модели — assets/characters. Переносимые анимации и локации — assets/animations. Материалы, окружение и освещение входят в blend и собираются из engine. Старые команды получают локальные копии сцен в scenes. Новые истории хранятся в stories, каталог — catalog/cinema.json и catalog/studio.json. Пользователь описывает историю словами, Codex готовит новый JSON по [инструкции](docs/cinema.md). Для работы с другом читать [COLLABORATION.md](docs/COLLABORATION.md).

Команды ниже запускать только при необходимости. Первая рендерит выбранные кадры. Полный render длится дольше. Результат — projects/<id>/<ревизия>/, файлы scene.blend, frames, film.mp4. Команда render продолжает прерванную последовательность после проверки PNG.

```powershell
python -B director.py board stories/tram_v2.json --frames 45,175,292
python -B director.py render stories/tram_v2.json
python -B director.py status stories/tram_v2.json
```

Для V2 по умолчанию используется fast, 30 FPS. Не начинать Full HD без визуальной проверки. Старые V1 сохраняют 24 FPS и при повторном синтезе требуют установленных русских голосов Windows SAPI. Сами сцены доступны без них. Старые отчёты содержат имена локальных результатов, которые создаются при работе или остаются у автора. Приватный видеореференс, кадры из него и материалы анализа сторонних проектов не входят в пакет и не требуются для запуска. [Состояние](docs/PROJECT_STATE.md) · [Сравнение](docs/tram_compare.html) · [Отчёт](docs/phase4_report.md)
