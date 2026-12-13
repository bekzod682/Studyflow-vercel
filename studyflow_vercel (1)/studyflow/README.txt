StudyFlow
=========

ЛОКАЛЬНЫЙ ЗАПУСК (файловая база studyflow.db)
  pip install -r requirements.txt
  python app.py        ->  http://127.0.0.1:5001
  Зарегистрируйтесь с логином armLEGEND_777 — вы станете владельцем (админом).

ДЕПЛОЙ НА VERCEL (нужна внешняя база Postgres: на Vercel нельзя хранить файл studyflow.db)
  1. Залейте эту папку в репозиторий GitHub (файлы лежат в корне: app.py, requirements.txt, public/, templates/ ...).
  2. На vercel.com: Add New → Project → выберите репозиторий → Deploy.
     Vercel сам определит Flask по файлу app.py и поставит пакеты из requirements.txt.
  3. Подключите базу: проект → Storage → Create Database → Neon (Postgres) → Connect Project.
     Vercel сам добавит переменные DATABASE_URL / POSTGRES_URL.
  4. Проект → Settings → Environment Variables: добавьте SECRET_KEY (любая длинная случайная строка).
  5. Deployments → Redeploy. Откройте сайт и зарегистрируйтесь как armLEGEND_777 — станете владельцем.
  Таблицы создаются сами при первом запуске. Картинки NFT хранятся в базе, а не на диске.
  Без DATABASE_URL сайт на Vercel запустится, но данные будут временными (вверху появится предупреждение).

КУРСЫ
  Слова: hsk1.py … hsk6.py, hsk_extra_*.py (китайский), lang_en.py, lang_es.py, lang_it.py, lang_fr.py;
  строка "слово|транскрипция|перевод" (китайский, английский) или "слово||перевод" (остальные) под "# Тема".
  Химия: chem_data.py. Настройки (токены за ответ, зачёт, комиссия биржи): начало app.py.
