<div align="center">

# 🛡️ RedactKnife
### Local-First PII Scrubber & AI-Safe Anonymizer for Text, Logs, CSV & Excel.

[![Try Web Demo](https://img.shields.io/badge/Web_Demo-Try_Free_in_Browser-10b981?style=for-the-badge)](https://localknife-studio.github.io/redactknife/)
[![Download Desktop](https://img.shields.io/badge/Desktop_Pro-Windows_&_macOS-0ea5e9?style=for-the-badge)](https://polar.sh/localknife)
[![Zero Cloud](https://img.shields.io/badge/Privacy-100%25_Offline-6366f1?style=for-the-badge)](#)

**Need to send client tables or server logs to ChatGPT / Claude / Cursor without leaking PII or API keys?**  
RedactKnife masks sensitive data locally and restores real values in AI responses with reversible tokens.

</div>

---

## ⚡ Что умеет RedactKnife

* **🔄 Обратимая токенизация (`Reversible Tokens`):** Заменяет `ivan@company.ru` → `[EMAIL_001]`, `+7 (999) 123-45-67` → `[PHONE_001]`, `sk-...` → `[SECRET_001]` и сохраняет локальный `mapping.json`. После ответа ИИ восстанавливает реальные данные в 1 клик.
* **💳 Умная проверка карт (Алгоритм Луна):** Отличает номера банковских карт от обычных номеров заказов и артикулов.
* **📊 Пакетная очистка таблиц:** Маскирует выбранные колонки в CSV, Excel (`.xlsx`) и Parquet на движке Polars.
* **🏷️ Свои стоп-слова:** Позволяет скрывать названия компаний, ФИО и внутренние проекты.

---

## 🆓 Free vs 💎 Pro Desktop

| Возможность | Free (Web Demo / Open Core) | Pro / Bundle ($19 / $49) |
| :--- | :---: | :---: |
| Обезличивание текста и логов в браузере (WASM) | ✅ | ✅ |
| Детекция Email, телефонов, карт (Luhn), IPv4, API-ключей | ✅ | ✅ |
| Пакетное обезличивание CSV / Excel / Parquet | ❌ | ✅ **Полный доступ** |
| Экспорт и загрузка `mapping.json` + **Восстановление ответа ИИ** | ❌ | ✅ **Полный доступ** |
| Лицензия на 3 устройства + единый ключ Bundle ($49) | — | ✅ |

👉 **[Попробовать бесплатно в браузере](https://localknife-studio.github.io/redactknife/)** | 👉 **[Купить Pro / Bundle](https://polar.sh/localknife)**

---

## 🛠️ Запуск из исходников (для разработчиков)

```bash
git clone https://github.com/localknife-studio/redactknife.git
cd redactknife
uv sync

# Запуск как Web-интерфейс:
uv run redactknife

# Запуск как нативное Desktop-окно:
uv run redactknife --native
```
