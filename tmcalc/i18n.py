"""Application strings. Scientific values and identifiers are not translated."""

STRINGS = {
    "subtitle": ("DNA/DNA duplex thermodynamics", "Термодинамика дуплекса ДНК / ДНК"),
    "validation": ("Validation", "Валидация"),
    "validation_hint": ("Select a CSV/XLSX file with Tm_exp and CT_M. A comparison profile is optional.",
                        "Выбери CSV/XLSX с Tm_exp и CT_M. Профиль для сравнения необязателен."),
    "validation_input": ("Measurements…", "Измерения…"),
    "validation_profile": ("Comparison profile…", "Профиль для сравнения…"),
    "validation_export": ("Save validation report", "Сохранить отчёт"),
    "validation_done": ("Saved. Rows: {n}. Bundled: RMSE {rmse:.3f} °C, MAE {mae:.3f} °C.",
                        "Сохранено. Строк: {n}. Штатный профиль: RMSE {rmse:.3f} °C, MAE {mae:.3f} °C."),
    "validation_compare": ("Imported profile: RMSE {rmse:.3f} °C, MAE {mae:.3f} °C.",
                           "Загруженный профиль: RMSE {rmse:.3f} °C, MAE {mae:.3f} °C."),
    "model": ("Model parameters", "Параметры модели"),
    "single": ("Single calculation", "Один расчёт"),
    "batch": ("Batch calculation", "Пакетный расчёт"),
    "dna": ("DNA sequence  5′ → 3′", "Последовательность ДНК  5′ → 3′"),
    "unit": ("mol/L", "моль/л"),
    "calculate": ("Calculate", "Рассчитать"),
    "copy": ("Copy result", "Скопировать"),
    "clear": ("Clear result", "Очистить результат"),
    "tm_ref": ("Tm · reference (1 M NaCl, 0 Mg²⁺)", "Tm · стандарт (1 М NaCl, 0 Mg²⁺)"),
    "tm_salt": ("Tm · salt-adjusted", "Tm · с поправкой на соли"),
    "undefined": ("Undefined", "Не определено"),
    "undefined_result": ("The calculation produced an undefined result.", "Расчёт дал неопределённый результат."),
    "details": (
        "Length: {r.length} nt   ·   GC: {r.gc:.1%}   ·   Self-complementary: {is_self}\n"
        "ΔH: {r.dH_std:.4f} kcal/mol\n"
        "ΔS (reference / salt-adjusted): {r.dS_std:.4f} / {r.dS_salt:.4f} cal/(mol·K)\n"
        "ΔG₃₇ (reference / salt-adjusted): {r.dG37_std:.4f} / {r.dG37_salt:.4f} kcal/mol\n"
        "ΔTm (salt-adjusted − reference): {delta}\n"
        "KS (conditions / reference): {r.KS_cond:.6e} / {r.KS_ref:.6e}",
        "Длина: {r.length} нт   ·   GC: {r.gc:.1%}   ·   Самокомплементарная: {is_self}\n"
        "ΔH: {r.dH_std:.4f} ккал/моль\n"
        "ΔS (стандарт / соли): {r.dS_std:.4f} / {r.dS_salt:.4f} кал/(моль·К)\n"
        "ΔG₃₇ (стандарт / соли): {r.dG37_std:.4f} / {r.dG37_salt:.4f} ккал/моль\n"
        "ΔTm (соли − стандарт): {delta}\n"
        "KS (условия / стандарт): {r.KS_cond:.6e} / {r.KS_ref:.6e}",
    ),
    "copy_text": (
        "{r.sequence}\nCT = {r.CT:g} M; Na⁺ = {r.Na:g} M; Mg²⁺ = {r.Mg:g} M\n"
        "Tm: {std} (reference); {salt} (salt-adjusted)\n",
        "{r.sequence}\nCT = {r.CT:g} М; Na⁺ = {r.Na:g} М; Mg²⁺ = {r.Mg:g} М\n"
        "Tm: {std} (стандарт); {salt} (соли)\n",
    ),
    "yes": ("yes", "да"),
    "no": ("no", "нет"),
    "model_sources": ("NN: {nn}   |   Salt parameters: {salt}", "NN: {nn}   |   Солевые параметры: {salt}"),
    "copied": ("Result copied.", "Результат скопирован."),
    "open": ("Open CSV / Excel", "Открыть CSV / Excel"),
    "recalc": ("Recalculate", "Пересчитать"),
    "template": ("Save template", "Сохранить шаблон"),
    "export": ("Export ▾", "Экспорт ▾"),
    "ready": ("Open a CSV or Excel file to start.", "Открой CSV или Excel, чтобы начать."),
    "busy": ("Running batch calculation…", "Выполняется пакетный расчёт…"),
    "batch_fail": ("Batch calculation failed.", "Пакетный расчёт не выполнен."),
    "summary": ("Calculated: {ok}   |   Errors: {errors}   |   Skipped: {skipped}",
                "Рассчитано: {ok}   |   Ошибок: {errors}   |   Пропущено: {skipped}"),
    "row_error": ("File row {line}: {error}", "Строка файла {line}: {error}"),
    "no_data": ("No input rows found.", "Во входном файле нет строк данных."),
    "missing_columns": ("Missing columns: {columns}", "Не найдены столбцы: {columns}"),
    "unsupported": ("Unsupported input format: {suffix}", "Неподдерживаемый формат: {suffix}"),
    "all_files": ("All files", "Все файлы"),
    "saved": ("File saved.", "Файл сохранён."),
    "calc_error": ("Calculation error", "Ошибка расчёта"),
    "file_error": ("File error", "Ошибка файла"),
    "batch_error": ("Batch calculation error", "Ошибка пакетного расчёта"),
    "params_error": ("Parameter error", "Ошибка параметров"),
    "params": ("Parameter files", "Файлы параметров"),
    "load_param": ("Load {label}", "Загрузить: {label}"),
    "save_param": ("Save {label}", "Сохранить: {label}"),
    "salt": ("salt parameters", "солевые параметры"),
    "bad_nn": ("No valid NN parameters found.", "Нет корректных параметров NN."),
    "bad_salt": ("Unsupported salt model values.", "Неподдерживаемые значения солевой модели."),
    "invalidated": ("Parameters changed. Recalculate results.", "Параметры изменены. Пересчитай результаты."),
    "bad_number": ("CT, Na⁺ and Mg²⁺ must be numbers.", "CT, Na⁺ и Mg²⁺ должны быть числами."),
    "bad_range": ("Enter CT > 0, Na⁺ ≥ 0 and Mg²⁺ ≥ 0 (mol/L).", "Требуется CT > 0, Na⁺ ≥ 0 и Mg²⁺ ≥ 0 (в моль/л)."),
    "empty sequence": ("Sequence is missing.", "Последовательность не указана."),
    "only A/C/G/T allowed": ("Use only A, C, G and T.", "Допустимы только A, C, G и T."),
    "sequence must be >= 2 nt": ("Sequence must be at least 2 nt long.", "Последовательность должна содержать не менее 2 нт."),
    "nn_pair": ("NN parameters are missing for {pair}.", "В таблице NN нет параметров для {pair}."),
    "unexpected": ("Details: {detail}", "Подробности: {detail}"),
    "light": ("Light", "Светлая"),
    "dark": ("Dark", "Тёмная"),
}


def tr(language, key, **values):
    return STRINGS[key][language == "ru"].format(**values)
