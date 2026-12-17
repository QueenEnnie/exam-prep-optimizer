from math import isfinite
from time import perf_counter

from .bellman import SearchLimitError, solve_bellman
from .model import Model
from .refinement import refine_schedule
from .validation import TOLERANCE, validate_task


def check_constraints(model, plan):
    violations = []

    def add(code, field, message):
        violations.append({'code': code, 'field': field, 'message': message})

    for day, available in enumerate(model.hours):
        used = 0
        for index, subject in enumerate(model.subjects):
            hours = plan[index][day]
            field = f'plan[{index}][{day}]'
            if not isfinite(hours):
                add('number', field, 'Расчёт вернул некорректное значение часов.')
                continue
            used += hours
            if day + 1 >= subject['examDay'] and abs(hours) > TOLERANCE:
                add('C2', field, 'Назначена подготовка в день экзамена или позже.')
            if hours < -TOLERANCE:
                add('C3', field, 'В плане указано отрицательное число часов.')
            if hours - model.h_max > TOLERANCE:
                add('C4', field, 'Превышен дневной лимит часов на предмет.')
        if used - available > TOLERANCE:
            add('C1', f'hours[{day}]', 'Превышено доступное время подготовки за день.')
    return violations


def compare_strategies(model):
    equal = model.empty_plan()
    nearest = model.empty_plan()
    for day, active in enumerate(model.active_by_day):
        if not active:
            continue
        remaining = model.hours[day]
        share = min(model.h_max, remaining / len(active))
        for subject in active:
            equal[subject][day] = share

        pending = active.copy()
        while pending and remaining > 0 and model.h_max > 0:
            closest = pending[0]
            for subject in pending:
                if model.subjects[subject]['examDay'] < model.subjects[closest]['examDay']:
                    closest = subject
            amount = min(model.h_max, remaining)
            nearest[closest][day] = amount
            pending.remove(closest)
            remaining -= amount
    return {
        name: {'plan': plan, 'scores': model.evaluate(plan)[1]}
        for name, plan in [('equal', equal), ('nearest', nearest)]
    }


def solve(task):
    """Проверяет данные формы и рассчитывает расписание подготовки."""
    start = perf_counter()
    errors = validate_task(task)
    if errors:
        return {'status': 'error', 'errors': errors}

    model = Model(task)
    try:
        baseline, bellman_log = solve_bellman(model)
    except SearchLimitError:
        return {'status': 'error', 'errors': [{
            'field': 'task',
            'message': (
                'Для этих данных расчёт слишком велик. '
                'Уменьшите число предметов, дней или доступных часов.'
            ),
        }]}

    _, initial_scores = model.evaluate(baseline)
    plan, refinement_log = refine_schedule(model, baseline, task['mode'])
    violations = check_constraints(model, plan)
    if violations:
        return {'status': 'error', 'errors': violations}

    subject_scores, scores = model.evaluate(plan)
    strategies = compare_strategies(model)
    warnings = []
    if refinement_log['unconfirmedPairs']:
        warnings.append('Точность уточнения подтверждена не для всех пар предметов.')
    if refinement_log['stopReason'] == 'passLimit':
        warnings.append('Уточнение остановлено по лимиту проходов.')
    criterion = task['criterion']
    return {
        'status': 'ok', 'errors': [],
        'plan': plan, 'subjectScores': subject_scores, 'scores': scores,
        'baseline': {'plan': baseline, 'scores': initial_scores},
        'strategies': strategies,
        'log': {
            'input': task, 'criterion': criterion, 'mode': task['mode'],
            'initialValue': initial_scores[criterion], 'finalValue': scores[criterion],
            'durationMs': (perf_counter() - start) * 1000,
            'constraints': {'valid': True, 'violations': []},
            'bellman': bellman_log, **refinement_log, 'warnings': warnings,
        },
    }
