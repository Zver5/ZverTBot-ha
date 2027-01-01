## [1.4.0] - 2027-01-02

### Исправлено

- Исправлена ошибка сериализации схем Config Flow и Options Flow в Home Assistant: проверка HTTP(S)-адреса status endpoint выполняется в обработчике формы, а не через несериализуемый callable в Voluptuous schema.
- Добавлена полевая ошибка с переводами для недопустимых URL; небезопасные схемы отклоняются до сетевого запроса.
- Полный URL status endpoint больше не публикуется в атрибутах сенсора, чтобы не раскрывать токены и другие данные из query string.

### Документация

- Обновлена архитектурная схема в `docs/images/arch.png` и ссылка на неё в README.

### Тесты

- Удалены три повторно объявленные тестовые функции нормализации NaiveProxy. Ранее Python оставлял только последние определения, из-за чего первые определения не попадали в pytest collection.
- Добавлен аудит тестового набора с описанием ограничений текущих проверок и приоритетным планом улучшения: runtime-тесты Config Flow, изоляция Home Assistant stubs, матрица необязательных VPN-сервисов, фиксация тестовых зависимостей и Ruff в CI.
- Добавлены реальные сценарии Config Flow и Options Flow через Home Assistant Flow Manager, включая проверку сериализации схемы, генерацию SSH-ключа, обработку неверного URL и сохранение настроек.

## [1.5.0](https://github.com/Zver5/ZverTBot-ha/compare/v1.4.0...v1.5.0) (2027-01-01)


### Добавлено

* add Hysteria 2 client support (1.3.5) ([831ccfa](https://github.com/Zver5/ZverTBot-ha/commit/831ccfa91dec14e79bb5d1f83bec1e36d5e834ef))
* add multi-server dashboard v4 ([42e372d](https://github.com/Zver5/ZverTBot-ha/commit/42e372d6f7825762dfc6eb209d20224ef5959b1e))
* add NaiveProxy entities and metadata ([81e3d73](https://github.com/Zver5/ZverTBot-ha/commit/81e3d737534a1fa1258ade29d8db788ea58e40cb))
* add VPS connection diagnostics ([7577bec](https://github.com/Zver5/ZverTBot-ha/commit/7577bec0c8585f4cf372da8bf0a0492648a2b76e))
* improve VPS connection controls and diagnostics ([8f286ed](https://github.com/Zver5/ZverTBot-ha/commit/8f286edf0815a7913e9067d2426cfcc362593175))
* improve VPS diagnostics and refresh state ([0ff187e](https://github.com/Zver5/ZverTBot-ha/commit/0ff187eec281fa22cbf2b5acf1db100d1e46ef42))
* separate VPS and HA data age sensors ([707057f](https://github.com/Zver5/ZverTBot-ha/commit/707057f1e9eec45b14278cfc2f47d82f62fc622d))


### Исправлено

* harden VPS integration diagnostics and entities ([ac4ed8a](https://github.com/Zver5/ZverTBot-ha/commit/ac4ed8aa247676026d0a21d9169ec06c3538d3c1))
* improve config flow error diagnostics ([91559af](https://github.com/Zver5/ZverTBot-ha/commit/91559af543480d5c86a42e47705c3995c353b4ea))
* keep connection diagnostics available during outages ([#5](https://github.com/Zver5/ZverTBot-ha/issues/5)) ([76f0c48](https://github.com/Zver5/ZverTBot-ha/commit/76f0c48c8aeee8e2c59758ae312b33440db2e1e2))
* make Config Flow schemas serializable ([f7cf993](https://github.com/Zver5/ZverTBot-ha/commit/f7cf9930a6ace4434ec22ebeef11920eb7b2e458))
* **manifest:** satisfy HACS requirements ([89d7a95](https://github.com/Zver5/ZverTBot-ha/commit/89d7a951bbae08873cf942a8fde451221ae36192))
* **manifest:** sort hassfest dependencies ([46330b8](https://github.com/Zver5/ZverTBot-ha/commit/46330b85597ead7a1f1cc6c8e310719e5e207dd0))
* prevent blocking SSH key inspection in event loop ([3f69e89](https://github.com/Zver5/ZverTBot-ha/commit/3f69e89541d1b2e22318982ff2fdf0f7d8eae4eb))
* **release:** use a valid release branch component name ([#18](https://github.com/Zver5/ZverTBot-ha/issues/18)) ([0aba11f](https://github.com/Zver5/ZverTBot-ha/commit/0aba11fad3c75414eb76cea1710a3937e8dfec83))
* **release:** использовать существующую схему тегов ([#25](https://github.com/Zver5/ZverTBot-ha/issues/25)) ([3e56d92](https://github.com/Zver5/ZverTBot-ha/commit/3e56d92223c3d140733dbaf5b30c54f39d2ca9b9))
* remove redundant HA data age sensor ([fedf382](https://github.com/Zver5/ZverTBot-ha/commit/fedf382ca4ad6e43c9c779fc8d6fbb22f7225a79))
* repair direct SSH setup flow ([141eb72](https://github.com/Zver5/ZverTBot-ha/commit/141eb72f7f7ed22cc7d4381e5f7bb2a7da70a88d))
* repair direct SSH setup flow ([6ca5fff](https://github.com/Zver5/ZverTBot-ha/commit/6ca5fff2a8d9041fc200484975c0a20f4ac0c86c))
* resolve SSH blocking I/O and diagnostics redaction ([ac8ebff](https://github.com/Zver5/ZverTBot-ha/commit/ac8ebffac2d7bf3c077c2a58f2db64c331e4374c))
* restore connection test and isolate server clients ([ea6ebe5](https://github.com/Zver5/ZverTBot-ha/commit/ea6ebe509df9216b11d3ff32d80835289cac1286))
* satisfy hassfest setup requirements ([789f6ad](https://github.com/Zver5/ZverTBot-ha/commit/789f6adc243d1439b3c0d01e0b5548bb8df2a82d))
* **sensor:** безопасно обрабатывать некорректные значения VPN-трафика ([#19](https://github.com/Zver5/ZverTBot-ha/issues/19)) ([c196891](https://github.com/Zver5/ZverTBot-ha/commit/c196891b1031ece62e9a2ab722d7b439e5de0992))
* **setup:** загружать интеграцию при недоступном VPS ([#20](https://github.com/Zver5/ZverTBot-ha/issues/20)) ([51915ae](https://github.com/Zver5/ZverTBot-ha/commit/51915aeda09f763bee5afd227a8627bd825fe279))
* **ssh:** improve connection error logging ([f3b40d5](https://github.com/Zver5/ZverTBot-ha/commit/f3b40d5002635249c81faf3fcc17c559151debf2))
* use config entry name for VPS device ([a4203c4](https://github.com/Zver5/ZverTBot-ha/commit/a4203c45894b805810c45b658e2c19a46536b310))


### Документация

* **changelog:** привести порядок и категории CHANGELOG к единому стилю ([#31](https://github.com/Zver5/ZverTBot-ha/issues/31)) ([3c0d7bd](https://github.com/Zver5/ZverTBot-ha/commit/3c0d7bdc7b5cd7f0b1c1a41b7b8992b9d8762dbb))
* finalize changelog for v1.3.0 ([e7e079e](https://github.com/Zver5/ZverTBot-ha/commit/e7e079ea3b5eac98da40b1a8644ca36a7b12e5fd))
* redesign ZverTBot-ha architecture diagram ([62b6597](https://github.com/Zver5/ZverTBot-ha/commit/62b6597ba02ad7d845ee8b895062b5dd7749c55b))
* **release:** complete 1.3.9 changelog ([dc5aaf7](https://github.com/Zver5/ZverTBot-ha/commit/dc5aaf7e1207217bf56c305dcc1a1626a2c767b5))
* update architecture and dashboard images ([57208cc](https://github.com/Zver5/ZverTBot-ha/commit/57208cc65059111d8b24c274fa4d6b1a249ca395))
* update architecture diagram image ([437df8a](https://github.com/Zver5/ZverTBot-ha/commit/437df8a19d057154ffb5823ded42fbf9524c025b))
* полностью обновить документацию ZverTBot-ha ([#24](https://github.com/Zver5/ZverTBot-ha/issues/24)) ([40b8104](https://github.com/Zver5/ZverTBot-ha/commit/40b810434d18a355e5df932f142d55e4e6b5d90d))

## [1.3.10](https://github.com/Zver5/ZverTBot-ha/compare/v1.3.9...v1.3.10) (2027-01-01)


### Исправлено

* improve config flow error diagnostics ([91559af](https://github.com/Zver5/ZverTBot-ha/commit/91559af543480d5c86a42e47705c3995c353b4ea))


### Документация

* redesign ZverTBot-ha architecture diagram ([62b6597](https://github.com/Zver5/ZverTBot-ha/commit/62b6597ba02ad7d845ee8b895062b5dd7749c55b))

## [1.3.9] - 2026-12-30

### Security

- Изолирован запуск системного OpenSSH: пользовательская конфигурация SSH, agent, forwarding, proxy-команды и multiplexing не влияют на подключение интеграции.
- Для SSH-процесса отключён stdin; удалённая команда ограничена чтением локального status endpoint VPS.

### Added

- Добавлены регрессионные тесты для некорректных значений VPN-трафика.
- Расширены проверки изоляции SSH-клиента и загрузки интеграции при недоступном VPS.

### Changed

- Полностью переработан README: описаны возможности, установка, оба режима подключения и Dashboard V4.
- Добавлены отдельные руководства по архитектуре, настройке, сущностям, Dashboard, диагностике, разработке, обслуживанию и выпуску релизов.
- Добавлена актуальная архитектурная схема и обновлены русская и английская локализации.

### Fixed

- Парсер VPN-трафика безопасно обрабатывает некорректные, отрицательные, логические и не конечные значения, не прерывая обновление сенсоров.
- Интеграция загружается даже при недоступном VPS: диагностические сущности подключения остаются доступны, а ошибка первого опроса сохраняется в координаторе.
- Динамические binary sensors корректно работают до получения первого успешного ответа VPS.
- Исправлена конфигурация Release Please: используется согласованный формат Git-тегов без имени компонента.

## [1.3.8] - 2026-12-30

### Security

- Устранена передача исходного payload VPS в диагностический экспорт; добавлена рекурсивная очистка чувствительных полей.
- Устранено раскрытие исходного текста SSH-ошибок в журналах и сообщениях интеграции.

### Added

- Диагностический binary sensor соединения остаётся доступным при сбоях координатора и показывает состояние последней попытки.
- Новые сервисы VPS автоматически получают binary sensors без перезагрузки интеграции.
- Добавлен runtime smoke test на Home Assistant Core: проверяются setup Config Entry, регистрация платформ и сущностей, а также корректная выгрузка.

### Changed

- Нормализация сохраняет неизвестные состояния вместо подмены их значением «выключено».
- Для NaiveProxy используется достоверный `users_count` из API; при отсутствии или некорректном значении количество остаётся неизвестным.
- Сокращено дублирование больших коллекций соединений и клиентов в атрибутах агрегатного сенсора Recorder.
- SSH-клиент определяется через окружение Home Assistant; ограничен размер ответа статуса.

### Fixed

- Усилена проверка URL status endpoint и диапазона SSH-порта в Config Flow.
- Исправлено сохранение и восстановление пути существующего SSH-ключа при редактировании параметров.

## [1.3.7] - 2026-12-22

### Added

- Добавлена поддержка пользователей NaiveProxy: отдельный сенсор количества пользователей с атрибутами списка, порта, TLS и состояния службы.

### Changed

- Обновлена документация интеграции для поддержки NaiveProxy.

### Fixed

- Обработаны некорректные и неполные данные NaiveProxy без нарушения обновления остальных сенсоров.

## [1.3.6] - 2026-12-19

### Fixed

- Исправлено отображение IP-клиентов AmneziaWG: внутренний адрес теперь показывается отдельно от внешнего адреса подключения.

### Added

- Добавлена классификация причин ошибок подключения VPS для более понятной диагностики.
- Расширена диагностика этапов DNS, TCP, SSH host key, handshake, авторизации, выполнения команды и обработки ответа.
- В атрибутах соединения доступны этап сбоя, код причины, время последней попытки и сбоя, число последовательных ошибок.
- Повторяющиеся ошибки одного типа не засоряют журнал: повторная запись выполняется при смене причины и далее с интервалом в пять неудачных попыток.
- В диагностическом экспорте доступны безопасные коды и этапы ошибок без раскрытия исходного текста SSH-ошибки.

### Changed

- В журнале Home Assistant ошибки подключения сопровождаются стабильным кодом причины и типом исключения.
- Оставлена только панель Dashboard V4; регистрация и поддержка старой панели удалены.
- Обновлена документация и основной скриншот панели.

## [1.3.5] - 2026-12-12

### Added

- Добавлена поддержка клиентов Hysteria 2 в нормализации статуса VPS.
- Добавлен отдельный сенсор количества клиентов Hysteria с атрибутами клиентов.
- Добавлено отображение клиентов Hysteria в панелях Dashboard.
- Добавлена поддержка как вложенного `hysteria.clients`, так и переходного `hysteria_clients`.
- Добавлены регрессионные тесты нормализации и сенсора Hysteria.


## [1.3.4] - 2026-11-22

### Security

- Removed raw connection error text from public diagnostics to prevent SSH host/IP disclosure.
- Excluded AWG, Xray and connection client collections from diagnostics.
- Added redaction coverage for client names, emails, display IPs and GeoIP fields.
- Added regression tests for sensitive diagnostic data.


## [1.3.3] - 2026-11-15

### Added

- Добавлена новая версия панели Dashboard V4 с поддержкой нескольких VPS.
- Добавлено автоматическое обнаружение сущностей каждого сервера по `entry_id` и ролям.
- Добавлено раздельное отображение статистики, состояния соединения и клиентских счётчиков для каждого VPS.
- Добавлено управление обновлением и переподключением отдельно для каждого сервера.
- Предыдущая версия панели ранее сохранялась для обратной совместимости.

## [1.3.2] - 2026-11-15

### Fixed

- Устранён blocking I/O при проверке наличия SSH-ключей в Config Flow и Options Flow: файловые операции выполняются в executor.
- Устранён blocking I/O при формировании сведений о SSH-ключе в Options Flow.
- Исправлена маскировка диагностических данных: SSH username скрывается, IP-адрес удалён из заголовка диагностики.
- Удалены IP-адрес, имя пользователя и путь к SSH-ключу из логирования проверки соединения.

## [1.3.1] - 2026-10-06

### Fixed

- Исправлен blocking I/O в сенсоре `VPS SSH Key`: чтение SSH-ключа, файловой метаинформации и вызов `ssh-keygen` теперь выполняются вне event loop Home Assistant.
- Исправлено обновление атрибутов SSH-ключа: сенсор использует кэшированные данные вместо синхронных файловых операций при каждом обновлении состояния.
- Добавлены регрессионные тесты, предотвращающие возврат blocking I/O в свойства сенсора.

# Changelog

## [1.3.0] - 2026-10-06

### Added

- Добавлены кнопки ручного обновления состояния VPS и принудительного переподключения.
- Добавлен расширенный статус соединения с VPS: текущее состояние, последняя успешная проверка, количество последовательных ошибок и время следующей попытки.
- Добавлена информация об используемом SSH-ключе: путь, наличие ключа, fingerprint, время изменения и права доступа.
- Добавлена информация о способе подключения, хосте, пользователе и порте в диагностические атрибуты.
- Добавлена расширенная диагностика ошибок подключения и более понятные сообщения вместо общего `Unknown error occurred`.
- Добавлено дополнительное логирование неожиданных ошибок Config Flow, Options Flow и операций подключения.
- Добавлены регрессионные тесты для изменения способа подключения существующей записи.

### Fixed

- Исправлена ошибка `Unknown error occurred` при выборе «Создать SSH-подключение» для уже существующего подключения.
- Исправлен вызов некорректного метода SSH-схемы в Options Flow.
- Исправлено переключение существующего подключения на SSH без попытки создать дублирующую Config Entry.
- Улучшена обработка отсутствующего каталога `/config/ssh` при работе с SSH-ключами.
- Исправлено определение возраста данных VPS: `VPS Status Age` теперь рассчитывается по времени `updated_at`, переданному самим VPS.
- Исправлено ручное обновление состояния VPS: кнопка Refresh использует принудительное обновление координатора, а Reconnect сбрасывает задержку повторных подключений.

## 1.2.7
- test: cover additional diagnostics redaction fields

## 1.2.6

- Улучшено логирование ошибок прямого SSH-подключения к VPS.
- Ошибки SSH-команды теперь явно записываются в журнал Home Assistant с указанием хоста, порта и кода завершения.
- Добавлено логирование некорректного JSON и структуры ответа VPS.
- Ошибки SSH при проверке подключения теперь дополнительно фиксируются на уровне Config Flow.

## 1.2.5

- Fixed direct SSH connection setup in the Options Flow.
- Restored SSH connection validation for existing and newly generated keys.
- Direct SSH setup now correctly validates the selected SSH key and VPS status endpoint.

## 1.2.4

- Fixed SSH connection setup in the Options Flow.
- Added existing SSH key selection for direct SSH connections.
- Added optional Ed25519 SSH key generation flow.
- Direct SSH setup now validates the selected key only after the key source is chosen.


Все заметные изменения проекта документируются в этом файле.

## [1.2.3] - 2026-09-18

### Changed

- Уточнены названия способов подключения: «Использовать существующий туннель» и «Создать SSH-подключение».
- Улучшены описания обоих способов подключения в мастере настройки и настройках интеграции.
- Уточнено описание SSH-подключения: IP-адрес VPS, SSH-порт и пользователь указываются на текущем шаге, а выбор или создание SSH-ключа выполняется на следующем шаге.
- Обновлены русская и английская локализации.

## [1.2.2] - 2026-09-16

### Added

- Добавлена диагностика состояния соединения с VPS.
- Добавлены состояния соединения `connected`, `failed`, `paused` и `unknown`.
- Добавлены сведения о времени последнего успешного подключения, количестве последовательных ошибок и следующей попытке.
- Добавлена диагностическая информация Home Assistant для анализа проблем подключения.
- Добавлен binary sensor состояния подключения.
- Добавлена реальная проверка SSH-соединения при настройке интеграции.
- Добавлена обработка ручной проверки подключения без изменения состояния основного координатора.

### Changed

- SSH-подключения защищены задержкой повторных попыток после ошибки, чтобы не создавать частые подключения к VPS.
- Canonical endpoint статистики используется через `/vps-status.json`.
- Исправлена совместимость `CONFIG_SCHEMA` с актуальным API Home Assistant 2026.9.x.
- Улучшена обработка ошибок SSH и HTTP при получении статистики.
- Обновлена документация по диагностике и способам подключения.

### Fixed

- Исправлена ошибка загрузки интеграции в Home Assistant 2026.9.x, возникавшая из-за передачи функции вместо результата `config_entry_only_config_schema()`.
- Исправлена обработка ошибок соединения при проверке SSH.

## [1.2.0] - 2026-09-16

### Added

- Добавлена встроенная Lovelace-панель ZverTBot VPS.
- JavaScript панели автоматически подключается через Home Assistant frontend.
- JavaScript панели автоматически регистрируется Home Assistant.

### Changed

- Регистрация custom element панели стала безопасной при повторной загрузке JavaScript.

## [1.1.0] - 2026-09-14

### Added

- Добавлена поддержка Home Assistant Diagnostics.
- Диагностические данные автоматически очищаются от чувствительных значений.
- Добавлены тесты очистки чувствительных данных в diagnostics.
- Добавлен `@Zver5` в `codeowners`.

### Changed

- Удалено динамическое создание отдельных sensor entities для каждого AWG/Xray-клиента.
- Подробные данные клиентов теперь предоставляются через агрегированные AWG/Xray-сущности.
- Обновление списка клиентов больше не приводит к накоплению устаревших entities.
- Добавлено удаление старых клиентских entities из Entity Registry при настройке записи интеграции.
- Binary sensors сервисов получили device class `running`.
- Генерация нового SSH-ключа корректно создаёт отсутствующий каталог `/config/ssh`.
- Ошибки создания SSH-ключа логируются без раскрытия подробностей в UI.
- Усилен тест генерации SSH-ключа для вложенного пути.

### Fixed

- Исправлена обработка отсутствующего каталога для автоматически создаваемых SSH-ключей.
- Снижена вероятность накопления устаревших клиентских entities после изменения состава VPN-клиентов.

## [1.0.0] - 2026-09-13

- Первый опубликованный релиз ZverTBot VPS для Home Assistant.
