from heapq import heappop, heappush
from itertools import combinations
from math import isfinite


PRECISION = 1e-6
MIN_IMPROVEMENT = 1e-9
MAX_EVALUATIONS = 10_000
MAX_PASSES = 100


def maximize_broken_line(score, lower, upper, initial, lipschitz):
    """Ищет лучший вариант распределения часов между двумя предметами."""
    initial_value = score(initial)
    if lower == upper or lipschitz == 0:
        return initial, 0, 1, None
    if not isfinite(lipschitz):
        return initial, 0, 1, 'numericRange'

    best_point, best_value = initial, initial_value
    evaluations = 1
    intervals = []

    def evaluate(point):
        nonlocal best_point, best_value, evaluations
        value = score(point)
        evaluations += 1
        if value > best_value:
            best_point, best_value = point, value
        return value

    def add_interval(left, right, f_left, f_right):
        width = right - left
        bound = (f_left + f_right) / 2 + width * (lipschitz / 2)
        negative_bound = -bound
        heappush(intervals, (negative_bound, left, right, f_left, f_right))

    if lower < initial:
        add_interval(lower, initial, evaluate(lower), initial_value)
    if initial < upper:
        add_interval(initial, upper, initial_value, evaluate(upper))

    reason = None
    while -intervals[0][0] - best_value > PRECISION:
        if evaluations >= MAX_EVALUATIONS:
            reason = 'evaluationLimit'
            break
        _, left, right, f_left, f_right = heappop(intervals)
        point = left + (right - left) / 2 + ((f_right - f_left) / lipschitz) / 2
        if not left < point < right:
            reason = 'rounding'
            break
        value = evaluate(point)
        add_interval(left, point, f_left, value)
        add_interval(point, right, value, f_right)
    return best_point, best_value - initial_value, evaluations, reason


def refine_schedule(model, initial_plan, mode):
    plan = [days.copy() for days in initial_plan]
    log = {
        'passes': 0, 'acceptedChanges': 0, 'functionEvaluations': 0,
        'unconfirmedPairs': [], 'stopReason': 'bellmanOnly',
    }
    if mode == 'bellman':
        return plan, log

    pairs = [
        (day, first, second)
        for day, active in enumerate(model.active_by_day)
        for first, second in combinations(active, 2)
    ]
    if not pairs:
        log['stopReason'] = 'noPairs'
        return plan, log
    bounds = [model.weighted_lipschitz(index) for index in range(len(model.subjects))]

    for pass_number in range(1, MAX_PASSES + 1):
        log['passes'] = pass_number
        totals = list(map(sum, plan))
        improved = False
        for day, first, second in pairs:
            initial = plan[first][day]
            combined = initial + plan[second][day]
            lower = min(initial, max(0, combined - model.h_max))
            upper = max(initial, min(model.h_max, combined))
            first_other = max(0, totals[first] - initial)
            second_other = max(0, totals[second] - plan[second][day])

            def score(first_hours):
                second_hours = combined - first_hours
                first_score = model.subject_score(first, first_other + first_hours)
                second_score = model.subject_score(second, second_other + second_hours)
                return model.weights[first] * first_score + model.weights[second] * second_score

            point, gain, evaluations, reason = maximize_broken_line(
                score, lower, upper, initial, bounds[first] + bounds[second],
            )
            log['functionEvaluations'] += evaluations
            if reason is not None:
                log['unconfirmedPairs'].append({
                    'pass': pass_number, 'day': day + 1, 'subjects': [first, second], 'reason': reason,
                })
            if gain > MIN_IMPROVEMENT:
                plan[first][day] = point
                plan[second][day] = combined - point
                totals[first] = first_other + plan[first][day]
                totals[second] = second_other + plan[second][day]
                log['acceptedChanges'] += 1
                improved = True
        if not improved:
            log['stopReason'] = 'noImprovement'
            return plan, log

    log['stopReason'] = 'passLimit'
    return plan, log
