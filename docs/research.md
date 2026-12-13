# Проверка открытых проектов
13.12.2026. Четыре публичных Git HEAD доступны. В third_party находятся частичные клоны без checkout. Из-за ошибок чтения blob при git restore отобранные файлы получены через raw.githubusercontent.com по SHA с префиксом review-. Проверялись лицензия корня, README, дерево примеров и отдельные исходники, без запуска. Проверка примеров ограничена структурой, описанием и кодом. Чужие ролики не воспроизводились. Это не готовые установки.

| Репозиторий | HEAD | Лицензия корня | Наблюдения |
|---|---|---|---|
| https://github.com/NurMohammadDuari/ricksclips-animation-skill | d90c1b9 | CC BY 4.0 | Пример lightning-spear, BOARD_BRIEF, EDIT_LIST. castsheet, face_sheet, gear_sheet выделяют проверки силуэта, лица, аксессуаров. Взята идея раздельных листов. |
| https://github.com/thuann-vn/claude-3d-animated-shorts | f5b4c4a | MIT | Three.js, stickrig.js с Mixamo, браузерный покадровый render.cjs, sheet.py. В комплекте upstream-2d. Внешние модели имеют собственные условия. |
| https://github.com/JosuaZxz/ricks-clip-skill | bb2fb2f | MIT | showcase-v5.1, Canvas2D toon.ts, Remotion render-stills, blender_render.py. Пропорция 3,5 головы расходится с листом героя. |
| https://github.com/zaikaman/ricksclips-style | eceaf89 | MIT | Пример Island With One Rule, rig.tsx с иерархией cut-out, camera.ts с привязкой крупности к персонажу. У нас цель камеры следует за тазом и поднимается к груди. |

Лицензии кода не распространяются автоматически на весь контент. Ничего из репозиториев не встроено. Не запускать загрузчики, внешние сценарии и хуки без отдельной проверки. Локальная сборка использует собственные скрипты, штатные средства Blender и FFmpeg как отдельный инструмент.

## Кандидаты
- [Blender Studio Human Base Meshes](https://www.blender.org/download/demo-files/) — набор CC0, кандидат для кистей. Для героя с крупной головой и скрытым одеждой торсом достаточно лёгкой геометрии по сечениям.
- [Rigify](https://docs.blender.org/manual/en/latest/addons/rigify/index.html) — генерация рига из метарига. Рассмотреть для ручного IK/FK, более сложных пальцев и контроллеров. Сейчас программная двухзвенная IK с записью FK не требует установки расширений.
- [Malt](https://github.com/bnpr/Malt) — отдельная среда NPR. Приоритет Eevee оставляет проект на стандартных нодах. Diffuse → Shader to RGB → Constant ColorRamp → Emission. Пороги 0,42 и 0,70. Для белой кожи визуально доминируют два тона. Один Sun без карт теней.
- Проверены варианты clean и inverted hull. Без контура у белой руки низкий контраст с фоном. Solidify после деформации и сглаживания, переворот нормалей и отсечение обратных граней дают управляемый силуэт. Толщина в единицах сцены, растёт в пикселях при наезде. Freestyle и Grease Pencil Line Art оставлены для отдельной проверки внутренних линий, их производительность здесь не измерялась.
