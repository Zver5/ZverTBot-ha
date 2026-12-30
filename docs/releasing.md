# Подготовка и публикация релизов

Релизы ZverTBot-ha формируются через Release Please. Для обычной разработки версия в manifest.json, .release-please-manifest.json и верхняя запись CHANGELOG.md вручную не меняются.

## Однократная настройка GitHub

В репозитории откройте **Settings → Secrets and variables → Actions → Repository secrets** и создайте secret:

- **Name:** RELEASE_PLEASE_TOKEN
- **Value:** Fine-grained Personal Access Token с доступом к этому репозиторию и разрешениями:
  - **Contents: Read and write**
  - **Pull requests: Read and write**

Workflow .github/workflows/release-please.yml использует этот токен для создания и обновления Release PR. Отдельный PAT нужен, чтобы события, вызванные Release Please, могли запускать CI; события, созданные стандартным GITHUB_TOKEN, обычно не запускают новые workflow.

Если secret отсутствует, workflow завершится с явной ошибкой и ссылкой на эту инструкцию.

## Conventional Commits

Заголовок каждого PR должен соответствовать Conventional Commits. После squash merge заголовок PR становится сообщением коммита в main, поэтому формулируйте его как понятное описание пользовательского результата.

| Тип | Назначение | Результат Release Please |
| --- | --- | --- |
| feat: | Новая функция | MINOR |
| fix: | Исправление ошибки или безопасности | PATCH |
| perf: | Улучшение производительности | PATCH |
| refactor: | Внутренний рефакторинг без изменения поведения | Обычно без bump |
| docs: | Документация | Без bump |
| revert: | Отмена предыдущего изменения | По анализу отменяемого изменения |
| test:, build:, ci:, chore: | Тесты и инфраструктура | Скрываются из публичного CHANGELOG |

Примеры:

- feat(sensor): Добавить сенсор резервного канала
- fix(ssh): Не раскрывать чувствительные данные в диагностике
- perf(recorder): Сократить объём атрибутов Recorder
- docs: Обновить руководство по настройке туннеля

Для несовместимого изменения используйте breaking-change marker, например feat! или fix!, и объясните последствия в описании PR.

## Процесс релиза

1. Обычные PR проходят проверки и объединяются в main через squash merge.
2. После обновления main Release Please анализирует Conventional Commits относительно последнего релизного тега.
3. Если накопились изменения, требующие выпуска, Release Please создаёт или обновляет Release PR.
4. В Release PR обновляются CHANGELOG.md, .release-please-manifest.json и версия в custom_components/zvertbotvps/manifest.json.
5. Для Release PR должны пройти проверки Hassfest, HACS и Python/dashboard tests.
6. После проверки Release PR объединяется.
7. Release Please создаёт тег формата vX.Y.Z и GitHub Release.

main не изменяется Release Please напрямую: подготовленные версия и CHANGELOG попадают в основную ветку через проверяемый Release PR.

## Проверка Release PR

Перед слиянием проверьте:

- версия соответствует Conventional Commits с момента последнего релиза;
- Git tag использует согласованный формат vX.Y.Z;
- compare URL начинается с фактического последнего опубликованного тега;
- CHANGELOG содержит только изменения после этого тега;
- manifest.json и .release-please-manifest.json содержат одну и ту же новую версию;
- CI завершился успешно.

Если Release PR содержит старую историю, неверную базовую версию или неправильный compare range, не объединяйте его. Сначала исправьте конфигурацию Release Please и добейтесь корректного обновления PR.

## Правила сопровождения

- Не редактируйте версию и верхнюю секцию CHANGELOG вручную для обычных изменений.
- Не переименовывайте заголовок PR в произвольный текст при squash merge.
- Заголовки должны отражать пользовательский эффект, поскольку они становятся основой истории релиза.
- Изменения только docs, test, ci, build и chore не должны искусственно создавать релиз.
- Существующая история CHANGELOG должна сохраняться; Release Please добавляет новые записи сверху.
- Тег и GitHub Release проверяйте после слияния Release PR. Сам факт успешного merge ещё не подтверждает публикацию релиза.
