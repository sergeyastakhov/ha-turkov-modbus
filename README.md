# TURKOV Modbus для Home Assistant

Интеграция локального опроса приточно-вытяжных установок TURKOV по Modbus RTU через общую
интеграцию `modbus` ядра Home Assistant.

**Статус:** репозиторий подготовлен, контракт проектируется. Установочный компонент, релиз и
публикация в каталоге ещё не выполнены. До реализации изменение находится в
[OpenSpec](openspec/changes/add-turkov-modbus-integration/proposal.md).

- Домен: `turkov_modbus`
- Репозиторий: `ha-turkov-modbus`
- Зависимость: `turkov-modbus-library`
- Область первой версии: прошивки **2.8–2.14**, только чтение.

Существующая интеграция [`alryaz/hass-turkov`](https://github.com/alryaz/hass-turkov) использует
HTTP/облачный API Wi-Fi-модуля и домен `turkov`; это другой транспорт и отдельная запись.

Лицензия: [MIT](LICENSE).
