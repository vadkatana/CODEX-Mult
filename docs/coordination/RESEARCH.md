# Исследование и решение по правам · 14 декабря 2026

Проверены опубликованные README и файлы лицензий GitHub. Лицензия кода, весов, съёмки, обучающего набора, производного результата и право перепаковать исходник — отдельные решения. Перед выпуском фиксировать версию, URL, хеш, разрешение на коммерческую переработку, требования к титрам, согласие исполнителя и отдельно распространение. Неизвестные права блокируют автоматическое включение. Для видео проверять также права на изображение человека. Закрытые данные остаются локально.

## Движение и актёрская игра

* [CMU](https://mocap.cs.cmu.edu/) используется существующим [адаптером](../animation.md). Хеши трёх записей, заявленный источник и кредит NSF уже зафиксированы. Повторно читать сырьё только локально. Не переносить вывод о правах на произвольный BVH из зеркала.
* [FreeMoCap](https://github.com/freemocap/freemocap) и [аддон](https://github.com/freemocap/freemocap_blender_addon) AGPL-3.0. Многокамерная съёмка для перекрытий предпочтительнее одной камеры. Проверять калибровку, согласие, условия моделей и экспорт отдельным файлом. [FreeClipMoCap](https://github.com/rnsfh/FreeClipMoCap) GPL-3.0-or-later, Windows и Blender 5.2, MediaPipe и OpenCV. Автор предупреждает об отчётах использования Google. Не устанавливать скрыто. [FlowHMR](https://github.com/flowhmr/flowhmr) Apache-2.0 относится к коду, требуется отдельная проверка весов и производных HY. Одно видео не даёт надёжной глубины контакта.
* [Webaverse](https://github.com/webaverse/blender-retargeter) — выделенный ретаргетер, последняя активность 2022. [Rokoko](https://github.com/Rokoko/rokoko-studio-live-blender) поддерживается активнее. Оба LICENSE.md определены как LGPL-3.0, ориентироваться на файл лицензии, отдельно учитывать условия сервиса. Не переносить старый API Actions напрямую в Blender 5.2. Сравнивать относительные повороты, ориентацию кистей, замыкание цикла и контакт стоп. Для нового рига пробовать Rigify на дубликате с независимым слоем IK, для лица — выражения и направление взгляда на существующих shape keys.
* [Motion-Matching](https://github.com/orangeduck/Motion-Matching) и [GenoViewPython](https://github.com/orangeduck/GenoViewPython-MotionMatching) MIT. Изучать поиск по будущей траектории, позе и скорости стоп. [LAFAN1](https://github.com/ubisoft/ubisoft-laforge-animation-dataset) CC BY-NC-ND 4.0, [resolved и Geno](https://github.com/orangeduck/lafan1-resolved) также непригодны для коммерческой библиотеки. Для трёх циклов выгоднее явная фаза, SLERP и опора. Для парной анимации нужны общая метка времени, цель в координатах мира и независимая реакция второго актёра. Переход через NLA сам по себе контакт не гарантирует.
* [HY-Motion](https://github.com/Tencent-Hunyuan/HY-Motion-1.0) по README требует минимум 26 ГБ VRAM для 1B или 24 ГБ для Lite без дополнительной LLM. [License.txt](https://github.com/Tencent-Hunyuan/HY-Motion-1.0/blob/main/License.txt) §§1, 4–5 исключает ЕС, Великобританию и Южную Корею, в том числе для Output. Не принимать в международный выпуск. [MDM](https://github.com/GuyTevet/motion-diffusion-model) и [MotionGPT](https://github.com/OpenMotionLab/MotionGPT) — исследовательские прототипы. До проверки прав на используемые веса, SMPL и данные не подключать. Никаких обязательных сервисов или CUDA.

## Персонажи, среда, кадр и звук

* [TripoSR](https://github.com/VAST-AI-Research/TripoSR) декларирует MIT для кода и весов. Изображение с одной стороны не определяет профиль и топологию суставов. Использовать только как заготовку после сверки с модельным листом. [TRELLIS](https://github.com/microsoft/TRELLIS) требует отдельной проверки компонентов и GPU. Авторский риг, кисти и мимика остаются основой.
* [Poly Haven API](https://github.com/Poly-Haven/Public-API) сообщает о CC0 для ассетов и обязательном кредите Powered by Poly Haven при использовании live API. [Аддон](https://github.com/Poly-Haven/polyhavenassets) GPL-3.0. [Kenney](https://github.com/KenneyNL/Starter-Kit-3D-Platformer) разделяет MIT для кода и CC0 для моделей и SFX. Кандидат для проверки импорта. [Khronos](https://github.com/KhronosGroup/glTF-Sample-Assets) требует проверки каждой модели. Для улиц применять повторное использование мешей, план кварталов и привязки реквизита с постоянными ID. Сначала собственный план без внешних карт. Выбирать разрешение текстур по дистанции, не менять материал во всех экземплярах при локальной правке.
* [BlenderProc](https://github.com/DLR-RM/BlenderProc) GPL-3.0 полезен для проверки видимости и разнообразия камер, случайные позы камеры не задают драматургии. Сохранять ось и последовательность реакций в Director. [OpenTimelineIO](https://github.com/AcademySoftwareFoundation/OpenTimelineIO) Apache-2.0 подходит для точных границ планов и маркеров без декодирования тяжёлых файлов. Из моделей допускать только проверяемое предложение плана через Studio, исключить произвольный Python.
* Для массы объектов и транспорта выбирать встроенный Bullet, для ткани и волос локальный кэш Blender с привязкой к ревизии. Разрушение и частицы хранить после события между склейками, дым и огонь включать после проверки расхода памяти. Для пыли и волн сначала оценить стилизованный композитинг. Eevee, инстансы, предварительный просмотр малыми окнами, контроль памяти и температуры сохраняются.
* [AudioCraft](https://github.com/facebookresearch/audiocraft) MIT для кода, CC BY-NC 4.0 для указанных весов. Исключить их из выпуска. Для импульсов опоры, среды и музыки использовать имеющиеся синтез, шины и стемы с теми же номерами кадров, что у анимации.

## Не подтверждено

Прямые запросы из этой среды вернули HTTP 403 у [Mixamo](https://www.mixamo.com/), [FAQ Adobe](https://helpx.adobe.com/creative-cloud/faq/mixamo-faq.html), CMU, [Quaternius 1](https://quaternius.com/packs/universalanimationlibrary.html) и [2](https://quaternius.com/packs/universalanimationlibrary2.html), [Blender Studio](https://studio.blender.org/), [Extensions](https://extensions.blender.org/add-ons/rigify/), [Poly Haven](https://polyhaven.com/), [Hugging Face](https://huggingface.co/tencent/HY-Motion-1.0), arXiv и форумов Blender. Это ограничение доступа, не заключение о доступности сайтов. Различать бесплатные и расширенные издания пакетов. Повторить проверку первоисточников и производственных материалов отдельно. Запуск сторонних аддонов, нейросетей и проверка качества их результатов не выполнялись.

## TF2-004 · проверено по первичному файлу выпуска

[READMEFIRST.txt, USAGE RIGHTS](https://github.com/una-dinosauria/cmu-mocap/blob/09a07f54f3bbb58797325f009282d0b2048a2871/READMEFIRST.txt) прочитан для снимка 09a07f54. Разрешены коммерческие проекты по всему миру, автор конвертации Bruce Hahne дополнительных ограничений не ввёл. Сохранить благодарность из [animation.md](../animation.md). Загрузчик фиксирует ревизию, три пути и три хеша. Он не распространяет исходники в Git. Проверен также [GLB Kenney](https://github.com/KenneyNL/Starter-Kit-3D-Platformer/blob/3fa8a04b1c01ab23db43123d4ce814a34c3fc7f0/models/character.glb). У него четыре анимации, но нет требуемой иерархии коленей и локтей. Автоматическое применение на героях исключено.

## TF2-007 · модели декораций

В снимке 6927e3f7 проверены отдельные разделы Legal [Lantern](https://github.com/KhronosGroup/glTF-Sample-Assets/blob/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/Lantern/README.md), [WaterBottle](https://github.com/KhronosGroup/glTF-Sample-Assets/blob/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/WaterBottle/README.md) и [BoomBox](https://github.com/KhronosGroup/glTF-Sample-Assets/blob/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/BoomBox/README.md). Для каждой указана CC0 1.0, Microsoft. Используем несжатые файлы glTF-Binary. При изменении редакции повторить проверку. Публичный репозиторий содержит идентификаторы и хеши.

## TF2-013 · расширенная выборка

[Описания движений CMU](https://github.com/una-dinosauria/cmu-mocap/blob/09a07f54f3bbb58797325f009282d0b2048a2871/cmu-mocap-index-text.txt) сверены с позами при 120 Гц. Проверены 19 дополнительных BVH. В каталог вошли шесть новых циклов ходьбы и бега, прыжок, торможение, поворот, подъём со стула, посадка с подъёмом, потягивание, два приветствия и три эмоциональных реакции. 111_06 и 111_17 оставлены для отдельной работы с поверхностью и предметом. Категории основаны на описании и измеренной скорости. Например, для 16_55 измерено 4,89 длины ноги в секунду, поэтому запись run используется как вариант sprint. Датасет и условия те же, что в TF2-004. Лицензия на материалы каждого нового источника проверяется отдельно.

## TF2-014–016 · наблюдения на захвате

Поиск на девяти циклах решает задачу выбора нескольких смежных записей по скорости и позе без тяжёлого индекса. Запись жеста 111_37 снята из устойчивой позы, поэтому перенос сразу двух рук при ходьбе подавлял встречный мах. Сравнение с проходом без жеста показало пользу одностороннего переноса. Пальцы на этом риге имеют по одной управляемой фаланге. Их раскрытие задано отдельно. Результат нельзя переносить на контакт с предметом без контроля кистевого IK.

## C2-02 · Motion Library

Проверен текст USAGE RIGHTS того же [выпуска 2010](https://github.com/una-dinosauria/cmu-mocap/blob/09a07f54f3bbb58797325f009282d0b2048a2871/READMEFIRST.txt). На новые записи из него действуют те же условия CMU и конвертации Bruce Hahne. Кредит приведён в docs/animation.md. В Git публикуются только идентификаторы, описания, диапазоны и SHA-256. В 397 кандидатах 13 не прошли отбор загрузчика с ограничением 4 МиБ, 6 исключены из-за несоответствия описания, для 378 построены позы Blender. После проверки динамики, опор и повторов включены 367. Вторая роль парного захвата хранится отдельно. Термин «удар» обозначает движение в исходнике, физический контакт из этого не следует.

## C2-03 · проверка однокамерного захвата

Для короткого плана с одним исполнителем проверены FFmpeg, [MediaPipe 0.10.21](https://pypi.org/project/mediapipe/0.10.21/) Pose full и CPU XNNPACK. В дистрибутиве есть оба TFLite, SHA-256 проверяются в scripts/detect_pose.py до обработки. Код MediaPipe распространяется по Apache-2.0, NumPy по BSD-3-Clause, OpenCV 4.x по Apache-2.0 с отдельными условиями компонентов сборки. Сети не передаются в репозитории. Отдельные коммерческие условия весов независимо подтвердить не удалось. Флаг commercial в metadata относится к правам пользователя на видео. Захват остаётся техническим материалом до проверки моделей и источника, автоматического разрешения на выпуск нет.

FreeMoCap интересен для калиброванных нескольких камер, но восстановление глубины требует синхронных ракурсов. FreeClipMoCap и [MMPose](https://github.com/open-mmlab/mmpose) оставлены для сравнения по видимости и времени CPU. Лицензия кода не разрешает автоматически использование всех контрольных точек и тренировочных данных. Недоступные здесь внешние веса не тестировались. Для смены детектора нужны 33 точки в порядке MediaPipe, координаты XYZ от таза, проекции на квадратный кадр и оценка видимости. Второй трек, поворот камеры, сквозной трекинг при перекрытиях и истинная метрическая глубина пока не поддерживаются.

## C2-06 · подтверждение прав на GLB

Повторно проверен раздел Legal для каждого дополнения на зафиксированной версии KhronosGroup/glTF-Sample-Assets. Условия всех перечисленных частей — [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). В Git входят адреса и контрольные суммы. Установка загружает файлы напрямую у источника.

* [SheenChair](https://github.com/KhronosGroup/glTF-Sample-Assets/blob/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/SheenChair/README.md) — Wayfair, Eric Chadwick.
* [GlassVaseFlowers](https://github.com/KhronosGroup/glTF-Sample-Assets/blob/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/GlassVaseFlowers/README.md) — Eric Chadwick и Rico Cilliers.
* [ToyCar](https://github.com/KhronosGroup/glTF-Sample-Assets/blob/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/ToyCar/README.md) — Guido Odendahl и Eric Chadwick. Это реквизит. Для движения по улице применяется штатный транспорт Director.

Отложены AntiqueCamera из-за отдельных условий логотипа, а также TrafficCone, CommercialRefrigerator, ScatterPlant и другие смешанные наборы с CC BY до реализации передачи атрибуций в титры. Наличие текстуры Poly Haven под CC0 не снимает условий на остальную модель. Страница Kenney вернула HTTP 403. В лесной локации используются собственная процедурная геометрия и палитра проекта.

## C2-07 · поверхности кистей

Использованы штатные [BVHTree Blender](https://docs.blender.org/api/current/mathutils.bvhtree.html), evaluated depsgraph и группы hand, thumb, digit0–3 с весом выше 0,05. Проверены API в bpy 5.2.1 и [условия Blender Foundation](https://github.com/blender/blender/blob/main/COPYING) (GNU GPL). Вычисления на CPU, без новых расширений, весов или сетевых служб. Геометрия после модификаторов зависит от настроек viewport. Метод не обнаруживает полное вложение замкнутых объёмов без пересечения граней, коллизии между отсчётами и зазоры между рёбрами с точностью аналитического решателя.

## C2-09 · смена опоры

Сверен [контроллер Motion-Matching](https://github.com/orangeduck/Motion-Matching/blob/57b7250e0d34a4e456a34d47e24c2f05fdcc711e/controller.cpp#L773-L874) и [лицензия MIT](https://github.com/orangeduck/Motion-Matching/blob/57b7250e0d34a4e456a34d47e24c2f05fdcc711e/LICENSE). Контроллер сглаживает смену захвата и отпускает опору при выходе за радиус. В парном окне границы опоры заданы заранее. Сохранены собственные Track и ограничение длины ног, измерение скольжения переиспользовано из cinema.contact_review. Исходники и данные стороннего проекта не добавлялись.

## C3-01

Kenney явно выделяет модели и спрайты как CC0 в [City Builder](https://github.com/KenneyNL/Starter-Kit-City-Builder/blob/4535092b740b378b700efd9df9e27a631815b84a/README.md) и [Racing](https://github.com/KenneyNL/Starter-Kit-Racing/blob/2f2e5f2646dda89cb21d4e8539bab60c6e955dc8/README.md). Использованы только модели и палитры. Код наборов под MIT не переносился. URL, SHA-256 и высоты в catalog/city.json. Это стилизованный набор для среднего и дальнего плана. Доступ к api.polyhaven.com из этой среды вернул 403.

## C3-02

* По зеркалу Blender Studio Pipeline изучены [сборка планов](https://github.com/bpype/blender-studio-pipeline/blob/main/docs/artist-guide/shot-production/shot-assembly.md) и [готовность ригов](https://github.com/bpype/blender-studio-pipeline/blob/main/docs/artist-guide/shot-production/animation.md). Для передачи сохраняем границы в кадрах, привязку ролей и ассетов, раздельную проверку мимики и механики тела. Материалы фильмов не импортировались.
* [Cinemachine Group Framing](https://github.com/needle-mirror/com.unity.cinemachine/blob/master/Documentation~/CinemachineGroupFraming.md) учитывает размер группы изменением дистанции или зума. Unity Companion License ограничена проектами Unity. В Blender применено собственное правило отъезда при увеличении роста и удержания стороны оси, без переноса пакета.
* [CameraCtrl](https://github.com/hehao13/CameraCtrl) и [статья](https://arxiv.org/abs/2404.02101) рассматривают передачу траектории камеры в видеодиффузию. Код Apache-2.0, инструкция требует CUDA 11.7 и нескольких отдельных весов, включая загрузки Hugging Face. Для RX 580 не включали. Прав на веса по лицензии кода не предполагаем.
* [OctoRig Studio](https://github.com/Octonove/octorig-studio) публикует код MIT, примеры имеют отдельные условия. Совместимость скелета и зависимости ML для весов требуют отдельного теста. Используется имеющийся конвертер Studio и проверка одобренных ригов.
