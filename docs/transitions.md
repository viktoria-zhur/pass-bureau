# Состояния

| Код | Название | Описание |
|---|---|---|
| draft | Черновик | Заявка создана принимающим сотрудником и ещё не отправлена. |
| on_review | На проверке комплектности | Бюро пропусков проверяет полноту данных. |
| revision | На доработке | Заявка возвращена сотруднику для исправления. |
| on_check | На проверке | Параллельно проверяются посетитель и его документ. |
| on_approval | На согласовании | Служба безопасности согласует режимный или длительный доступ. |
| approved | Согласована | Доступ разрешён, ожидается прибытие посетителя. |
| issued | Пропуск выдан | Посетитель получил пропуск и находится на объекте. |
| completed | Визит завершён | Пропуск возвращён (конечное состояние). |
| rejected | Отказано | Проверка или согласование не пройдены (конечное состояние). |
| expired | Просрочена | Посетитель не прибыл в срок (конечное состояние). |
| cancelled | Отменена | Заявка отменена сотрудником (конечное состояние). |

# Таблица переходов

| Текущее | Действие | Роль | Условие | Новое |
|---|---|---|---|---|
| draft | submit | host | даты корректны | on_review |
| on_review | accept | bureau | — | on_check |
| on_review | return_for_revision | bureau | есть comment | revision |
| revision | submit | host | даты корректны | on_review |
| on_check | security_pass | security | security_result=pending и document_result=pending | on_check |
| on_check | security_pass | security | document_result=passed и (access_zone=restricted или дней>3) | on_approval |
| on_check | security_pass | security | document_result=passed, access_zone=general и дней≤3 | approved |
| on_check | security_pass | security | document_result=failed | rejected |
| on_check | document_pass | bureau | document_result=pending и security_result=pending | on_check |
| on_check | document_pass | bureau | security_result=passed и (access_zone=restricted или дней>3) | on_approval |
| on_check | document_pass | bureau | security_result=passed, access_zone=general и дней≤3 | approved |
| on_check | document_pass | bureau | security_result=failed | rejected |
| on_check | security_fail | security | document_result=pending, есть comment | on_check |
| on_check | security_fail | security | document_result≠pending, есть comment | rejected |
| on_check | document_fail | bureau | security_result=pending, есть comment | on_check |
| on_check | document_fail | bureau | security_result≠pending, есть comment | rejected |
| on_approval | approve | security | — | approved |
| on_approval | reject | security | есть comment | rejected |
| approved | issue | bureau | указан badge_number | issued |
| approved | expire | system | срок визита истёк | expired |
| issued | return_pass | bureau | — | completed |
| draft, revision, on_review, on_check, on_approval, approved | cancel | host | — | cancelled |
