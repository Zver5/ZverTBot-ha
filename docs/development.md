# Разработка и проверка

## Структура проекта

~~~text
custom_components/zvertbotvps/
├── __init__.py          # setup, platforms, options flow и регистрация панели
├── config_flow.py       # мастер настройки и проверка соединения
├── const.py             # домен и значения по умолчанию
├── coordinator.py       # опрос, состояние соединения и retry policy
├── diagnostics.py       # безопасный диагностический экспорт
├── keygen.py            # генерация Ed25519-ключей
├── normalize.py         # нормализация status payload
├── ssh.py               # OpenSSH-клиент и чтение endpoint
├── sensor.py            # сенсоры и агрегированные коллекции
├── binary_sensor.py     # состояние соединения и служб
├── button.py            # обновление и переподключение
├── static/              # Lovelace-панель V4
└── translations/        # локализации ru/en

tests/                   # unit, config-flow, runtime и dashboard tests
examples/                # пример Lovelace Dashboard
docs/                    # пользовательская и проектная документация
~~~

## Локальная подготовка

Создайте виртуальное окружение и установите тестовые зависимости:

~~~bash
python -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install pytest pytest-homeassistant-custom-component
~~~

Для проверки JavaScript панели требуется Node.js 22 или совместимая актуальная версия.

## Проверки CI

Workflow Validate выполняет три группы проверок:

1. **Hassfest** — проверка структуры и метаданных интеграции Home Assistant.
2. **HACS** — проверка требований каталога HACS для категории integration.
3. **Python and dashboard tests** — runtime-тесты Home Assistant, полный набор pytest, compileall и node --check для панели V4.

Локально можно повторить ключевые команды:

~~~bash
python -m pytest -q -o asyncio_mode=auto tests/test_homeassistant_runtime.py
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p pytest_asyncio.plugin --ignore=tests/test_homeassistant_runtime.py
python -m compileall -q custom_components tests
node --check custom_components/zvertbotvps/static/zvertbot-panel-v4.js
git diff --check
~~~

Запускайте команды последовательно и дожидайтесь завершения каждой. Успешный compileall не заменяет pytest, а успешные Python-тесты не заменяют Hassfest и HACS.

## Аудит тестов

Текущий анализ покрытия, обнаруженные слабые места и рекомендуемый порядок улучшений приведены в [аудите тестов](testing-audit.md). Этот документ дополняет CI-команды ниже и обновляется вместе с изменениями тестовой инфраструктуры.

## Правила изменений

- Не изменяйте main напрямую. Создавайте отдельную ветку и Pull Request.
- Используйте заголовки PR в формате Conventional Commits; правила приведены в [releasing.md](releasing.md).
- Добавляйте или обновляйте тесты вместе с изменением поведения.
- При изменении config flow обновляйте обе локализации ru.json и en.json.
- При изменении сущностей обновляйте [справочник сущностей](entities.md) и связанные тесты.
- При изменении панели обновляйте [руководство Dashboard](dashboard.md) и тесты панели.
- Не добавляйте в тестовые фикстуры реальные приватные ключи, пароли, токены или персональные данные.
- Не меняйте версию manifest и CHANGELOG вручную для обычной разработки: релизные изменения готовит Release Please.

## Критерии готовности PR

Перед слиянием убедитесь, что:

- все проверки CI завершились, а не просто запустились;
- Hassfest, HACS и Python/dashboard tests имеют success;
- документация соответствует текущему коду;
- примеры YAML и entity ID перепроверены;
- в diff нет случайных бинарных файлов, секретов и generated artifacts.
