from math import isfinite
from sys import float_info


TOLERANCE = 1e-9
MAX_SAFE_HOURS = 2 ** 53 - 1


def is_number(value):
    return type(value) in (int, float) and abs(value) <= float_info.max and isfinite(value)


def is_hour_count(value):
    return is_number(value) and 0 <= value <= MAX_SAFE_HOURS and int(value) == value


def validate_scenarios(scenarios, field, add_error):
    if field == 'difficulty':
        group_title = 'Сложность билетов'
        value_name = 'Порог готовности для полного балла'
    else:
        group_title = 'Самочувствие'
        value_name = 'Коэффициент эффективности занятий'
    if not isinstance(scenarios, list) or not scenarios:
        add_error(field, f'{group_title}: добавьте хотя бы один вариант.')
        return

    probabilities = []
    for index, scenario in enumerate(scenarios):
        prefix = f'{field}[{index}]'
        if not isinstance(scenario, dict):
            add_error(prefix, f'{group_title}: заполните значение и вероятность варианта.')
            continue
        value = scenario.get('value')
        probability = scenario.get('probability')
        if not is_number(value) or value <= 0:
            add_error(f'{prefix}.value', f'{value_name} должен быть больше нуля.')
        if not is_number(probability) or probability < 0:
            add_error(f'{prefix}.probability', 'Вероятность должна быть неотрицательным числом.')
        else:
            probabilities.append(probability)
    if len(probabilities) == len(scenarios) and abs(sum(probabilities) - 1) > TOLERANCE:
        add_error(field, f'{group_title}: сумма вероятностей должна быть равна 1.')


def validate_task(task):
    errors = []

    def add_error(field, message):
        errors.append({'field': field, 'message': message})

    if not isinstance(task, dict):
        add_error('task', 'Укажите исходные данные для расчёта.')
        return errors

    subjects, hours = task.get('subjects'), task.get('hours')
    if not isinstance(subjects, list) or not 1 <= len(subjects) <= 5:
        add_error('subjects', 'Укажите от 1 до 5 предметов.')
    if not isinstance(hours, list) or not 1 <= len(hours) <= 14:
        add_error('hours', 'Укажите доступное время для периода от 1 до 14 дней.')
    if not is_hour_count(task.get('hMax')):
        add_error('hMax', 'Лимит часов на предмет должен быть целым неотрицательным числом.')
    if errors:
        return errors

    last_exam_day = len(hours) + 1
    for index, subject in enumerate(subjects):
        prefix = f'subjects[{index}]'
        if not isinstance(subject, dict):
            add_error(prefix, 'Заполните данные предмета.')
            continue
        name = subject.get('name')
        exam = subject.get('examDay')
        ready = subject.get('readiness')
        if not isinstance(name, str) or not name.strip():
            add_error(f'{prefix}.name', 'Укажите название предмета.')
        if not is_hour_count(exam) or not 1 <= exam <= last_exam_day:
            add_error(
                f'{prefix}.examDay',
                f'День экзамена должен быть целым числом от 1 до {last_exam_day}.',
            )
        if not is_number(ready) or not 0 <= ready <= 1:
            add_error(f'{prefix}.readiness', 'Готовность должна быть числом от 0 до 1.')
        for field, title in [('k', 'Скорость освоения'), ('weight', 'Вес предмета')]:
            value = subject.get(field)
            if not is_number(value) or value <= 0:
                add_error(f'{prefix}.{field}', f'{title}: укажите положительное число.')

    total_hours = 0
    for index, amount in enumerate(hours):
        if not is_hour_count(amount):
            add_error(
                f'hours[{index}]',
                f'День {index + 1}: число часов должно быть целым и неотрицательным.',
            )
        else:
            total_hours += int(amount)
    if total_hours > MAX_SAFE_HOURS:
        add_error('hours', 'Суммарное число часов слишком велико для точного расчёта.')

    validate_scenarios(task.get('difficulty'), 'difficulty', add_error)
    validate_scenarios(task.get('wellbeing'), 'wellbeing', add_error)
    if task.get('criterion') not in ('expected', 'worst'):
        add_error('criterion', 'Выберите ожидаемый балл или балл при трудных билетах.')
    if task.get('mode') not in ('bellman', 'refined'):
        add_error('mode', 'Выберите расчёт методом Беллмана или расчёт с уточнением.')
    return errors
