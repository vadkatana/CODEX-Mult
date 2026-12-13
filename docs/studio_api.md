# Локальный API и управление заданиями

PowerShell 7, рабочий каталог R:\ToonFactory. Базовые команды запускаются системным Python. Для NumPy и Blender API используется уже установленная поставка Blender 5.2, для сборки — tools/bin/ffmpeg.exe и ffprobe.exe. Дополнительный pip не требуется.

~~~powershell
Set-Location R:\ToonFactory
$env:PYTHONUTF8='1'
python -B director.py validate stories/tram.json
python -B director.py preview stories/tram.json --frames 17,54,104,144,177,223
python -B director.py render stories/tram.json
python -B director.py preview stories/relay.json --frames 24,42,76,108,119,135,150,192
python -B director.py render stories/relay.json
~~~

render занимает текущую консоль и по окончании вызывает экспорт. Для локального фонового задания доступна та же последовательность через start, status, cancel, resume. Перед новым запуском дождитесь освобождения worker.lock. Передавайте путь к уже созданной папке ревизии для адресации конкретного задания. Сценарий JSON в качестве аргумента выбирает ревизию по текущим исходникам.

~~~powershell
python -B director.py start stories/tram.json
python -B director.py status stories/tram.json
python -B director.py cancel stories/tram.json
python -B director.py resume stories/tram.json
python -B director.py export stories/tram.json
~~~

Дополнительные команды create, audio и build останавливаются на инициализации папки, сведении WAV и записи сцены соответственно. preview без --frames берёт один ранний кадр из каждого плана. Варианты с одинаковыми входными данными используют кэш. frames/ и previews/ разделены. Перед сохранением готового PNG проверяются разрешение и CRC. При обрыве повторный render проходит по серии и рендерит отсутствующие и повреждённые кадры. Один сборщик занимает одну ревизию. Одновременно запускать полные рендеры на одной RX 580 нежелательно.

## Вызов из Python
~~~python
from pathlib import Path
import director as studio

story = studio.load_story(Path('stories/tram.json'))
count = studio.validate_project(story)
job = studio.create_project(story)
studio.preview(job, '17,104,177')
pid = studio.start_render(job)
print(studio.progress(job))  # state, done, total
# studio.cancel(job)
# studio.resume(job)         # после cancelled
# studio.export_mp4(job)     # повторная сборка готовой серии
~~~

Состояния — created, audio, audio_ready, build, built, preview, preview_ready, render, cancelled, export, complete, failed. В status.json при ошибке пишется сообщение, логи процессов остаются в logs/. Отмена кооперативная, проверяется между этапами, кадрами сборки и рендера. Текущий рендер кадра, вызов TTS и FFmpeg не прерываются посередине. При аварийном завершении процесса возможен оставшийся worker.lock с PID. До снятия такой блокировки надо убедиться, что соответствующий процесс и дочерний Blender завершены.

## Границы API
Это локальный интерфейс для доверенного оператора. Нет HTTP, авторизации, планировщика нескольких машин, изоляции недоверенных заданий или лимитов общего дискового пространства. Не публиковать CLI в интернете напрямую. При изменении сценария, кода studio, каталога, подключаемого файла улицы, исходного персонажа или WAV создаётся отдельный каталог projects/<id>/<отпечаток>/. Внешние версии Blender, голосов и FFmpeg в отпечаток не включены. Изменения готового .blend вручную сохраняйте в отдельную копию. Сборка использует JSON в качестве источника данных.
