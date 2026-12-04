from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from nicegui import events, run, ui

from redactknife.core import (
    load_demo_log,
    load_table,
    restore_text,
    save_table,
    scrub_dataframe,
    scrub_text,
)
from redactknife.license import activate_license_key, is_pro_unlocked

WORK_DIR = Path(tempfile.gettempdir()) / "redactknife_work"
WORK_DIR.mkdir(parents=True, exist_ok=True)


def build_ui() -> None:
    ui.dark_mode().enable()
    state: dict = {
        "pro": is_pro_unlocked(),
        "mapping": {},
        "df": None,
        "file_path": None,
    }

    with ui.dialog() as license_dialog, ui.card().classes("w-96 p-6"):
        ui.label("Активация RedactKnife Pro").classes("text-lg font-bold")
        ui.label("Открывает обезличивание таблиц CSV/Excel, скачивание mapping.json и восстановление ответов ИИ.").classes(
            "text-xs text-slate-400 mb-2"
        )
        key_input = ui.input("Ключ RedactKnife Pro или Bundle ($49)").classes("w-full")

        def on_activate() -> None:
            ok, msg = activate_license_key(key_input.value or "")
            ui.notify(msg, type="positive" if ok else "negative")
            if ok:
                state["pro"] = True
                badge.set_text("PRO / BUNDLE")
                badge.props("color=positive")
                license_dialog.close()

        with ui.row().classes("w-full justify-between mt-4"):
            ui.link("Купить Bundle ($49)", "https://polar.sh/localknife", new_tab=True).classes(
                "text-sm text-sky-400 self-center"
            )
            ui.button("Активировать", on_click=on_activate)

    # Header
    with ui.header().classes("items-center justify-between px-6 py-3 bg-slate-900 border-b border-slate-800"):
        with ui.row().classes("items-center gap-3"):
            ui.icon("security", size="28px").classes("text-emerald-400")
            ui.label("RedactKnife").classes("text-xl font-bold")
            ui.label("AI-Safe Local Scrubber").classes("text-xs text-slate-400")
        with ui.row().classes("items-center gap-3"):
            badge = ui.badge("PRO / BUNDLE" if state["pro"] else "FREE TIER", color="positive" if state["pro"] else "warning")
            ui.button("Pro Ключ", icon="vpn_key", on_click=license_dialog.open).props("outline size=sm")

    # Tabs
    with ui.tabs().classes("w-full bg-slate-900/50") as tabs:
        tab_text = ui.tab("Текст и Логи для ИИ", icon="text_snippet")
        tab_table = ui.tab("Таблицы CSV / Excel (Pro)", icon="table_chart")
        tab_restore = ui.tab("Восстановить ответ ИИ (Pro)", icon="lock_open")

    with ui.tab_panels(tabs, value=tab_text).classes("w-full max-w-6xl mx-auto p-6"):
        # ==================== ВКЛАДКА 1: ТЕКСТ / ЛОГИ ====================
        with ui.tab_panel(tab_text):
            with ui.row().classes("w-full items-center justify-between mb-3"):
                ui.label("Вставьте текст, письмо или серверный лог перед отправкой в ChatGPT/Claude").classes("text-sm text-slate-300")
                ui.button(
                    "Загрузить пример с утечками",
                    icon="science",
                    on_click=lambda: input_area.set_value(load_demo_log()),
                ).props("outline size=sm color=accent")

            with ui.row().classes("w-full gap-4 mb-3 items-center flex-wrap"):
                mode_sel = ui.select(
                    {"token": "Токены [EMAIL_001] (для ИИ)", "mask": "Маска (***1234)", "hash": "SHA-256 Хэш"},
                    value="token",
                    label="Режим",
                ).classes("w-60")
                chk_email = ui.checkbox("Email", value=True)
                chk_phone = ui.checkbox("Телефоны", value=True)
                chk_card = ui.checkbox("Карты (Luhn)", value=True)
                chk_secret = ui.checkbox("API-ключи", value=True)
                chk_ip = ui.checkbox("IPv4", value=True)
                chk_inn = ui.checkbox("ИНН", value=True)
                chk_snils = ui.checkbox("СНИЛС", value=True)
                custom_input = ui.input(placeholder="Свои стоп-слова (через запятую): ООО Ромашка, Секрет").classes("flex-1 min-w-64")

            with ui.row().classes("w-full gap-4"):
                input_area = ui.textarea(label="Исходный текст (локально)").classes("flex-1").props("rows=11 outlined")
                output_area = ui.textarea(label="Безопасный результат (готово для ChatGPT)").classes("flex-1").props("rows=11 outlined readonly")

            stats_row = ui.row().classes("w-full gap-2 mt-2 flex-wrap")

            def do_scrub_text() -> None:
                raw = input_area.value or ""
                if not raw.strip():
                    ui.notify("Вставьте текст или нажмите «Загрузить пример»!", type="warning")
                    return
                cw = (custom_input.value or "").split(",")
                cleaned, mapping, stats = scrub_text(
                    raw,
                    mode=mode_sel.value,
                    detect_emails=chk_email.value,
                    detect_phones=chk_phone.value,
                    detect_cards=chk_card.value,
                    detect_ips=chk_ip.value,
                    detect_secrets=chk_secret.value,
                    detect_inn=chk_inn.value,
                    detect_snils=chk_snils.value,
                    custom_words=cw,
                )
                state["mapping"] = mapping
                output_area.set_value(cleaned)
                stats_row.clear()
                with stats_row:
                    if not stats:
                        ui.badge("Утечек не найдено", color="grey")
                    else:
                        total = sum(stats.values())
                        ui.badge(f"Всего скрыто: {total}", color="positive")
                        for k, v in stats.items():
                            ui.badge(f"{k}: {v}", color="primary")

            def copy_result() -> None:
                ui.clipboard.write(output_area.value or "")
                ui.notify("Скопировано в буфер обмена!", type="positive")

            def download_mapping() -> None:
                if not state["pro"]:
                    ui.notify("Экспорт ключа расшифровки mapping.json доступен в Pro!", type="warning")
                    license_dialog.open()
                    return
                if not state["mapping"]:
                    ui.notify("Сначала выполните токенизацию!", type="warning")
                    return
                m_path = WORK_DIR / "mapping.json"
                m_path.write_text(json.dumps(state["mapping"], ensure_ascii=False, indent=2), encoding="utf-8")
                ui.download(m_path)

            with ui.row().classes("gap-3 mt-4"):
                ui.button("Обезличить", icon="shield", on_click=do_scrub_text)
                ui.button("Копировать результат", icon="content_copy", on_click=copy_result).props("outline")
                ui.button("Скачать mapping.json (Pro)", icon="key", on_click=download_mapping).props("outline")

        # ==================== ВКЛАДКА 2: ТАБЛИЦЫ ====================
        with ui.tab_panel(tab_table):
            table_lbl = ui.label("Загрузите CSV / Excel / Parquet для массовой очистки колонок").classes("text-sm text-slate-300 mb-3")
            col_select = ui.select([], multiple=True, label="Какие колонки обезличить").classes("w-full mb-4")

            async def on_table_upload(e: events.UploadEventArguments) -> None:
                dest = WORK_DIR / e.file.name
                await e.file.save(dest)
                df = await run.io_bound(load_table, dest)
                state["df"] = df
                state["file_path"] = dest
                col_select.options = df.columns
                col_select.value = [c for c in df.columns if any(k in c.lower() for k in ("mail", "phone", "tel", "name", "card", "fio"))]
                col_select.update()
                table_lbl.set_text(f"Файл: {e.file.name} | Строк: {df.height:,}")

            ui.upload(auto_upload=True, on_upload=on_table_upload).props('accept=".csv,.xlsx,.parquet"').classes("w-full mb-4")

            async def run_table_scrub() -> None:
                if not state["pro"]:
                    ui.notify("Пакетное обезличивание таблиц доступно в Pro / Bundle!", type="warning")
                    license_dialog.open()
                    return
                if state["df"] is None or not col_select.value:
                    ui.notify("Загрузите файл и выберите колонки!", type="warning")
                    return
                cleaned_df, mapping, stats = await run.io_bound(
                    scrub_dataframe,
                    state["df"],
                    col_select.value,
                    mode_sel.value,
                )
                state["mapping"] = mapping
                out_path = WORK_DIR / f"redacted_{state['file_path'].name}"
                await run.io_bound(save_table, cleaned_df, out_path)
                table_preview.clear()
                with table_preview:
                    ui.label(f"Предпросмотр обезличенной таблицы (20 из {cleaned_df.height:,}):").classes("text-xs text-emerald-400")
                    cols = [{"name": c, "label": c, "field": c} for c in cleaned_df.columns[:10]]
                    ui.table(columns=cols, rows=cleaned_df.head(20).to_dicts()).classes("w-full").props("dense flat bordered")
                ui.notify(f"Таблица очищена! Скрыто: {sum(stats.values())} значений", type="positive")
                ui.download(out_path)

            table_preview = ui.column().classes("w-full mt-4")
            ui.button("Очистить таблицу и Скачать (Pro)", icon="download", on_click=run_table_scrub)

        # ==================== ВКЛАДКА 3: ВОССТАНОВЛЕНИЕ ====================
        with ui.tab_panel(tab_restore):
            ui.label("Вставьте ответ от ChatGPT/Claude с токенами [EMAIL_001] — вернем реальные данные локально").classes(
                "text-sm text-slate-300 mb-3"
            )
            mapping_status = ui.label(
                f"Активных токенов в памяти: {len(state['mapping'])}"
            ).classes("text-xs text-slate-400 mb-2")

            async def on_mapping_upload(e: events.UploadEventArguments) -> None:
                dest = WORK_DIR / "uploaded_mapping.json"
                await e.file.save(dest)
                try:
                    loaded = json.loads(dest.read_text(encoding="utf-8"))
                    if isinstance(loaded, dict):
                        state["mapping"] = loaded
                        mapping_status.set_text(f"Загружено токенов из файла: {len(loaded)}")
                        ui.notify("Словарь mapping.json загружен!", type="positive")
                    else:
                        ui.notify("Неверный формат mapping.json", type="negative")
                except Exception as exc:
                    ui.notify(f"Ошибка чтения JSON: {exc}", type="negative")

            ui.upload(
                label="Загрузить сохраненный mapping.json (если делали токенизацию ранее)",
                auto_upload=True,
                on_upload=on_mapping_upload,
            ).props('accept=".json"').classes("w-full mb-4")

            with ui.row().classes("w-full gap-4"):
                ai_in = ui.textarea(label="Ответ ИИ с токенами").classes("flex-1").props("rows=10 outlined")
                ai_out = ui.textarea(label="Восстановленный текст").classes("flex-1").props("rows=10 outlined readonly")

            def do_restore() -> None:
                if not state["pro"]:
                    ui.notify("Восстановление токенов доступно в Pro / Bundle!", type="warning")
                    license_dialog.open()
                    return
                if not state["mapping"]:
                    ui.notify("Нет активного словаря mapping (обезличьте текст или загрузите mapping.json)!", type="warning")
                    return
                ai_out.set_value(restore_text(ai_in.value or "", state["mapping"]))
                ui.notify("Данные восстановлены!", type="positive")

            ui.button("Расшифровать обратно", icon="lock_open", on_click=do_restore).classes("mt-4")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--web", action="store_true")
    args, _ = parser.parse_known_args()
    use_native = (args.native or getattr(sys, "frozen", False)) and not args.web

    build_ui()
    ui.run(
        title="RedactKnife — AI-Safe Data Scrubber",
        native=use_native,
        window_size=(1240, 840) if use_native else None,
        reload=False,
    )


if __name__ in {"__main__", "__mp_main__"}:
    main()
