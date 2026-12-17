from math import exp, expm1, isfinite, log, log1p


def normalize(scenarios):
    total = sum(row['probability'] for row in scenarios)
    return [(row['value'], row['probability'] / total) for row in scenarios]


class Model:
    def __init__(self, task):
        self.subjects = task['subjects']
        self.hours = list(map(int, task['hours']))
        self.h_max = int(task['hMax'])
        self.criterion = task['criterion']
        self.difficulty = normalize(task['difficulty'])
        self.hardest = max(value for value, _ in self.difficulty)
        wellbeing = normalize(task['wellbeing'])
        largest = max(value for value, probability in wellbeing if probability > 0)
        self.wellbeing = largest * min(1.0, sum(
            (value / largest) * probability for value, probability in wellbeing if probability > 0
        ))

        largest_weight = max(subject['weight'] for subject in self.subjects)
        scaled_weights = [subject['weight'] / largest_weight for subject in self.subjects]
        weight_total = sum(scaled_weights)
        self.weights = [weight / weight_total for weight in scaled_weights]
        self.active_by_day = [
            [index for index, subject in enumerate(self.subjects) if day < subject['examDay']]
            for day in range(1, len(self.hours) + 1)
        ]

    def empty_plan(self):
        return [[0] * len(self.hours) for _ in self.subjects]

    def readiness(self, index, hours):
        subject = self.subjects[index]
        initial = subject['readiness']
        if hours == 0 or initial == 1:
            return initial
        exposure = (subject['k'] * self.wellbeing) * hours
        if exposure == 0 or not isfinite(exposure):
            log_exposure = log(subject['k']) + log(self.wellbeing) + log(hours)
            try:
                exposure = exp(log_exposure)
            except OverflowError:
                exposure = float('inf')
        return min(1.0, initial - (1 - initial) * expm1(-exposure))

    def expected_score(self, ready):
        expected = 0.0
        for value, probability in self.difficulty:
            expected += probability * min(1, ready / value)
        return min(1.0, expected)

    def subject_score(self, index, hours):
        ready = self.readiness(index, hours)
        if self.criterion == 'expected':
            return self.expected_score(ready)
        return min(1, ready / self.hardest)

    def objective(self, accumulated_hours):
        return min(1.0, sum(
            weight * self.subject_score(index, hours)
            for index, (weight, hours) in enumerate(zip(self.weights, accumulated_hours))
        ))

    def weighted_lipschitz(self, index):
        subject = self.subjects[index]
        initial, weight = subject['readiness'], self.weights[index]
        if initial == 1 or weight == 0:
            return 0
        scenarios = self.difficulty if self.criterion == 'expected' else [(self.hardest, 1)]
        log_factor = log(weight) + log(subject['k']) + log(self.wellbeing) + log1p(-initial)
        bound = 0.0
        for value, probability in scenarios:
            if probability > 0 and initial < value:
                try:
                    slope = exp(log_factor + log(probability) - log(value))
                except OverflowError:
                    return float('inf')
                bound += max(5e-324, slope * (1 + 1e-12))
        return bound

    def evaluate(self, plan):
        subject_scores = []
        scores = {'expected': 0.0, 'worst': 0.0}
        for index, days in enumerate(plan):
            ready = self.readiness(index, sum(days))
            expected = self.expected_score(ready)
            worst = min(1, ready / self.hardest)
            subject_scores.append({'readiness': ready, 'expected': expected, 'worst': worst})
            scores['expected'] += self.weights[index] * expected
            scores['worst'] += self.weights[index] * worst
        return subject_scores, {criterion: min(1.0, score) for criterion, score in scores.items()}
