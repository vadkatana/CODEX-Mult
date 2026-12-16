# C4-04 · продолжение работы LOCAL

**Если есть каталог задания**, начните с раздела 4. Сверьте его с текущей копией проекта до нового запуска. Если задания ещё нет, начните с раздела 1.

## 1. Состояние и зависимости

CLOUD подготовил инструменты в [Draft PR №8](https://github.com/vadkatana/CODEX-Mult/pull/8), ветка `codex/cloud-production-qa`. Его база — №7 на `1dafcd91d1148e657e4346ea9e590a5fe30e2f78`. Последняя точка **до** C4-04 — `07d0e6529f253aaa252fb905f87e9c6bafbf8950`. Для установки нужен коммит C4-04 с этим документом. Возьмите полный SHA из PR и сверьте с журналом. Оба PR остаются открытыми.

LOCAL сообщил об утверждённой R05 и работе в `codex/local-phase4-combat`. Ветка доступна только локально по состоянию на аудит. Следующая производственная проверка охватывает планы 07–11, 780 кадров при 30 кадр/с. Текущие файлы, сохранность правок, перенос кэша CapCut и свободное место проверяет LOCAL. Эталон не перезаписывать. Не удалять исходники при переносе. Все частные данные и временные файлы оставлять на R вне публикуемых путей.

Нужны Git с `merge-tree --write-tree` (2.38+), PowerShell 7, штатный Python Studio 3.11+ с NumPy, FastAPI, Pydantic и Uvicorn, Blender 5.2.1, FFmpeg и FFprobe. Для интерфейса используйте существующую сборку Studio. Новых пакетов, CUDA или внешних сервисов нет. Работать с одним Blender за раз. Ниже команды для одной сессии PowerShell 7. Укажите фактический корень LOCAL и новые имена соседних каталогов.

```powershell
$ErrorActionPreference = 'Stop'
$src = 'R:\ToonFactory'
$parent = Split-Path -Parent $src
$private = Join-Path $parent 'Toon-private'
$env:TEMP = $env:TMP = Join-Path $private 'temp'
New-Item -ItemType Directory -Force -Path $env:TEMP | Out-Null
$env:BLENDER_USER_RESOURCES = Join-Path $env:TEMP 'blender'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONUTF8 = '1'
git -C $src worktree list
git -C $src status --short --branch
git -C $src ls-remote origin refs/pull/8/head
$sha = Read-Host 'Сверенный полный SHA C4-04'
if ($sha -cnotmatch '^[a-f0-9]{40}$') { throw 'Проверьте SHA' }
$tools = Join-Path $parent ("Toon-tools-" + $sha.Substring(0,10))
$trial = Join-Path $parent ("Toon-integrate-" + $sha.Substring(0,10))
git -C $src fetch --no-tags --no-recurse-submodules --no-write-fetch-head origin $sha
if ($LASTEXITCODE) { throw 'Не удалось получить объект' }
if (!(Test-Path -LiteralPath $tools)) {
    git -C $src worktree add --detach $tools $sha
    if ($LASTEXITCODE) { throw 'Не удалось создать копию инструментов' }
}
if ((git -C $tools rev-parse HEAD) -ne $sha -or (git -C $tools status --porcelain)) {
    throw 'Проверьте копию инструментов'
}
git -C $tools log -1 --oneline
```

Эта копия нужна для запуска проверенных скриптов без переключения LOCAL. Сначала сохраните открытые изменения сцены в отдельной ревизии средствами Blender. Убедитесь в наличии проверенной копии рабочего материала. Только после этого закройте Blender для диагностики.

## 2. Проверить машину и ветки

```powershell
$raw = pwsh -NoProfile -File "$tools\setup\preflight.ps1" -LocalRoot $src -CloudSha $sha -OutputRoot $private -Frames 180 -ProbeGpu
$code = $LASTEXITCODE
$raw | Set-Content -Encoding utf8 "$private\preflight.json"
$check = ($raw -join [Environment]::NewLine) | ConvertFrom-Json
$check | ConvertTo-Json -Depth 8
if ($code -or !$check.ok) { throw 'Разберите blockers и revision до интеграции' }
$py = $check.python
$env:TOON_BLENDER = $check.blenderPath
$head = $check.revision.local
```

Сохраните preflight.json вместе с каталогом задания вне Git. Отчёт включает локальные пути. Проверьте фактический адаптер Blender и драйвер RX 580. При необходимости укажите `-PythonExe` и `-BlenderExe`. Win32_VideoController сообщает сведения драйвера. Контекст GPU ещё не подтверждает стабильность Eevee. Резерв предварительной проверки составляет 3 ГиБ плюс 16 МиБ на кадр. Место для резервных копий, звука, экспорта и других приложений учитывайте отдельно.

Список changes включает индекс, рабочие и неотслеживаемые файлы. Игнорируемые сцены в него не попадают. Сохраните изменения отдельно, проверьте копии и зафиксируйте только тщательно отобранный код локально. Не используйте массовое добавление файлов, очистку или сброс. Повторите проверку. Пересечение путей shared_paths требует просмотра даже при чистом пробном результате. При конфликтах, незавершённой операции Git, неполной истории или несовместимой базе подготовка заблокирована. Офлайн-проверка без опроса Windows доступна через `python -B setup/integration.py check <LOCAL> --cloud <SHA>`. Git вычисляет дерево в своей базе объектов, не переключая HEAD или индекс LOCAL.

## 3. Изолированная интеграция и откат

```powershell
& $py -B "$tools\setup\integration.py" prepare $src --cloud $sha --confirm-local $head --target $trial
if ($LASTEXITCODE) { throw 'Сохраните диагностику и не меняйте LOCAL' }
git -C $trial diff --cached --stat
git -C $trial -c core.whitespace=cr-at-eol diff --cached --check
if ($LASTEXITCODE) { throw 'Проверьте разницу' }
Set-Location -LiteralPath $trial
& $py -B setup/check_index.py
if ($LASTEXITCODE) { throw 'Не использовать непроверенный индекс' }
```

Получается отдельный detached worktree на зафиксированном LOCAL с подготовленной разницей в индексе. Игнорируемые сцены и установка LOCAL в него не копируются. Сценарий не создаёт коммит слияния, не делает push и не закрывает PR. Дальнейшие команды выполняйте из этой копии с интерпретатором исходной установки. Перед художественной работой сравните фактическое содержимое изменений. Сохранение интеграции в постоянной ветке решается отдельно после проверки.

Для отката вернитесь к исходной копии. Если нужно вернуть также пробное дерево к его исходному состоянию, выполните `& $py -B "$tools\setup\integration.py" rollback $trial`. Откат допустим только для записанного пути, исходного HEAD, неизменённого индекса и отсутствия новых файлов или правок. При отказе оставьте дерево с новой работой целиком. Удаления каталогов нет.

## 4. Точка продолжения агента

В новой сессии восстановите пути и окружение из начала раздела 1. Возьмите исходный SHA из revision.cloud сохранённого preflight.json, даже если №8 продвинулся. Восстановите переменную $trial по этому SHA. Повторный fetch не нужен. Проверьте текущую ветку и работающее дерево. Не повторяйте prepare при существующем trial. Для продолжения подставьте сохранённое имя job. Сведения о реальных путях и замечания автора храните только в локальном журнале.

```powershell
$check = Get-Content -Raw -Encoding utf8 "$private\preflight.json" | ConvertFrom-Json
$py = $check.python
$env:TOON_BLENDER = $check.blenderPath
Set-Location -LiteralPath $trial
$job = Join-Path $private 'qa-001'
if (Test-Path -LiteralPath "$job\session.json") {
    & $py -B -m engine.production.session $job status
    if ($LASTEXITCODE) { throw 'Проверьте контрольные суммы и активный процесс' }
}
```

Прочитайте last, checkpoint.done, checkpoint.next_action, changed, session.git и current_git. При смене исходников, контракта или драйверов проверки создайте новую ревизию задания. Для восстановления файла из snapshots возьмите SHA из checkpoint.files, сверьте через Get-FileHash и скопируйте под новым именем с исходным расширением. Зависимости вне .blend сохраняйте отдельно. Автоматический журнал не сохраняет несохранённое состояние Blender и не заменяет резервное копирование.

## 5. Проверить процесс без авторских файлов

Для первого запуска используйте этот полностью синтетический пример. Выберите новые каталоги. Для обычной производственной проверки замените scene и contract путями к сохранённой копии и локальному JSON по [INSPECTION.md](docs/coordination/INSPECTION.md). Привяжите реальные имена, границы планов, единицы, опоры и контактные окна. Для разных файлов выполняйте отдельные проходы. Стыки между файлами проверяются отдельно.

```powershell
$fixture = Join-Path $private 'test-780'
& $env:TOON_BLENDER -b --factory-startup --disable-autoexec --python-exit-code 1 -P tests/production/session_fixture.py -- $fixture
if ($LASTEXITCODE) { throw 'Не создана тестовая сцена' }
$scene = Join-Path $fixture 'test.blend'
$contract = Join-Path $fixture 'check.json'
& $py -B -m engine.production.session $job start $scene $contract --budget 2 --padding 0 --init-only
if ($LASTEXITCODE) { throw 'Проверьте новый каталог задания' }
& $py -B -m engine.production.session $job mark --done 'Сохранена тестовая сцена' --next 'Проверить окна после кадра 450' --snapshot $scene --snapshot $contract
if ($LASTEXITCODE) { throw 'Проверьте копии и свободное место' }
& $py -B -m engine.production.session $job resume --render
if ($LASTEXITCODE) { throw 'Проверьте события, STOP и логи' }
Get-Content -LiteralPath "$job\report.json" -Raw
```

Для реального материала начните с нового job и бюджета до 180 кадров с контекстом 6. Команда start без --init-only запускает инспектор. Добавление --render сразу запускает и выборочный проход. Для раздельного контроля сначала используйте resume без --render и прочитайте selection.json. Если статус no_windows, проверьте разметку. Для рендера нужны упакованная сцена без внешних библиотек, Eevee 1280×720, 30 кадр/с и положительные номера кадров. Для другого профиля не меняйте эталон. Доступны standard и ultra. Один вызов планировщика ограничен 900 выбранными кадрами.

Во время работы сохраняются session.json, последовательные события в events, логи, inspection.json для Studio, selection.json, report.json и проверенные PNG в preview. Повторная команда resume --render пропускает готовые кадры. Для мягкой остановки создайте пустой файл STOP в job. Blender проверяет его между кадрами, уже начатый кадр может завершиться. После остановки и устранения причины переименуйте STOP. Перед возобновлением убедитесь, что предыдущий Blender завершён. Перед передачей смены повторите mark с фактическим результатом, замечаниями и следующим действием. Явные --snapshot копируются по SHA-256 с проверкой содержимого и повторным использованием одинаковых копий.

## 6. Длинные пробы и критерии завершения

Отдельный путь movement.preview принимает таймлайн 1…9999 при 30 кадр/с. Сохраняются формат четырёхзначных PNG и исходные ограничения профилей. Для длинного дубля передайте номера кадров, например `-- "$private\draft-001" draft 450 451 780` после `-P engine/movement/preview.py`. Для полного диапазона длиннее 450 кадров требуется явное --all. При таком объёме работа идёт сериями до 120 кадров без постоянного кэша рендера. Не запускайте полный выпуск до проверки промежуточного результата. Для кодирования полного ряда через engine.movement.delivery нужны локальные tools/bin/ffmpeg и ffprobe, а также точный стереомикс 48 кГц. Не смешивайте этот кэш с шестизначными файлами quality.py.

Этап готов к использованию LOCAL, когда проверены совпадение SHA и неизменность исходной копии, отсутствие конфликтов, реальный GPU, резерв места, тестовые кадры 451 и 780 и повторный запуск без новых рендеров. Для просмотра движения в Production → Контроль дубля понадобится полное видео той же ревизии и inspection.json. Выбранные PNG подходят для диагностики отдельных поз. Разберите непросмотренные кадры missed, контакт, вес, реакцию окружения и монтаж сначала при 1×. Запишите итог и следующий шаг в mark. Художественное решение принимает автор. CLOUD проверил процесс на Linux с bpy 5.2.1 и программным OpenGL. Windows, RX 580 и закрытая постановка требуют локальной проверки.
