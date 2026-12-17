MAX_DAY_ALLOCATIONS = 50_000
MAX_STORED_STATES = 200_000
MAX_TRANSITIONS = 5_000_000


class SearchLimitError(Exception):
    """Расчёт превысил допустимый объём перебора."""


def day_allocations(subject_count, active, available, h_max, limit):
    allocations = []
    hours = [0] * subject_count

    def enumerate_choices(index, remaining):
        if index == len(active):
            if len(allocations) >= limit:
                raise SearchLimitError
            allocations.append(tuple(hours))
            return
        subject = active[index]
        for amount in range(min(remaining, h_max) + 1):
            hours[subject] = amount
            enumerate_choices(index + 1, remaining - amount)

    enumerate_choices(0, available)
    return allocations


def solve_bellman(model):
    """Строит достижимые состояния по дням и восстанавливает лучшее расписание."""
    zero = (0,) * len(model.subjects)
    layers = [{zero: None}]
    states_by_day = []
    stored_states = 1
    transitions = 0

    for day, available in enumerate(model.hours):
        previous = layers[-1]
        remaining_transitions = MAX_TRANSITIONS - transitions
        limit = min(MAX_DAY_ALLOCATIONS, remaining_transitions // len(previous))
        allocations = day_allocations(
            len(zero), model.active_by_day[day], available, model.h_max, limit,
        )
        current = {}
        for state in previous:
            for allocation in allocations:
                totals = tuple(total + amount for total, amount in zip(state, allocation))
                if totals in current:
                    continue
                if stored_states >= MAX_STORED_STATES:
                    raise SearchLimitError
                current[totals] = state, allocation
                stored_states += 1
        layers.append(current)
        states_by_day.append(len(current))
        transitions += len(previous) * len(allocations)

    best_state = zero
    best_score = model.objective(zero)
    for state in layers[-1]:
        score = model.objective(state)
        if score > best_score:
            best_state = state
            best_score = score

    plan = model.empty_plan()
    state = best_state
    for day in range(len(model.hours) - 1, -1, -1):
        state, allocation = layers[day + 1][state]
        for subject, amount in enumerate(allocation):
            plan[subject][day] = amount

    return plan, {'statesByDay': states_by_day, 'transitions': transitions}
