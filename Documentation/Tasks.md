# Project Task Distribution — MTS_True_Tech

## Участники

| № | Имя |
|---|-----|
| 1 | Кирилл |
| 2 | Михаил |
| 3 | Эльдар |
| 4 | Арман |

---

## Role Definitions

| Роль | Назначение |
| --- | --- |
| **API Developer** | Завершение HTTP-слоя, маршрутизация, схемы, конфигурация |
| **Agent Engineer** | Улучшение оркестратора, компонентов, политик |
| **KB/DevOps Engineer** | Retrieval система, Docker, инфраструктура, метрики |
| **QA Engineer** | Тесты, валидация, smoke-тесты, документация |

---

## Master Task List

| Task | Complexity | Time Exp. | Area |
| --- | --- | --- | --- |
| 1. Расширить API схемы (расширенный контракт) | 3 | 2h | API |
| 2. Добавить обработку ошибок в routes_generate | 2 | 1h | API |
| 3. Завершить .env конфигурацию | 1 | 0.5h | API |
| 4. Улучшить RequestNormalizer | 3 | 2h | Agent |
| 5. Улучшить CodeGenerator (fallback логика) | 4 | 3h | Agent |
| 6. Расширить PromptBuilder с доп. правилами | 3 | 2h | Agent |
| 7. Улучшить Retriever (реальный indexing) | 5 | 4h | KB |
| 8. Создать kb/ingest.py | 4 | 3h | KB |
| 9. Настроить Docker оптимизацию | 3 | 2h | KB/DevOps |
| 10. Добавить логирование | 2 | 1.5h | KB/DevOps |
| 11. Создать UI (Streamlit demo) | 4 | 3h | KB/DevOps |
| 12. Расширить тесты (10+ сценариев) | 5 | 4h | QA |
| 13. Создать smoke-тесты | 3 | 2h | QA |
| 14. Обновить README | 2 | 1h | QA |
| 15. Добавить метрики (p95 latency, VRAM) | 3 | 2h | KB/DevOps |
| 16. Сессионное хранилище (Redis/файл) | 4 | 3h | KB/DevOps |

---

## Equitable Distribution

### Кирилл — API Developer
- **Tasks:** 1, 2, 3
- **Totals:**
  - Tasks: 3
  - Complexity Points: 6
  - Estimated Time: 3.5h

### Михаил — Agent Engineer  
- **Tasks:** 4, 5, 6
- **Totals:**
  - Tasks: 3
  - Complexity Points: 10
  - Estimated Time: 7h

### Эльдар — KB/DevOps Engineer
- **Tasks:** 7, 8, 9, 10, 11, 15, 16
- **Totals:**
  - Tasks: 7
  - Complexity Points: 25
  - Estimated Time: 17.5h

### Арман — QA Engineer
- **Tasks:** 12, 13, 14
- **Totals:**
  - Tasks: 3
  - Complexity Points: 10
  - Estimated Time: 7h

---

## Variance Check

| Metric | Кирилл | Михаил | Эльдар | Арман | Variance |
| --- | --- | --- | --- | --- | --- |
| Tasks | 3 | 3 | 7 | 3 | ±4 |
| Complexity | 6 | 10 | 25 | 10 | ±15 |
| Time (h) | 3.5 | 7 | 17.5 | 7 | ±10 |

