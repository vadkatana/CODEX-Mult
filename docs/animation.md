# Phase 4.1 · Движение Story V2

[Сравнение с v0.4.0](media/motion_compare.mp4) · [Лаборатория](../stories/animation_lab.json) · [Контрольная история](../stories/tram_41.json) · [Проверки](phase41_report.md)

## Как включить

Добавьте в нужную сцену **`"locomotion": {}`**. Старые JSON без этого поля и без новых команд идут прежним путём. Для V1 по-прежнему действуют исходные действия и 24 FPS. Обычная сцена V2 может выглядеть так.

```json
{
  "location": "animation_lab", "length": 150, "cast": {"max": [0, 5, 0]},
  "locomotion": {"start": 8, "change": 12, "brake": 10, "turn": 6},
  "actions": [
    {"actor":"max","do":"walk","at":6,"end":45,"to":[0,1.5]},
    {"actor":"max","do":"run","at":46,"end":88,"to":[0,-6.5]},
    {"actor":"max","do":"turn","at":89,"end":113,"angle":90},
    {"actor":"max","do":"brisk","at":114,"end":146,"to":[4,-6.5]}
  ],
  "cameras": [{"at":1,"actor":"max","type":"track","angle":48,"span":15}]
}
```

- `to` задаёт конец траектории на плоскости XY, 0° направлено к −Y, 90° к +X. FPS, длительность и расстояние определяют среднюю скорость. Выбирайте подходящий шаг. Для героя ориентиры при 30 FPS составляют около 3 единиц/с для `walk`, 4 для `brisk`, 7 для `run` и 10 для `sprint`. Новые команды `brisk` и `sprint` также включают обработку для всей сцены.
- Чтобы ускориться без новой постановки ног, начните следующее перемещение того же актёра на кадре `end + 1`. Фаза не сбрасывается при склейке. Для остановки оставьте промежуток, для резкой смены направления задайте `turn` с относительным углом. Знак определяет сторону. Для 180° дайте примерно 36 кадров. Окно поворота управляет разгоном и замедлением поворота корпуса.
- `start`, `change`, `brake`, `turn` — окна в кадрах от 1 до 120. По умолчанию в 30 FPS это 7, 10, 9 и 5. В конце сцены бег сохраняет скорость, ходьба завершается приставным шагом. `through: true` сохраняет движение, `false` завершает его. Следующая сцена начинается с собственного `cast`.
- `talk`, `point` и реакции накладываются на цикл. У `reach` параметр `point` задаёт цель конца кисти в мировых координатах, `side` выбирает руку, `blend` управляет весом IK. Захват и физика предметов остаются задачей постановки. Прыжок, падение на колено, подъём, сидение, вставание и боевые реакции используют библиотеку Studio. Не накладывайте их на ходьбу. Для нового варианта движения меняйте JSON.
- `animation_lab` — плоская площадка с разметкой в единицах сцены. Обычный Director использует камеры JSON. Скрипт проверки показывает один и тот же запечённый Action синхронно с трёх направлений, фиксированных относительно сцены. В развороте вид со спины ожидаем. Разметка следует за перемещением камеры, боковое покачивание таза остаётся видимым.

## Воспроизведение на Windows

Из корня после bootstrap и активации. Используйте PowerShell 7. Все результаты записываются под `projects`. Для новой серии после ручных изменений используйте свежий каталог ревизии. Штатный FAST использует четыре сэмпла. На диагностической площадке для трёх проекций subdivision ограничен первым уровнем только в памяти, без сохранения сцены. Для постановки фильма используются исходные настройки.

```powershell
. ./scripts/activate.ps1
python -B setup/verify.py
python -B tests/studio/validate.py
python -B tests/cinema/contracts.py
$bl = $env:TOON_BLENDER
& $bl -b --factory-startup --disable-autoexec --python-exit-code 1 -P setup/check_blends.py
& $bl -b --factory-startup --disable-autoexec --python-exit-code 1 -P tests/cinema/locomotion.py
& $bl -b --factory-startup --disable-autoexec --python-exit-code 1 -P tests/cinema/legacy_motion.py
$story = 'stories/animation_lab.json'
python -B director.py validate $story
python -B director.py shots $story
python -B director.py audio $story
python -B director.py build $story
$lab = (python -B director.py status $story)[0]
& $bl -b "$lab/scene.blend" --python-exit-code 1 -P scripts/lab.py -- 30 95 105 145 179 208 296 360
& $bl -b "$lab/scene.blend" --python-exit-code 1 -P tests/cinema/contacts.py -- max:1:88 max:89:130 max:131:166 max:167:189 max:190:225 max:226:270 max:271:330 max:331:390
& $bl -b --factory-startup --python-exit-code 1 -P tests/cinema/continuity.py -- "$lab/scene.blend"
```

Просмотрите `lab_preview` и `checks.json`, затем запустите серию. У немой лаборатории нет зависимости от Silero и Rhubarb. Файл `lab/times.csv` хранит секунды на кадр. Прерывание — файл `cancel` в ревизии, после его удаления повтор команды пропустит уже записанные кадры.

```powershell
& $bl -b "$lab/scene.blend" --python-exit-code 1 -P scripts/lab.py --
python -B scripts/motion_media.py $lab
python -B tests/cinema/media.py $lab
```

В `review` лежат общий ролик и семь фрагментов из [таблицы интервалов](../tests/cinema/review.json). Покадровые подписи L/R показывают состояние левой и правой туфли. «Отрыв» и «касание» отмечают границы интервалов опоры решателя. «Полёт» выводится по результатам измерения сеток обеих подошв. Поэтому до запуска `motion_media.py` обязателен проход `contacts.py` для всех показываемых интервалов. Он сохраняет `support.json` рядом со сценой.

## Контрольная пересборка

Для обычной истории используйте [стандартные команды](cinema.md). Для строгого A/B ниже исходный монтаж, анимация рта, объекты и оптика берутся непосредственно из прежнего blend. Реплики не синтезируются повторно. Проверяется совпадение планов и сценариев с исключением нового id и включения `locomotion`. Рабочий каталог `comparison` отделён от штатных кадров и звука. Повторно открывайте уже созданную копию, скрипт отказывается заменять её.

```powershell
$story = 'stories/tram_41.json'
python -B director.py shots $story
$project = (python -B director.py status $story)[0]
$ref = 'assets/animations/tram_v2.blend'
& $bl -b $ref --python-exit-code 1 -P scripts/compare_motion.py -- stories/tram_v2.json $project
$job = "$project/comparison"
$scene = "$job/comparison.blend"
& $bl -b $scene --python-exit-code 1 -P tests/cinema/rig.py
& $bl -b $ref --python-exit-code 1 -P tests/cinema/contacts.py -- --baseline max:1:48 max:45:58 max:257:300 nika:257:300
& $bl -b $scene --python-exit-code 1 -P tests/cinema/contacts.py -- max:1:48 max:45:58 max:257:300 nika:257:300
& $bl -b --factory-startup --python-exit-code 1 -P tests/cinema/continuity.py -- $ref $scene
& $bl -b $scene --python-exit-code 1 -P engine/cinema/render.py -- $job preview 39,280,290,297
```

После просмотра проб последовательно выполните следующие команды.

```powershell
& $bl -b $scene --python-exit-code 1 -P engine/cinema/render.py -- $job rerender 257,300
& $bl -b $scene --python-exit-code 1 -P engine/cinema/render.py -- $job rerender 1,58
python -B scripts/motion_media.py $job
python -B tests/cinema/media.py $job
```

`after.mp4` хранит 300 кадров H.264 без потерь после перевода новых кадров в YUV420p. Для просмотра в обычном проигрывателе используйте `before_after.mp4`. В нём обе версии идут синхронно с общей исходной AAC. Короткий `motion_compare.mp4` содержит только изменённые интервалы без разрезанных реплик. Все пути рассчитываются относительно корня проекта. На Linux нужны Blender 5.2.1, Python с NumPy, FFmpeg с libass и FFprobe в PATH. Переменные `TOON_BLENDER` и `TOON_PYTHON` выбирают исполняемые файлы. PowerShell, SAPI и Windows-установщик для проверок движения не нужны.

## Проверка на Linux

При установленном Blender 5.2.1 в PATH используйте Bash из корня проекта. Для отдельной установки передайте в `TOON_BLENDER` полный путь к исполняемому файлу нужной версии. Команды ниже собирают сцену и восемь пробных кадров лаборатории без голосовых моделей.

```bash
export TOON_BLENDER="$(command -v blender)"
export TOON_PYTHON="$(command -v python3)"
story=stories/animation_lab.json
python3 -B director.py validate "$story"
python3 -B director.py shots "$story"
python3 -B director.py audio "$story"
python3 -B director.py build "$story"
lab=$(python3 -B director.py status "$story" | sed -n '1p')
"$TOON_BLENDER" -b "$lab/scene.blend" --python-exit-code 1 -P scripts/lab.py -- 30 95 105 145 179 208 296 360
"$TOON_BLENDER" -b "$lab/scene.blend" --python-exit-code 1 -P tests/cinema/contacts.py -- max:1:88 max:89:130 max:131:166 max:167:189 max:190:225 max:226:270 max:271:330 max:331:390
```

Для полной серии запустите `scripts/lab.py` с пустым списком кадров после `--`. Затем выполните `python3 -B scripts/motion_media.py "$lab"` и `python3 -B tests/cinema/media.py "$lab"`. Для сверки «Трамвая» используйте тот же порядок, что и на Windows, заменив `& $bl` на `"$TOON_BLENDER"`. Сравнение использует готовую озвучку из эталона.

## Источник и права

Использованы три записи Carnegie Mellon Graphics Lab Motion Capture Database. Конвертация Bruce Hahne, MotionBuilder-friendly BVH, выпуск 2010, READMEFIRST v1.1 от 26.06.2010. [Снимок источника](https://github.com/una-dinosauria/cmu-mocap/tree/09a07f54f3bbb58797325f009282d0b2048a2871) · [условия, раздел USAGE RIGHTS](https://github.com/una-dinosauria/cmu-mocap/blob/09a07f54f3bbb58797325f009282d0b2048a2871/READMEFIRST.txt). В этом выпуске цитируется разрешение CMU на использование данных в исследовательских и коммерческих проектах во всём мире. Автор конвертации явно не вводит дополнительных ограничений. Это основание для переноса на собственный риг, производных кривых и распространения результата. Сырые записи и чужая арматура не входят в проект. Эти условия относятся именно к выбранным данным.

> The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217.

| Файл в data | Движение | Касания при 120 Гц | SHA-256 исходных байтов |
|---|---|---|---|
| 002/02_01.bvh | шаг | L 2, R 69, L 136 | `cf56db43157acc3d200b3d4215523f54d354a8926bea67e1f6c8031bd335ba7e` |
| 002/02_03.bvh | бег | L 54, R 100, L 149 | `6f4d38b92b041221030de2e1058903e0f7a8fa08f9c6c9efabf7df9a128011ac` |
| 009/09_01.bvh | быстрый бег | R 40, L 84, R 127 | `90641ccca814b9d8d59f63576a548bb5612477364462d142a9f741268fbe3b78` |

Для просмотра и работы сети не требуется. Чтобы заново получить кривые, сохраните три оригинала без преобразования переводов строк в `temp/cmu` под именами файлов без вложенных директорий. В отдельном пустом процессе Blender запустите команду ниже. Импортёр проверит SHA-256 до чтения BVH. Для другого материала отдельно проверьте лицензию, имена костей, позу, частоту и метки контакта в `TAKES` и `MAP`. Mixamo, ActorCore, Quaternius и внешние плагины в сборке не использованы, никаких прав на их распространение этот отчёт не предполагает.

```powershell
& $bl -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/capture.py -- temp/cmu temp/strides.json
Get-FileHash catalog/strides.json, temp/strides.json
& $bl -b --factory-startup --disable-autoexec --python-exit-code 1 -P tests/cinema/capture_formats.py -- temp/cmu
```

Последняя команда дополнительно прогоняет те же разрешённые записи через FBX. Сначала Blender запекает BVH во временный FBX с шагом в один отсчёт без упрощения. Затем встроенный импортёр читает файл без сдвига первого кадра. Тест сравнивает длительность, нормированную длину цикла, перемещение таза и все 19 вращений в каждом узле с поставляемым каталогом. Профиль FBX ожидает одну арматуру с равномерным масштабом, иерархию и имена CMU, 120 Гц и T-позу в кадре 1. Для собственного проверенного файла укажите в `TAKES` имя с расширением и его SHA-256. Тест не подтверждает совместимость с произвольным ригом FBX.

## Устройство

[Импорт](../scripts/capture.py) сверяет целевые связи костей и снимает изменения ориентации относительно T-позы в кадре 1. Blender переводит Y вверх в Z вверх, затем направление пробега выравнивается с −Y. Промежуточные звенья исходного рига включены в относительный поворот между ближайшими сопоставленными суставами. Начальная горизонтальная ось руки в T-позе переносится в направление сегмента, после чего решатель строит локальные вращения относительно собственной позы героя с опущенными руками.

| Источник | Герой |
|---|---|
| Hips / Spine / Spine1 | hips / spine / chest |
| Neck1 / Head | neck / head |
| Left/Right Shoulder / Arm / ForeArm / Hand | clavicle / upper_arm / forearm / hand с .L или .R |
| Left/Right UpLeg / Leg / Foot | thigh / shin / foot с .L или .R |

[Каталог](../catalog/strides.json) хранит длительность и длину полного цикла в длинах ноги. В каждой строке сначала XYZ остаточного смещения таза, затем локальные кватернионы WXYZ в порядке `parents`. Полуциклы нормализованы по ударам стоп. Для короткой дуги используется SLERP. Линейное перемещение вычитается при импорте. [Планировщик шага](../engine/cinema/stride.py) масштабирует остаточное движение длиной ноги, прибавляет перенос веса и строит траекторию по точкам JSON. Так не удваивается root motion. В переносе нога следует позе захвата, при приближении к опоре вес этой компоненты убывает до нуля. Перекат рассчитан по нижнему профилю туфли, включая обводку. Носок не имеет собственной кости.

[Ограничения](../engine/cinema/support.py) применяются после актёрских слоёв и перед записью ключей. Поворот таза компенсируется на позвоночнике, для обеих ног вычисляется общее допустимое понижение таза. Кости решаются в плоскости полюса с постоянными длинами. Кисти и локти могут следовать мировой цели. При сборке остаётся независимый Action каждой роли на риге героя. Данные захвата, пути к инструментам и обработчики проигрывания ему не нужны.
