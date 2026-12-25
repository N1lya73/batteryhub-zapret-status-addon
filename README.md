# Zapret Status для BatteryHub

Аддон для Windows-приложения **[BatteryHub v3.0](https://github.com/ferloom/Wireless-Device-Battery-Monitor)**, который показывает статус работы `zapret-discord-youtube` (`winws2.exe` / `winws.exe` и служба `zapret`) на панели задач и позволяет включать/выключать его одним кликом.

![Статус Zapret на панели задач](assets/taskbar.png)

## Скриншоты

| Включён | Выключен |
| :---: | :---: |
| ![Включён](assets/on.png) | ![Выключен](assets/off.png) |

<img src="assets/settings.png" alt="Настройки Статус Zapret в BatteryHub" width="650">

## Возможности
- Индикация состояния на панели задач с иконками замка (`E785` открытый — активен, `E72E` закрытый — остановлен) без запуска дочерних консольных процессов (`CreateToolhelp32Snapshot` + WinAPI `QueryServiceStatus`).
- Переключение службы `zapret` по клику на виджет (WinAPI `StartServiceW` / `ControlService` + автоматический fallback через `runas` при отсутствии прав).
- Настройки в интерфейсе BatteryHub:
  - **Интервал проверки** (`1`, `2`, `5`, `10` с).
  - **Показывать режим запуска** (`ON`/`OFF` или `SVC`/`BAT`).
- Локализация интерфейса настроек на русский язык (`zapret-status/lang/ru.txt`).

## Требования
- Windows 10 / 11
- Системный Python 3 (`python` должен запускаться из `PATH`, без сторонних `pip`-пакетов)
- Установленный **[BatteryHub v3.0](https://github.com/ferloom/Wireless-Device-Battery-Monitor)**
- Установленный **zapret-discord-youtube** (рекомендуется установка в виде Windows-службы `zapret` через `service.bat`)

## Установка
1. Скачайте или клонируйте репозиторий.
2. Откройте настройки **BatteryHub** → **Add-ons** → **Unofficial** → **From a file...**
3. Выберите файл `zapret-status/addon.json` и включите аддон.

## Переключение без окна UAC (`enable_no_uac.bat`)
По умолчанию Windows требует права администратора для запуска и остановки службы `zapret`. Чтобы клик по виджету срабатывал мгновенно и без запроса UAC:
1. Убедитесь, что служба `zapret` уже установлена.
2. Запустите `enable_no_uac.bat` (скрипт сам запросит права администратора и добавит вашему текущему пользователю права `RP/WP` на запуск и остановку службы `zapret`, сохраняя исходный SDDL).

> **Примечание:** `enable_no_uac.bat` намеренно не включён в `files` внутри `addon.json` и остаётся отдельным вспомогательным скриптом.

## Использование `.bat` вместо Windows-службы (`ZAPRET_DIR`)
Если вы запускаете `zapret` не через службу, а через `.bat`-файл:
- задайте системную или пользовательскую переменную окружения `ZAPRET_DIR` с путём к папке `zapret-discord-youtube` (например, `D:\zapret\zapret-discord-youtube-2.0.0`);
- если переменная `ZAPRET_DIR` не задана, аддон всё равно корректно работает в режиме Windows-службы `zapret`.

## Лицензия
[MIT](LICENSE)
