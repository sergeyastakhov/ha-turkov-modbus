# Proposal

## Why

В Home Assistant уже есть интеграция `turkov` для облачного и локального HTTP-API Wi-Fi-модуля.
Она не работает с RS-485 Modbus и занимает домен `turkov`. Для локального опроса вентустановок
TURKOV по Modbus нужен отдельный домен `turkov_modbus` с собственной библиотекой протокола.

Первая версия интеграции читает телеметрию и диагностику. Управление не входит: способ записи и
предварительные условия для разных прошивок ещё не проверены на TURKOV. Это не даёт пользователю
получить сущность, которая выглядит рабочей, но пишет неверный регистр.

## What Changes

- Создаётся репозиторий `ha-turkov-modbus` с интеграцией `turkov_modbus` и версией `0.1.0`.
- Настройка через UI: Modbus RTU или Modbus TCP, параметры связи и адрес 1–247; заводские
  умолчания 9600 8N1, адрес 1; проверка связи чтением `VERSION`; reconfigure; без reauth.
- Интеграция использует общую интеграцию `modbus` ядра и библиотеку
  `turkov-modbus-library==0.1.0`; собственного соединения и разбора регистров нет.
- `DataUpdateCoordinator` читает типизированный снимок; сущности показывают температуру,
  влажность, загрязнение фильтра, токи, давления, положение клапана, расходы (2.14), состояние
  заслонок и диагностические признаки.
- Добавляются `diagnostics.py`, переводы `strings.json`/`translations/en.json`/`ru.json`,
  документация, CI, `quality_scale.yaml` с целевым Bronze.
- Управление (`switch`, `number`, `select`), запись регистров, `climate`, VAV-уставки и
  действия в изменение **не входят**. Для них потребуется отдельное изменение после живых опытов.
- Требования проверяются тестами с моками библиотеки и `pytest-homeassistant-custom-component`;
  живая проверка выполняется по плану `docs/live-check.md` после появления доступа к установке.

## Capabilities

### New Capabilities

- `turkov-modbus-setup`: мастер настройки, выбор транспорта, проверка связи, версия прошивки,
  уникальность записи, переконфигурация, загрузка и выгрузка.
- `turkov-modbus-telemetry`: read-only сущности телеметрии, их единицы, доступность и
  зависимость от профиля прошивки.
- `turkov-modbus-diagnostics`: сведения об устройстве, диагностический снимок и редактирование
  идентифицирующих значений.

### Modified Capabilities

Нет.

## Impact

- Новый репозиторий интеграции и запись в Marketplace; отдельный домен `turkov_modbus`, который
  не пересекается с `turkov`.
- Зависимость от `turkov-modbus-library==0.1.0`; настройка и опрос идут через интеграцию `modbus`
  Home Assistant.
- Применяются сквозные требования: `modbus-transport`, `modbus-setup`, `config-flow-errors`,
  `entity-availability`, `entity-identity`, `diagnostics`, `localization`,
  `marketplace-packaging`, `repository-checklist`, `dependency-and-test-stack`, `test-design`,
  `live-verification`.
- Закрываемые правила Quality Scale: `config-flow`, `config-flow-test-coverage`,
  `dependency-transparency`, `test-before-configure`, `test-before-setup`,
  `unique-config-entry`, `entity-unique-id`, `has-entity-name`, `runtime-data`,
  `appropriate-polling`, `docs-installation-instructions`, `docs-removal-instructions`,
  `brands`. Остальные правила и обоснования `exempt` — в `quality_scale.yaml`.
- Живые опыты влияют на достоверность единиц и состава сущностей; до них включён только
  read-only режим и нет записи в устройство.
