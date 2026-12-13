# Toon Factory · как сделать новый ролик

Скопируйте один абзац и допишите историю обычным языком. Кастинг можно оставить пробным.

> Сделай через Director Engine в R:\ToonFactory новую историю V2. Прочитай AGENTS.md, docs/PROJECT_STATE.md, catalog/cinema.json, catalog/studio.json и этот шаблон. Сохрани отдельный stories/<id>.json. Не пиши отдельный генератор. Сохрани дизайн героя. Сначала покажи список планов и раскадровку, затем собери FAST PREVIEW и проверь звук, виземы и камеры. Формат горизонтальный, 30 FPS. Голоса пробные. История — …

## Порядок работы для Codex

1. Сохранить новый id в нижнем регистре. Проверить, есть ли существующий ролик с тем же именем. Уточнения о драматургии переносить в JSON. В основе [каталог V2](../catalog/cinema.json), поверх [ресурсов V1](../catalog/studio.json). Образец [трамвай](../stories/tram_v2.json). Доступные ru_* лежат в [словаре голосов](../catalog/silero.json). Голоса Windows относятся только к старому формату.
2. Разбить историю на сцены и действия. Длительности сцен и метки задаются целыми кадрами с 1 включительно, отдельно в каждой сцене. duration — сумма length / fps. По умолчанию V2 берёт fast, 30 кадров/с, landscape. Для вертикального ролика задать orientation=portrait. Размер выводится из профиля. При смене профиля у копии скомпилированного story.json удалить resolution. Сцену 24 FPS не переводить в 30 простой сменой числа, пересчитать положения всех событий и проверить тайминг.
3. Оставить auto=true, сначала вызвать shots. Уточнить решения камерами из cameras. Для полного ручного списка выставить auto=false и начать с кадра 1. В новой ревизии смотреть plan.json, shots.json и shots.txt. В shots указаны глобальные кадры. Если ручной план стоит рядом с автоматическим, ручной получает приоритет.
4. Отдельно проверить audio, alignment.json, timings.json, затем board и checks.json. При ошибке длительности сначала удлинить окно, при необходимости изменить темп. Если в checks.framing есть предупреждения, посмотреть конкретные кадры. В движке нет автоматической гарантии отсутствия пересечений.
5. Собрать весь fast через render. Для standard или cinematic создать копию истории, изменить profile, снова проверить кадры. Full HD запускать после художественной проверки. Не перезаписывать ручные версии.

## Движение Phase 4.1

Добавьте в сцену `"locomotion": {}` для переноса движений CMU, фиксации опоры и согласования последовательных walk, brisk, run, sprint. Доступны поворот с переступанием и IK кисти. [Параметры, права, тестовая площадка и сравнение](animation.md). Старые задания работают без правок.

## Минимальный пример

```json
{
 "version":2,"id":"window_light","title":"Свет в окне","duration":4,"auto":true,
 "characters":{"one":{"preset":"hero","voice":"ru_roman","secondary":0.8}},
 "scenes":[{
  "location":"living_room","length":120,"cast":{"one":[0,0,8]},
  "lighting":{"scheme":"sunset","rim":1.1},
  "dialogue":[{"id":"listen","at":40,"end":105,"actor":"one","text":"Т+ы сл+ышишь?","importance":0.9}],
  "actions":[{"actor":"one","do":"talk","at":40,"end":80}],
  "emotions":[{"actor":"one","name":"doubt","at":32,"end":108}]
 }]
}
```

## Команды PowerShell 7

```powershell
Set-Location R:\ToonFactory
$story = 'stories/tram_v2.json'
python -B director.py validate $story
python -B director.py shots $story
python -B director.py audio $story
python -B director.py board $story
python -B director.py preview $story --frames 45,67,180,254
python -B director.py render $story
python -B director.py status $story
python -B director.py cancel $story
python -B director.py resume $story
python -B director.py rerender $story --scene 1
python -B director.py export $story
python -B director.py revoice $story --line run --voice ru_karina
python -B director.py revoice $story --line run --file assets/audio/qa_v2/run.mp3
python -B director.py revoice $story --line run
tools/voice/cpu/Scripts/python.exe engine/cinema/voice.py lab
tools/voice/cpu/Scripts/python.exe engine/cinema/voice.py scan
```

board собирает JPG и выборочные PNG, preview сохраняет только выбранные кадры. render рендерит последовательность PNG и экспортирует MP4. start и resume запускают фонового работника. После cancel дождаться снятия worker.lock. При возобновлении проверяются CRC, разрешение и окончание PNG. rerender заново рисует кадры указанной сцены по существующему blend. После правок истории код создаёт новую ревизию, в неё не переносятся старые PNG. revoice требует явного id, повышает take и создаёт отдельную аудиоревизию. Далее передайте выведенный каталог вместо $story, чтобы получить новые виземы и кадры. В исходном файле голос не меняется. Если нужно перейти с файла обратно к TTS, в новой истории заменить file на text.

## Поля V2

- Для персонажа задаются preset, voice и secondary от 0 до 2. Настройки речи на реплике перекрывают настройки роли. provider по умолчанию silero. Для текста использовать + перед ударной гласной, писать числа словами, сохранять ё. Пример «Зд+есь ещ+ё х+одят трамв+аи?». Словарь stress принимает пары вида {"замок":"зам+ок"}. Обработка омографов ручная. Вертикальная черта разделяет фразы с паузой pause_ms. speed 0.75–1.35 использует FFmpeg atempo. gain на реплике 0–3. intonation принимает natural, question, statement или emphasis и задаёт конечную пунктуацию. Изменения высоты тона нет. Вместо text допустим file в assets/audio, WAV или MP3. Для narration использовать audio с type=narrator, at, end, voice и text. Обычные звуковые эффекты audio.type=wav продолжают принимать PCM16 WAV.
- Сложность авторазбивки регулируют tempo 0.4–2, tension 0–1 на сцене. На реплике importance 0–1, listener — роль. Эмоция и активное движение влияют на масштаб. Алгоритм детерминированный, приоритеты эвристические. Короткие конкурирующие планы подавляются. Сценическое пространство задано как Z вверх, разворот 0 к −Y, 90 к +X.
- Камера принимает at, actor, type, angle, height, tilt, span, center, place, lens, aperture, speed, ease, amount, focus, from. center — мировая точка, place — нормализованное положение точки композиции от левого верхнего угла. span — ширина в единицах сцены, lens в мм. Уменьшение aperture размывает фон. rack переводит фокус с actor на focus. Для over, reverse и pov указать другого from. ease 0–1 интерполирует линейный и плавный ход. speed меняет темп пути, amount — размах для поддерживаемых движений.
- cut по умолчанию прямой. match наследует положение и угол, jump укрупняет масштаб, action привязывает границу к началу близкого действия. Для j_cut задайте at у начала реплики, изображение сменится на frames кадров позже. Для l_cut укажите at у конца реплики, изображение переключится раньше. Эти границы действуют внутри сцены. Проверять реальный конец звука в timings.json. whip использует парные движения. fade_in, fade_out, dip и dissolve выполняются при экспорте с сохранением длительности. Наплыв использует удержанный последний исходящий кадр. Рабочие PNG сохраняются до этих эффектов.
- lighting.scheme выбирает схему. key, fill, rim, practical и haze — множители 0–4. В ночной сцене рассеяние имитируют полупрозрачные карты, отражения — блики и запечённая процедурная поверхность. grade позволяет менять exposure, gamma, saturation и contrast. Последние два меняют палитру материалов. Включённый DOF опирается на позицию актёра. Объекты props задаются как [тип,x,y,z]. vehicles поддерживает tram и car с at, end, from и to из трёх координат. Выводить транспорт за границы кадра до выключения видимости.
- Для жеста reach задать point в мировых координатах, at, end, side. Кисть тянется к точке в пределах длины руки. Захват объекта нужно анимировать отдельно. Действия sit, stand, fall, rise и turn используют базовый решатель с дополнительным переносом массы. Падение заканчивается на одном колене. Сопоставление высоты сиденья, контактов и положения пальцев проверить визуально.

