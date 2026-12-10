# Прогноз оттока абонентов

Проект оценивает риск ухода абонента в ближайшие 30 дней. Такой прогноз помогает определить, с кем из абонентов связаться в первую очередь при ограниченном бюджете на удержание. На входе используются синтетические записи о звонках, SMS и мобильном интернете (CDR). Конвейер проверяет и агрегирует эти записи, сравнивает логистическую регрессию со случайным лесом и сохраняет выбранную модель с результатами оценки.

В стандартном запуске признаки строятся по событиям, доступным на начало **30 ноября 2025 года**. Целевая переменная показывает, ушёл ли абонент в период с 30 ноября по 29 декабря включительно. Модель выбирается по Average Precision на валидационной выборке и оценивается на отдельной тестовой выборке. Порядок этапов показан в [архитектурной схеме](architecture.md).

## Быстрое демо без исходного архива

Для демо нужен запущенный Docker с Compose 2.24.4 или новее. Из корня репозитория:

```sh
docker compose -p telecom-churn-demo --env-file demo/compose.env -f docker-compose.yml -f compose.demo.yml up --build
```

Compose сам создаёт данные для 600 синтетических абонентов, запускает обучение и сохраняет результаты в PostgreSQL. Дождитесь сообщения `Saved pipeline results to PostgreSQL`, затем откройте [Telecom Churn в Grafana](http://localhost:3001/d/advmq9z/telecom-churn) и войдите как `admin` с паролем `telecom-demo`. В дашборде видны сравнение моделей, тестовая Average Precision и причины исключения записей. Архив результатов сохраняется в `artifacts/demo/result.zip`.

Метрики демо показывают, что цепочка работает на искусственных данных. Их не стоит сравнивать с метриками контрольного запуска ниже. Демо доступно только локально, использует отдельные контейнеры и тома и не читает `data/out.zip`. Не используйте демонстрационные пароли для основного запуска.

Для остановки нажмите Ctrl+C. Чтобы удалить контейнеры демо, выполните:

```sh
docker compose -p telecom-churn-demo --env-file demo/compose.env -f docker-compose.yml -f compose.demo.yml down
```

## Входные данные

Для полного запуска поместите архив с синтетическими данными в `data/out.zip`. Исходный архив и генератор хранятся отдельно от GitHub-репозитория.

Контрольный набор создан генератором синтетических телеком-данных TDG версии **1.0.0**, вариант **S**, seed **20260827**. Для повторной генерации выполните команды из каталога с пакетом `tdg`.

```powershell
python -m pip install numpy pandas
python -m tdg --level S --out ./out --seed 20260827
```

Упакуйте созданную папку `out` в `data/out.zip`, сохранив `out/` на верхнем уровне архива. Конвейер читает внутри неё суточные события `out/raw/cdr/`, паспорт набора `out/reference/passport.json` и разметку оттока `out/reference/churn_truth.csv`.

## Запуск через Docker Compose

Установите Git и Docker с Compose. На Windows запустите Docker Desktop. В PowerShell клонируйте проект:

```powershell
git clone https://github.com/Azammmat/telecom-churn-pipeline.git
cd telecom-churn-pipeline
```

Поместите исходный архив в `data/out.zip`. Если он хранится в другой папке, укажите путь командой `$env:DATASET_PATH = "C:\путь\к\out.zip"`. Рядом с `docker-compose.yml` создайте файл `.env` и замените каждое значение в примере своим паролем. Git игнорирует этот файл.

```dotenv
POSTGRES_PASSWORD=your_pipeline_db_password
GRAFANA_ADMIN_PASSWORD=your_grafana_login_password
GRAFANA_DB_PASSWORD=your_grafana_reader_password
```

Запустите все три сервиса из корня проекта:

```powershell
docker compose up --build
```

| Сервис | Назначение |
| --- | --- |
| `pipeline` | Обучает модели, формирует архив результатов и записывает метрики и статистику качества в PostgreSQL. |
| `db` | Хранит результаты в таблице `public.pipeline_results` базы `telecom`. Повторный запуск обновляет строку для той же даты среза. |
| `bi` | Загружает дашборд Grafana из репозитория и читает таблицу результатов от имени `grafana_reader`. |

Дождитесь сообщения `Saved pipeline results to PostgreSQL`. Во втором терминале проверьте состояние командой `docker compose ps -a`. При успешном прогоне `pipeline` завершается с кодом 0, PostgreSQL имеет статус `healthy`, а Grafana продолжает работать.

Откройте [дашборд Telecom Churn](http://localhost:3000/d/advmq9z/telecom-churn). Для входа используйте логин `admin` и значение `GRAFANA_ADMIN_PASSWORD`. Дашборд показывает тестовую Average Precision, сравнение моделей на валидации и счётчики качества CDR. Параметры сервисов описаны в [docker-compose.yml](docker-compose.yml).

Для завершения нажмите Ctrl+C в терминале с Compose. PostgreSQL и Grafana сохраняют данные в именованных томах.

## Получение готовой витрины через DVC

Для анализа уже построенной витрины скачайте `data/features.parquet` с Google Диска. Версия зафиксирована в [файле DVC](data/features.parquet.dvc). Для полного запуска пайплайна требуется исходный архив TDG из раздела «Входные данные».

В окружении Python установите DVC командой `python -m pip install dvc dvc-gdrive`. Если используете собственный OAuth-клиент, сохраните его параметры локально:

```powershell
python -m dvc remote modify --local gdrive gdrive_client_id "YOUR_CLIENT_ID"
python -m dvc remote modify --local gdrive gdrive_client_secret "YOUR_CLIENT_SECRET"
```

Выполните `python -m dvc pull data/features.parquet.dvc`. При первом входе выберите аккаунт Google с доступом к папке хранилища.

## Запуск через Python

Нужен Python 3.12. Из корня репозитория создайте виртуальное окружение, установите зависимости и запустите конвейер:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe pipeline.py
```

Альтернативный путь к архиву можно передать аргументом:

```powershell
.\.venv\Scripts\python.exe pipeline.py --archive "C:\путь\к\out.zip"
```

В [config.json](config.json) заданы дата прогноза, окна наблюдения, параметры моделей и путь вывода. По умолчанию обучение работает на CPU, журнал этапов выводится в терминал.

## Артефакты

При запуске через Python результат сохраняется в `artifacts/result.zip`. При запуске через Docker Compose архив появляется на хосте в `artifacts/docker/result.zip`. В обоих случаях архив содержит четыре файла.

| Файл | Содержимое |
| --- | --- |
| `features.parquet` | Ключ абонента, восемь признаков и метка оттока. Одна строка соответствует одному абоненту. |
| `model.joblib` | Выбранная обученная модель. Для логистической регрессии объект включает масштабирование признаков. |
| `metrics.json` | Метрики обеих моделей на валидации и итоговые метрики выбранной модели на тесте. |
| `data_quality.json` | Границы периодов, пропущенные суточные файлы, число прочитанных и принятых записей и итоговый размер выборки. |

### Результаты контрольного запуска

В выборку вошли **186 405 абонентов**. Обе модели оценивались на одной валидационной выборке.

| Модель | ROC-AUC на валидации | Average Precision на валидации |
|---|---:|---:|
| Логистическая регрессия | 0,6414 | 0,0865 |
| Случайный лес | 0,6474 | **0,1082** |

По Average Precision на валидации выбран случайный лес. На тестовой выборке он получил **ROC-AUC 0,6562** и **Average Precision 0,1068**.

## Тесты и GitHub Actions

Автоматический тест создаёт небольшой синтетический набор и проверяет разбор дат, обработку дубликатов и границу между признаками и прогнозом. Запустите его после установки зависимостей.

```powershell
.\.venv\Scripts\python.exe -m pip install pytest
.\.venv\Scripts\python.exe -m pytest -q tests/
```

При каждом push [GitHub Actions](.github/workflows/ci.yml) запускает тесты на Python 3.12. После успешных тестов workflow собирает Docker-образ пайплайна с тегом по SHA коммита.
