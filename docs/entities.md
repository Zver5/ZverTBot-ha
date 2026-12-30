# Сущности Home Assistant

Интеграция создаёт сущности для одного устройства VPS. Entity ID ниже приведены как стандартные примеры для записи с именем **ZverTBot VPS**. Home Assistant может изменить entity ID после переименования или при наличии нескольких записей; ориентируйтесь также на имя и уникальный ID в реестре сущностей.

## Сенсоры

| Сущность (пример entity ID) | Назначение |
| --- | --- |
| sensor.zvertbot_vps_cpu_load | Загрузка CPU, % |
| sensor.zvertbot_vps_ram_used | Использование RAM, % |
| sensor.zvertbot_vps_disk_used | Использование диска, % |
| sensor.zvertbot_vps_disk_free | Свободное место, GB |
| sensor.zvertbot_vps_disk_used_space | Занятое место, GB |
| sensor.zvertbot_vps_disk_total_space | Общий объём диска, GB |
| sensor.zvertbot_vps_fail2ban_banned_now | Количество блокировок Fail2Ban сейчас |
| sensor.zvertbot_vps_fail2ban_banned_total | Общее число блокировок Fail2Ban |
| sensor.zvertbot_vps_all_stats | Сводка сервера, системы, служб, backup и Fail2Ban |
| sensor.zvertbot_vps_active_connections | Количество активных соединений; список в атрибуте |
| sensor.zvertbot_vps_awg_clients | Количество клиентов AmneziaWG; список в атрибуте |
| sensor.zvertbot_vps_xray_clients | Количество клиентов Xray/VLESS; список в атрибуте |
| sensor.zvertbot_vps_hysteria_clients | Количество клиентов Hysteria; список в атрибуте |
| sensor.zvertbot_vps_naiveproxy_clients | Число пользователей NaiveProxy и служебные атрибуты |
| sensor.zvertbot_vps_vpn_traffic | Общий VPN-трафик, GB |
| sensor.zvertbot_vps_backup_status | Состояние последнего backup |
| sensor.zvertbot_vps_backup_last | Время последнего backup |
| sensor.zvertbot_vps_backup_size | Размер последнего backup, MB |
| sensor.zvertbot_vps_backup_next | Время следующего backup |
| sensor.zvertbot_vps_stats_last_check | Timestamp из серверного status payload |
| sensor.zvertbot_vps_status_age | Возраст серверных данных, минуты |
| sensor.zvertbot_vps_connection_state | Состояние канала: unknown, connected, failed или paused |
| sensor.zvertbot_vps_connection_failures | Число последовательных ошибок подключения |
| sensor.zvertbot_vps_ssh_key | Состояние и метаданные SSH-ключа |

Некоторые значения могут быть пустыми или недоступными, если серверный endpoint не предоставляет соответствующее поле или ещё не было успешного опроса.

## Атрибуты агрегированных сенсоров

### VPS All Stats

Содержит сводные разделы:

- server
- system
- services
- backup
- fail2ban
- сокращённую сводку naiveproxy
- updated_at
- connection_mode

Большие и часто меняющиеся коллекции не дублируются в этом сенсоре. Они вынесены в отдельные сущности.

### Активные соединения

Сенсор активных соединений содержит список **connections** в атрибутах. Состав и поля списка определяются серверным API.

### AmneziaWG, Xray/VLESS и Hysteria

Сенсоры клиентов содержат массив **clients**. В зависимости от данных серверной стороны записи могут включать:

- имя клиента;
- назначенный внутренний IP;
- внешний или последний IP;
- Online/Offline и время последнего подключения;
- входящий и исходящий трафик;
- суммарный трафик;
- GeoIP, страну, город и ISP.

Наличие каждого поля зависит от VPN-протокола и серверного status payload.

### NaiveProxy

Сенсор NaiveProxy предоставляет атрибуты **users**, **clients**, **activity_mode**, **port**, **tls**, **status** и **traffic_supported**.

Пароли пользователей не передаются. Индивидуальная статистика трафика NaiveProxy не отображается, если серверный API не предоставляет её.

## Binary sensors

| Сущность | Значение |
| --- | --- |
| binary_sensor.zvertbot_vps_connection | on — канал подключён; off — ошибка или пауза; unknown — ещё нет результата проверки |
| Binary sensor службы | Отдельная сущность для каждой службы из status payload. Entity ID формируется Home Assistant из имени systemd unit; точное значение смотрите в реестре сущностей. |

Служебные binary sensors создаются по именам служб, присутствующим в status payload. Новые службы обнаруживаются при последующих обновлениях и добавляются динамически.

Binary sensor соединения остаётся доступным при сбоях опроса, чтобы состояние подключения можно было увидеть даже тогда, когда обычные сенсоры временно недоступны.

## Кнопки

| Кнопка | Действие |
| --- | --- |
| button.zvertbot_vps_refresh_vps | Немедленно запросить обновление данных |
| button.zvertbot_vps_reconnect_vps | Сбросить SSH backoff и немедленно повторить подключение |

Кнопка переподключения не перезапускает SSH-сервер или сетевой туннель. Она сбрасывает внутреннюю паузу повторных попыток интеграции и инициирует новый опрос.

## Служебные атрибуты панели

Некоторые сущности содержат атрибуты:

- **zvertbot_entry_id** — идентификатор записи интеграции;
- **zvertbot_role** — роль сущности для панели V4.

Панель использует эти значения для сопоставления сенсоров, кнопок и конкретной VPS.

## Удаление устаревших сущностей

В старых версиях интеграция могла создавать отдельную сущность на каждого AWG/Xray/Hysteria-клиента. Текущая модель использует агрегированные сенсоры. При загрузке платформа сенсоров удаляет известные legacy entity registry entries для AWG, Xray и Hysteria.
