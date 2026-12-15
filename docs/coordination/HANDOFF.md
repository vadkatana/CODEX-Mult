# CLOUD Phase 2 · запуск на Windows через Git

Проверенная основа — PR №5, 2d2fa68. После остановки Blender и Studio в PowerShell из корня установленного ToonFactory. Сначала сравните SHA с Draft PR №6. Скрипт получения уже входит в опубликованную версию LOCAL. В рабочей ветке не выполняется переключение, сброс или слияние.

```powershell
$original = $PWD.Path
$ref = 'refs/heads/codex/cloud-phase2'
$sha = ((git ls-remote origin $ref) -split '\s+')[0]
if ($LASTEXITCODE -or $sha -notmatch '^[0-9a-f]{40}$') { throw 'Check Git remote' }
git fetch --no-tags --no-recurse-submodules origin $ref
if ($LASTEXITCODE -or (git rev-parse --verify FETCH_HEAD) -ne $sha) { throw 'Check SHA' }
git merge-base --is-ancestor 2d2fa68eece20722f9134cf3e4ae9591112b4b0a $sha
if ($LASTEXITCODE) { throw 'Check LOCAL base' }
powershell.exe -NoProfile -ExecutionPolicy Bypass -File setup/checkout-review.ps1 -SourceRoot $original -Commit $sha -CheckoutOnly
if ($LASTEXITCODE) { throw 'Preserve existing worktree' }
$review = Join-Path (Split-Path -Parent $original) ('Toon-review-' + $sha.Substring(0,10))
Set-Location -LiteralPath $review
.\REVIEW_CLOUD2.cmd "$original"
```

Первая установка использует GitHub, PyPI, npm и при необходимости официальный Node.js. Дождитесь окончания последовательной проверки в temp/review-v2.json. Для повторного запуска в той же проверочной папке достаточно REVIEW_CLOUD2.cmd. Остановка через Ctrl+C. Подробности и ограничения текущей версии в [C2-02](#c2-02), [C2-03](#c2-03), [C2-04](#c2-04), [C2-05](#c2-05) и [C2-06](#c2-06). Следующие разделы Phase 1 оставлены для прежней ревизии.

# Передача Codex №1

## Установка из архива проверки

Распакуйте ZIP в новую папку за пределами рабочего проекта на диске с проектом. Сравните COMMIT.txt со ссылкой на опубликованный коммит в отчёте. Дождитесь окончания работ Blender. Запустите START_REVIEW.cmd и выберите корень установленного ToonFactory с tools/runtime.json. Можно перетащить этот каталог на CMD. Права администратора не нужны. Для сетевой установки нужны Git, GitHub, PyPI, npm и при отсутствии Node.js его официальный сайт.

Установщик получает фиксированный коммит и создаёт рядом папку Toon-review с первыми десятью символами хеша в имени. Основная ветка и рабочие файлы сохраняются. Открывается локальная студия на http://127.0.0.1:7867. Остановка через Ctrl+C. Повторный запуск проверяет SHA, общий репозиторий и чистоту обзорной копии. При остановке из-за ручных изменений сохраните их и используйте новый путь по инструкции ниже. Не переносите в эту копию единственный экземпляр авторских файлов.

## Установка через Git

В PowerShell из настроенного проекта. Сначала сравнить состояние с [журналом](PROJECT_STATE.md). Не переключать текущую ветку и не трогать локальные изменения. У каталога для обзора должен быть новый путь на том же диске.

```powershell
git status --short --branch
git ls-remote origin refs/heads/feature/legacy-production refs/heads/feature/toon-factory-v2
git fetch origin refs/heads/feature/toon-factory-v2
if ($LASTEXITCODE) { throw 'fetch' }
$sha = git rev-parse FETCH_HEAD
if ($sha -ne ((git ls-remote origin refs/heads/feature/toon-factory-v2) -split '\s+')[0]) { throw 'SHA' }
git log --oneline 76332fe..$sha
git diff --stat 76332fe...$sha
$review = Join-Path (Split-Path -Parent $PWD.Path) ('Toon-review-' + $sha.Substring(0,10))
git worktree add --detach $review $sha
if ($LASTEXITCODE) { throw 'Use an unused folder' }
$original = $PWD.Path
Set-Location $review
.\REVIEW_STUDIO_V2.cmd "$original"
```

Для первого запуска нужны готовый bootstrap в исходной папке и сеть. Дождитесь окончания работ Blender. Обзорный CMD сам запускает установку Studio, компиляцию интерфейса, пополнение из списка CMU и Khronos, тесты и локальную студию на http://127.0.0.1:7867. Сторонние сервисы оплаты, голосовые модели и авторские данные не нужны. Завершить сервер можно через Ctrl+C в том же окне. При запуске двойным щелчком CMD ищет основной worktree через Git. Можно также перетащить **папку установленного ToonFactory** на CMD в обзорной копии. Если основной проект в другой ветке, повторный запуск тестов не переключит её.

Разделы ниже предназначены для выборочной проверки модулей. Если CMD отработал успешно, повторять установку из них не нужно. Для release нужны FFmpeg и FFprobe в PATH, для launchers — PowerShell. Если удалённая производственная ветка ушла вперёд, сравнить изменённые пути и договориться по пересечениям до интеграции. Не копировать в Git каталог production, кэш, видео, модели или рабочие данные. Не выполнять merge, reset, clean или принудительную отправку. Откат проверки — закрыть обзорную копию и вернуться в исходный каталог. Передать через TASKS номер изменения, версии, результаты QA и номера проблемных кадров без закрытых материалов.

## TF2-002

В корне обзорной копии запустите `pwsh -NoProfile -File ./setup-studio-v2.ps1`. При необходимости добавьте `-PythonExe путь_к_python.exe` и `-Wheelhouse каталог_с_whl` для автономной установки. CPython x64 3.11 или 3.12. Повторный запуск проверяет установленный пакет без сети. Bootstrap менять не требуется.

## TF2-003

После TF2-002 установите штатные зависимости Studio и пересоберите интерфейс (`npm run build` из studio/ui после npm ci). Из корня запустите `python -B tests/production/editorial.py`. Откройте копию Story V2 → JSON → Монтаж OTIO. Проверить планы и маркеры. Файл локальный и может содержать имена ролей. Внешний редактор должен поддерживать OTIO.

## TF2-004

В корне настроенной копии выполнить команды ниже. Для работы без сети заменить `--fetch-cmu` на `--cmu temp/cmu` и положить туда оригиналы из docs/animation.md. В Studio открыть «Движения → Локальные клипы». Смена ракурса и пауза показывают исходные суставы. Для проверки в браузере установить STUDIO_BANK=1 и выполнить npm test -- motions.spec.ts из studio/ui с OTIO и Chromium.

```powershell
$bl = (Get-Content ./tools/runtime.json -Raw | ConvertFrom-Json).blender
& $bl -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/motion_bank.py -- --fetch-cmu
if ($LASTEXITCODE) { throw 'Motion import' }
& $bl -b --factory-startup --disable-autoexec --python-exit-code 1 -P tests/cinema/bank_formats.py -- temp/cmu
```

В отдельном worktree без runtime.json укажите в $bl установленный Blender 5.2.1. Для своих записей используйте вместо --fetch-cmu параметр `--manifest путь/metadata.json`. Массив записей, file относительно каталога метаданных. Обязательные поля name, category, source, rights (обоснование), license (original для собственных записей или CC0-1.0), commercial (true только после проверки), sha256, fps, reference (нейтральная T-поза), start и end включительно. У циклов walk, brisk, run, sprint указать middle и lead (L или R), у остальных contacts как массив объектов joint и frame. Для Blender укажите action (один слот), для отличающихся имён костей mapping со всеми 19 ключами из parents в catalog/strides.json и значениями из исходной арматуры. Один равномерно масштабированный анимированный риг в файле. Клипы до 30 с. Проверка полей не заменяет проверку договора.

## TF2-005

После импорта трёх CMU запустите в PowerShell `& $bl -b --factory-startup --disable-autoexec --python-exit-code 1 -P tests/cinema/bank_apply.py`. В Studio выберите копию Story V2 → Движения → Локальные клипы → Назначить цикл сцене. Клип применяется для соответствующей категории у всех актёров сцены. При переносе копируйте приватный каталог motions вместе с проектом. Переимпорт на другой сборке Blender может дать иной SHA.

## TF2-006

Запустить `python -B tests/production/interaction.py` и `& $bl -b --factory-startup --disable-autoexec --python-exit-code 1 -P tests/production/contact_ik.py`. Для новой пробы на копии добавить в правило плана contacts по примеру ниже. Сначала проверить *.contacts.json на достижимость и смотреть кисти в профиль. Старые пробы не менять.

```json
{"contacts":[{"hands":{"a":"R","b":"L"},"at":16,"prepare":10,"hold":4,"release":12,"point":[0,-0.19,1.24],"intensity":0.65,"sound":"cloth"}]}
```

ID ролей и координаты подставить из своей постановки. Для звука выполнить `python -B -m engine.production.arrange score.json temp/contact-mix --contacts pack.json` в новой папке результата. Для чистого теста можно использовать score.json с полями frames (полная длина карты) и пустым cues, если хотя бы один контакт содержит sound. Не добавлять одно событие вручную второй раз.

## TF2-007

Выполните `python -B -m engine.production.set_assets --find фонарь`, затем `python -B -m engine.production.set_assets --fetch Lantern WaterBottle BoomBox` и `& $bl -b --factory-startup --disable-autoexec --python-exit-code 1 -P tests/production/set_assets.py`. Для чтения копии персонажа выполните `& $bl -b --disable-autoexec $model -P engine/production/rig_report.py` с путём в $model. Не публикуйте отчёт с данными модели.

## TF2-008

В Studio соберите раскадровку, затем выберите «Аниматик». Пробел запускает проигрывание по длительности планов без звука. Пропущенный кадр нужно собрать через доску. Проверьте tests/production/continuity.py и при сборке Production откройте *.axis.json. Если ролей больше двух, задайте axis массивом двух ID для каждого соседнего плана.

## TF2-009

Добавьте к реквизиту в stage.props поле `"drop":{"at":12,"floor":0.1,"bounce":0.32,"mass":0.6,"sound":"drop","dust":true}`. Стартовое основание point[2] должно быть выше floor. Время at глобальное. Запустите tests/production/drop.py и повторите тест декораций. События добавляются к стему impacts тем же ключом --contacts, что и касания рук.

## TF2-010

Откройте копию Story V2. Поставьте курсор на действие, выберите «Правка», роль, пример и «Проверить правку». Проверьте числа, примените и сохраните Ctrl+S. Отмена Ctrl+Z. На 90 свободных кадрах протестируйте «Обернись, испугайся и беги». Подбор маршрута вокруг препятствий пока ручной. «Зафиксируй стопы» включает локомоцию с остановкой для сцены и требует проверки следующей склейки.

## TF2-011

Сценарий автоматической проверки находится в начале документа. Для повторной проверки без установки и запуска браузера выполните в обзорной копии `powershell.exe -NoProfile -ExecutionPolicy Bypass -File ./review-studio-v2.ps1 -CheckOnly`. Отчёт сохраняется в temp/review-v2.json, журналы в temp/review-v2. В Linux после установки зависимостей, импорта трёх CMU и трёх моделей выполните `python -B setup/review_v2.py --blender /путь/к/blender`. Для тестов нужен PowerShell 7 в PATH.

## TF2-013

Обзорный CMD теперь вызывает `--fetch-cmu --extended`. Для уже установленной копии выполните `& $bl -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/motion_bank.py -- --fetch-cmu --extended`. Для офлайн-режима вместо --fetch-cmu используйте --cmu temp/cmu со всеми 20 файлами. Повторный запуск setup/review_v2.py включает уже 21 проверку. В Studio заново откройте «Движения».

## TF2-014

В копии Story V2 выберите «Правка → Подбери движения → Проверить правку». Проверьте отношения скоростей и примените. Явные назначения сохраняются. Чтобы изменить назначение, выделите отрезок и выберите «Клип MoCap» либо «Цикл сцены». Для жеста добавьте Idle поверх ходьбы, выберите разовую запись рук, задайте длительность и смешивание, начните с 8–12 кадров. Не накладывайте два таких жеста одной роли друг на друга. В Windows проверьте tests/cinema/capture_layers.py в составе REVIEW_STUDIO_V2.cmd.

## TF2-015

Для каждой из существующих проб укажите путь к локальной копии сцены в $file, подставьте имена рига, мешей левой и правой подошвы, костей и границы плана. В PowerShell запустите в обзорной копии команду ниже. Добавьте --director-role max только для сцен Director с соответствующим marks.json. Иначе контакты оцениваются по высоте. Для пола на другой отметке укажите --floor в единицах Blender. Прочитайте temp/contact-review/*.json. Значение drift 0.01 означает 1% длины подошвы. Кадр slip_pair означает конец пары кадров. Не публикуйте отчёт с идентификаторами моделей.

```powershell
$bl = (Get-Content ./tools/runtime.json -Raw | ConvertFrom-Json).blender
& $bl -b --disable-autoexec $file --python-exit-code 1 -P engine/cinema/contact_review.py -- --rig Cast.max --soles max_Sole.L max_Sole.R --frames 1 90 --bone upper_arm.R --bone forearm.R
```

## TF2-016

Выберите на дорожке отдельное действие Idle с клипом «Приветствие». Для него установите «Руки в клипе → Только правая» и «Раскрытие пальцев» 0,9. Оставьте цикл перемещения отдельным действием. Маска выбирает сторону из записи и не зеркалит исходник. Для другого персонажа проверьте кости digit0–3 обеих кистей в rig_report.

## TF2-017

Выпуск архива из проверенного коммита — python -B setup/package_review.py temp/review.zip с новым именем файла. В ZIP входят два запускателя, этот документ и COMMIT.txt. На рабочей машине используйте порядок в начале документа. При передаче результатов запишите COMMIT.txt, версию Blender, сбойный этап из temp/review-v2.json и кадры, требующие доработки. Для сравнения нужны пять прежних проб на локальном диске. Полный рендер не запускать.

## C2-01

Следуйте началу документа. Сравнивайте новые коммиты через git log --oneline 2d2fa68..HEAD. Архив проверки предыдущей фазы не нужен.

## C2-02

После установки закройте Studio. В корне новой копии выполните powershell.exe -NoProfile -ExecutionPolicy Bypass -File setup/cloud2.ps1. Для автономного импорта из temp/cmu добавьте -Offline. Выборочно в PowerShell можно вызвать & ./setup/cloud2.ps1 -Take 144_13,144_26,76_03. После остановки запустите повторно, уже импортированные записи с теми же метаданными пропускаются. Открыть заново REVIEW_STUDIO_V2.cmd и проверить «Движения → Локальные клипы». Около 0,5 ГБ диска сверх базовой установки.

## C2-03

В проверочной копии запустите powershell.exe -NoProfile -ExecutionPolicy Bypass -File setup/vision.ps1. В Studio откройте «Движения» → «Локальные клипы» → «Захват из видео». Выберите собственную запись в полный рост. Кадры с единицы, X вправо, Y в глубину, Z вверх, длина ноги за единицу. Перемотайте на проблемный кадр, выберите сустав, радиус и поправку, проверьте сбоку и спереди. Сохраните запись и экспортируйте .blend. Файл содержит тестовый риг и NLA. Для другого FK-рига в Blender вызовите engine.cinema.action_layer.layer(rig,key,1,upper=False,blend=0,mapping=names) на рабочей копии. В names задайте 19 соответствий из catalog/strides.json, нейтральные промежуточные кости, кватернионы и пустой активный Action. Для ригов с управляющими ограничениями сначала нужен FK-адаптер.

## C2-04

После cloud2.ps1 в PowerShell проверочной копии запустите . ./scripts/activate.ps1 и ./tools/studio/venv/Scripts/python.exe -B tests/production/sequence.py. В Production выберите тестовый план с двумя свободными ролями, «Парные движения», «Добавить пару». Проверьте стороны, отсчёты и подготовку. Точки старта должны смотреть друг на друга, можно явно включить постановку на 94 см. После проверки скачайте direction и откройте новую ревизию. Соберите сцену и проверьте *.contacts.json. Исходный direction остаётся на диске. Повторный импорт активирует постановку с диска, прежние папки ревизий сохраняются.

## C2-05

В Studio откройте копию tram_41, «Режиссёрская правка», «Сценарий». Для проверки введите «На складе. Макс замечает Нику, пугается и бежит влево. Ника машет рукой.» Нажмите «Разобрать сценарий», проверьте путь, исполнителей и клипы, добавьте сцену. Действие отменяется Ctrl+Z. Неизвестные глаголы и отсутствующие движения блокируют предложение. Экспорт JSON сохраняет ссылки на локальную библиотеку. Волосы и одежда остаются у исходных моделей.

## C2-06

REVIEW_CLOUD2.cmd готовит 387 записей, шесть GLB, необязательный детектор и запускает проверку --phase2. Пропущенные модели скрыты в «Среда». Cтудия открывается на 127.0.0.1, порт 7867. Для работы без детектора запустите review-studio-v2.ps1 с параметром -Phase2 и путём -SourceRoot. Для проверки без установки добавьте -CheckOnly. Сборка не запускает выпуск LEGACY.

## C2-07

В проверочной копии запустите tests/production/sequence.py как в C2-04. Вновь импортируйте исходную постановку для получения новой ревизии. На собственной паре проверьте *.hands.json возле собранной сцены, кадры до, во время и после блока. При пересечении увеличьте spacing_mm, при заметном просвете уменьшите. Запишите ID плана и номера кадров. Смотрите обе руки и локти с двух ракурсов и в движении. Результаты и модели сохраняйте локально.

## C2-08

В Production откройте «Парные движения» сохранённого плана с контактом и нажмите «Проверить кисти без рендера». Проба занимает общий обработчик Blender. После завершения двигайте ползунок или нажимайте «К замечанию». Номера кадров глобальные, как в Blender. При изменении «Цели IK, мм» или «Прогиб, мм» отчёт скрывается. Выберите «Проверить связку» → «Открыть новую ревизию», затем повторите замер. Для CLI используйте python -B -m engine.production.run KEY hands SHOT --revision REV в окружении Studio, подставив ключ проекта, ID плана и текущую ревизию. Проба перезаписывает только свои файлы probe_SHOT.* в ревизии. Для ручной анимации работайте на копии.
