# AyuGram AI Plugins

Экспериментальный каталог для AyuGram / exteraGram. Версия ChatGPT Bridge 0.1.0. Синтаксис проверен, работа на устройстве ещё не подтверждена.

## Установка

1. Plugin Catalog → Add Repository → Git Repository.
2. Вставьте https://github.com/MrMcSnow/ayugram-ai-plugins.
3. Проверьте код, разрешите Unknown Sources для установки собственного плагина и установите ChatGPT Bridge.
4. На обычном текстовом сообщении выберите «ChatGPT — обработать».

## Обновление

Измените файл в plugins/, увеличьте __version__, запустите python build_index.py и отправьте оба изменённых файла в Git.

Плагин передаёт только выбранное сообщение после подтверждения. Не передавайте чужие сообщения без разрешения участников. Не публикуйте переписки или токены в Git. Если Android Share не работает с ChatGPT, используйте кнопку «Копировать». События создаются в ChatGPT после подтверждения, а не напрямую плагином. Fold и Flex Mode ещё не протестированы.

Спецификация: https://plugins.exteragram.app/docs/plugin-repositories
