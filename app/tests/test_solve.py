import math
import unittest

from app.optimizer import solve


def hand_example(**changes):
    task = {
        'subjects': [
            {'name': 'Математика', 'examDay': 2, 'readiness': 0.2, 'k': math.log(2), 'weight': 1},
            {'name': 'Физика', 'examDay': 3, 'readiness': 0.6, 'k': math.log(2), 'weight': 1},
        ],
        'hours': [3, 2],
        'hMax': 2,
        'difficulty': [
            {'value': 0.6, 'probability': 0.25},
            {'value': 0.8, 'probability': 0.5},
            {'value': 1, 'probability': 0.25},
        ],
        'wellbeing': [{'value': 1, 'probability': 1}],
        'criterion': 'expected',
        'mode': 'refined',
    }
    task.update(changes)
    return task


class SolverTests(unittest.TestCase):
    def test_expected_score_matches_hand_calculation(self):
        task = hand_example()
        result = solve(task)
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['plan'], [[2, 0], [1, 2]])
        self.assertAlmostEqual(result['scores']['expected'], 0.96875)
        self.assertEqual(result['strategies']['equal']['plan'], [[1.5, 0], [1.5, 2]])
        self.assertEqual(result['strategies']['nearest']['plan'], [[2, 0], [1, 2]])
        self.assertEqual(solve(task)['plan'], result['plan'])

    def test_worst_score_matches_hand_calculation(self):
        result = solve(hand_example(criterion='worst'))
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['plan'], [[2, 0], [1, 2]])
        self.assertAlmostEqual(result['scores']['worst'], 0.875)

    def test_plans_obey_budgets_subject_limits_and_exam_dates(self):
        task = hand_example(hours=[4, 0, 3], hMax=1)
        result = solve(task)
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['plan'], [[1, 0, 0], [1, 0, 0]])
        for plan in [result['plan'], result['baseline']['plan'],
                     *(strategy['plan'] for strategy in result['strategies'].values())]:
            self.assert_feasible(task, plan)
        self.assertEqual(solve(dict(task, hMax=0))['plan'], [[0, 0, 0], [0, 0, 0]])

    def test_fractional_refinement_improves_grid_solution(self):
        task = hand_example()
        task['subjects'][0]['readiness'] = 0.875
        whole = solve(dict(task, mode='bellman'))
        refined = solve(task)
        self.assertEqual(whole['plan'], [[2, 0], [1, 2]])
        self.assertEqual(whole['log']['passes'], 0)
        self.assertEqual(refined['baseline']['plan'], whole['plan'])
        self.assertGreater(refined['scores']['expected'], whole['scores']['expected'])
        self.assertEqual(refined['log']['unconfirmedPairs'], [])
        self.assert_feasible(task, refined['plan'])
        optimal_hours = math.log2(10) / 2
        optimal_score = 1 - (0.125 * 2 ** -optimal_hours + 0.4 * 2 ** -(5 - optimal_hours)) / 8
        self.assertAlmostEqual(refined['scores']['expected'], optimal_score, delta=1e-6)

    def test_negative_hours_return_field_error(self):
        result = solve(hand_example(hours=[3, -1]))
        self.assertEqual(result['status'], 'error')
        self.assertEqual(result['errors'][0]['field'], 'hours[1]')
        self.assertIn('День 2', result['errors'][0]['message'])
        self.assertNotIn('plan', result)

    def test_daily_time_inputs_are_capped_at_24_hours(self):
        for changes, field in [({'hMax': 44}, 'hMax'), ({'hours': [25, 2]}, 'hours[0]')]:
            with self.subTest(field=field):
                result = solve(hand_example(**changes))
                self.assertEqual(result['status'], 'error')
                self.assertEqual(result['errors'][0]['field'], field)
                self.assertIn('от 0 до 24', result['errors'][0]['message'])
                self.assertNotIn('plan', result)

        task = hand_example(hours=[24, 2], hMax=24)
        result = solve(task)
        self.assertEqual(result['status'], 'ok')
        self.assert_feasible(task, result['plan'])

    def assert_feasible(self, task, plan):
        for row, subject in zip(plan, task['subjects']):
            self.assertEqual(len(row), len(task['hours']))
            for day, hours in enumerate(row, start=1):
                self.assertGreaterEqual(hours, 0)
                self.assertLessEqual(hours, task['hMax'] + 1e-9)
                if day >= subject['examDay']:
                    self.assertEqual(hours, 0)
        for column, available in zip(zip(*plan), task['hours']):
            self.assertLessEqual(sum(column), available + 1e-9)
