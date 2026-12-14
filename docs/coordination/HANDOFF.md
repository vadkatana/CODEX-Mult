# Передача Codex №1

В PowerShell из настроенного проекта. Сначала сравнить состояние с [журналом](PROJECT_STATE.md). Не переключать текущую ветку и не трогать локальные изменения. У каталога для обзора должен быть новый путь на том же диске.

```powershell
git status --short --branch
git ls-remote origin refs/heads/feature/legacy-production refs/heads/feature/toon-factory-v2
git fetch origin refs/heads/feature/toon-factory-v2
if ($LASTEXITCODE) { throw 'fetch' }
$sha = git rev-parse FETCH_HEAD
if ($sha -ne ((git ls-remote origin refs/heads/feature/toon-factory-v2) -split '\s+')[0]) { throw 'SHA' }
git log -8 --oneline $sha
git diff --stat 76332fe...$sha
$review = Join-Path (Split-Path -Parent $PWD.Path) ('Toon-review-' + $sha.Substring(0,10))
git worktree add --detach $review $sha
if ($LASTEXITCODE) { throw 'Use an unused folder' }
Set-Location $review
python -B tests/cinema/contracts.py
python -B tests/production/launchers.py
python -B tests/production/release.py
python -B setup/check_index.py
```

Для release нужны FFmpeg и FFprobe в PATH, для launchers — PowerShell. Если удалённая производственная ветка ушла вперёд, сравнить изменённые пути и договориться по пересечениям до интеграции. Не копировать в Git каталог production, кэш, видео, модели или рабочие данные. Не выполнять merge, reset, clean или принудительную отправку. Откат проверки — закрыть обзорную копию и вернуться в исходный каталог. Передать через TASKS номер изменения, версии, результаты QA и номера проблемных кадров без закрытых материалов.

## TF2-002

В корне обзорной копии запустите `pwsh -NoProfile -File ./setup-studio-v2.ps1`. При необходимости добавьте `-PythonExe путь_к_python.exe` и `-Wheelhouse каталог_с_whl` для автономной установки. CPython x64 3.11 или 3.12. Повторный запуск проверяет установленный пакет без сети. Bootstrap менять не требуется.

## TF2-003

После TF2-002 установите штатные зависимости Studio и пересоберите интерфейс (`npm run build` из studio/ui после npm ci). Из корня запустите `python -B tests/production/editorial.py`. Откройте копию Story V2 → JSON → Монтаж OTIO. Проверить планы и маркеры. Файл локальный и может содержать имена ролей. Внешний редактор должен поддерживать OTIO.
