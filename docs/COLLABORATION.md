# Работа вдвоём

Репозиторий [vadkatana/CODEX-Mult](https://github.com/vadkatana/CODEX-Mult) публичный. Закрытые материалы остаются у владельца. Текущие роли, задачи и порядок передачи собраны в [координации Toon Factory 2.0](coordination/PROJECT_STATE.md). Для совместной работы владелец приглашает личный GitHub-аккаунт друга в [Settings → Collaborators](https://github.com/vadkatana/CODEX-Mult/settings/access) через Add people. Друг принимает приглашение и использует свой GitHub и свой Codex. Не передавать аккаунт, токены или содержимое профиля Codex.

1. Клонировать по README, выполнить bootstrap. Один раз настроить свои git user.name и git user.email. Для email можно использовать личный адрес noreply из настроек GitHub.
2. Ветку задачи создавать от согласованного коммита из [HANDOFF](coordination/HANDOFF.md). Для независимого изменения уже выпущенной версии применим пример с main ниже.

```powershell
git switch main
git pull --ff-only origin main
git switch -c codex/animation-4-1
```

3. Владелец и друг работают в разных ветках. Документировать владельца редактируемого blend и задачу в PR. Один бинарный файл редактирует один человек. Для эксперимента создать assets/animations/<название>_v2.blend. Не сливать конфликтующие blend автоматически. Уточнить, какие Action или коллекции переносить, и использовать Append в копии.
4. Перед коммитом проверить изменения. Включать только нужные файлы по именам. Не включать сторонние референсы, локальные пути, токены, программы, веса, кадры, результаты тестов и кэши. Не обходить .gitignore через git add -f. Если меняется утверждённый ресурс, сохранить новую версию отдельно и явно согласовать обновление манифеста.
5. Выполнить тесты по README. Проверить git diff --cached --stat, git status и python -B setup/check_index.py. Записать коммит и отправить свою ветку.

```powershell
git commit -m "Improve locomotion transitions and test foot contacts"
git push -u origin codex/animation-4-1
```

6. Открыть pull request в согласованную базовую ветку. В описание включить назначение, изменённые модели и их происхождение, шаги воспроизведения, сравнение до/после и результаты тестов. Объединяет владелец после просмотра. Перед обновлением получить изменения через git fetch и проверить расхождения. Способ интеграции выбирает владелец. Не делать force push, не переписывать общую историю и не перемещать тег v0.4.0.
7. Для сравнения с базой клонировать отдельно через git clone --branch v0.4.0 --single-branch https://github.com/vadkatana/CODEX-Mult.git ToonFactory-baseline. Не вести новую разработку на detached HEAD.
