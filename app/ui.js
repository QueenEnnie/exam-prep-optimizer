const byId = id => document.getElementById(id);
const subjects = byId('subjects');
const daysInput = byId('days');
const hours = byId('hours');
const results = byId('results');
const errors = byId('errors');
const status = byId('status');
const controls = byId('controls');
let worker;
let lastResult;

function element(tag, text, parent) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    parent?.append(node);
    return node;
}

function input(parent, name, value, type = 'number', limits = {}) {
    const field = element('input', undefined, parent);
    field.type = type;
    field.name = name;
    field.value = value;
    for (const [key, limit] of Object.entries(limits)) field.setAttribute(key, limit);
    return field;
}

const subjectFields = [
    ['name', 'Название', 'text', {}],
    ['examDay', 'День экзамена', 'number', { min: 1, step: 1 }],
    ['readiness', 'Готовность, %', 'number', { min: 0, max: 100, step: 'any' }],
    ['k', 'Скорость освоения', 'number', { min: 0, step: 'any' }],
    ['weight', 'Вес', 'number', { min: 0, step: 'any' }],
];

function updateSubjectLabels() {
    const count = subjects.rows.length;
    for (const [index, row] of [...subjects.rows].entries()) {
        for (const [name, title] of subjectFields) {
            const field = row.querySelector(`[name="${name}"]`);
            field.dataset.field = `subjects[${index}].${name}`;
            field.setAttribute('aria-label', `${title}, предмет ${index + 1}`);
        }
        row.querySelector('button').disabled = count <= 1;
    }
    byId('add-subject').disabled = count >= 5;
}

function addSubject(values = { name: '', examDay: '', readiness: 20, k: 0.3, weight: 1 }) {
    if (subjects.rows.length >= 5) return;
    const row = element('tr', undefined, subjects);
    for (const [name, , type, limits] of subjectFields) {
        input(element('td', undefined, row), name, values[name], type, limits);
    }
    const remove = element('button', 'Удалить', element('td', undefined, row));
    remove.type = 'button';
    remove.className = 'secondary';
    remove.addEventListener('click', () => {
        row.remove();
        updateSubjectLabels();
        resetResponse();
    });
    updateSubjectLabels();
}

function renderHours(values = [...hours.querySelectorAll('input')].map(field => field.value)) {
    const count = daysInput.valueAsNumber;
    if (!Number.isInteger(count) || count < 1 || count > 14) return;
    hours.replaceChildren();
    for (let day = 0; day < count; day += 1) {
        const label = element('label', `День ${day + 1}, ч`, hours);
        const field = input(label, 'hours', values[day] ?? 4, 'number', { min: 0, max: 24, step: 1 });
        field.dataset.field = `hours[${day}]`;
    }
}

const defaultScenarios = {
    difficulty: [[0.6, 0.25], [0.8, 0.5], [1, 0.25]],
    wellbeing: [[0.8, 0.2], [1, 0.6], [1.1, 0.2]],
};

function resetScenarios() {
    for (const [group, scenarios] of Object.entries(defaultScenarios)) {
        const area = byId(group);
        const title = group === 'difficulty' ? 'Порог готовности' : 'Коэффициент эффективности';
        area.replaceChildren();
        for (const [index, [value, probability]] of scenarios.entries()) {
            const row = element('div', undefined, area);
            row.className = 'scenario-row';
            const valueLabel = element('label', `${title} ${index + 1}`, row);
            const probabilityLabel = element('label', 'Вероятность', row);
            const valueField = input(valueLabel, 'value', value, 'number', { step: 'any' });
            const probabilityField = input(
                probabilityLabel, 'probability', probability, 'number',
                { min: 0, max: 1, step: 'any' },
            );
            valueField.dataset.field = `${group}[${index}].value`;
            probabilityField.dataset.field = `${group}[${index}].probability`;
        }
    }
}

function readScenarios(group) {
    return [...byId(group).children].map(row => ({
        value: row.querySelector('[name="value"]').valueAsNumber,
        probability: row.querySelector('[name="probability"]').valueAsNumber,
    }));
}

function readTask() {
    return {
        subjects: [...subjects.rows].map(row => {
            const fields = name => row.querySelector(`[name="${name}"]`);
            return {
                name: fields('name').value.trim(),
                examDay: fields('examDay').valueAsNumber,
                readiness: fields('readiness').valueAsNumber / 100,
                k: fields('k').valueAsNumber,
                weight: fields('weight').valueAsNumber,
            };
        }),
        hours: [...hours.querySelectorAll('input')].map(field => field.valueAsNumber),
        hMax: byId('h-max').valueAsNumber,
        criterion: byId('criterion').value,
        mode: byId('mode').value,
        difficulty: readScenarios('difficulty'),
        wellbeing: readScenarios('wellbeing'),
    };
}

function resetResponse() {
    lastResult = undefined;
    results.hidden = true;
    errors.hidden = true;
    status.hidden = true;
    errors.replaceChildren();
    for (const field of document.querySelectorAll('[aria-invalid]')) field.removeAttribute('aria-invalid');
}

function showErrors(items) {
    errors.replaceChildren();
    const fields = [...document.querySelectorAll('[data-field]')];
    let firstField;
    for (const { field, message } of items) {
        const control = fields.find(item => item.dataset.field === field);
        const title = control?.getAttribute('aria-label') ?? control?.labels?.[0]?.textContent.trim();
        element('li', title ? `${title}: ${message}` : message, errors);
        if (control) {
            control.setAttribute('aria-invalid', 'true');
            const section = control.closest('details');
            if (section) section.open = true;
            firstField ??= control;
        }
    }
    errors.hidden = false;
    firstField?.focus();
}

function buildTable(target, title, columns, rows) {
    target.replaceChildren();
    const table = element('table', undefined, target);
    table.setAttribute('aria-label', title);
    const header = element('tr', undefined, element('thead', undefined, table));
    for (const column of columns) {
        element('th', column, header).scope = 'col';
    }
    const body = element('tbody', undefined, table);
    for (const values of rows) {
        const row = element('tr', undefined, body);
        element('th', values[0], row).scope = 'row';
        for (const value of values.slice(1)) element('td', value, row);
    }
}

const number = Intl.NumberFormat('ru', { maximumFractionDigits: 2 });
const percent = score => `${number.format(score * 100)} %`;

function showResult(result) {
    lastResult = result;
    const cards = byId('scores');
    cards.replaceChildren();
    for (const [title, value] of [
        ['Ожидаемый балл', percent(result.scores.expected)],
        ['Балл при трудных билетах', percent(result.scores.worst)],
        ['Время расчёта', `${number.format(result.log.durationMs / 1000)} с`],
    ]) {
        const card = element('div', title, cards);
        card.className = 'score';
        element('strong', value, card);
    }

    const task = result.log.input;
    const columns = ['Предмет', ...task.hours.map((_, index) => `День ${index + 1}`), 'Ожидаемый балл'];
    const schedule = result.plan.map((row, index) => [
        task.subjects[index].name,
        ...row.map(value => number.format(value)),
        percent(result.subjectScores[index].expected),
    ]);
    buildTable(byId('schedule'), 'Расписание по предметам', columns, schedule);
    const strategies = [
        ['План системы', result.scores],
        ['Поровну', result.strategies.equal.scores],
        ['Сначала ближайший экзамен', result.strategies.nearest.scores],
    ];
    const comparison = strategies.map(([name, scores]) => [
        name, percent(scores.expected), percent(scores.worst),
    ]);
    buildTable(
        byId('comparison'), 'Сравнение стратегий',
        ['План', 'Ожидаемый балл', 'Трудные билеты'], comparison,
    );
    const notes = ['Лимиты часов и сроки экзаменов соблюдены.', ...result.log.warnings];
    byId('result-note').textContent = notes.join(' ');
    byId('log').textContent = JSON.stringify(result.log, null, 2);
    results.hidden = false;
    results.focus();
}

function finish() {
    controls.disabled = false;
    status.hidden = true;
}

function getWorker() {
    if (worker) return worker;
    worker = new Worker(new URL('./python-worker.js', import.meta.url), { type: 'module' });
    worker.addEventListener('message', ({ data }) => {
        finish();
        if (data.type === 'error') showErrors([{ message: data.message }]);
        else if (data.result.status === 'ok') showResult(data.result);
        else showErrors(data.result.errors);
    });
    worker.addEventListener('error', () => {
        worker.terminate();
        worker = undefined;
        finish();
        showErrors([{ message: 'Не удалось запустить расчёт. Обновите страницу и попробуйте ещё раз.' }]);
    });
    return worker;
}

byId('task-form').addEventListener('submit', event => {
    event.preventDefault();
    resetResponse();
    const days = daysInput.valueAsNumber;
    if (!Number.isInteger(days) || days < 1 || days > 14) {
        showErrors([{ field: 'days', message: 'Введите целое число от 1 до 14.' }]);
        return;
    }
    renderHours();
    const task = readTask();
    controls.disabled = true;
    status.hidden = false;
    status.textContent = 'Выполняется расчёт…';
    if (task.subjects.length >= 4) {
        status.textContent += ' Для четырёх и более предметов расчёт может занять больше времени.';
    }
    try {
        getWorker().postMessage(task);
    } catch (error) {
        finish();
        showErrors([{ message: 'Откройте веб-страницу по адресу HTTP или HTTPS, чтобы запустить расчёт.' }]);
    }
});

byId('task-form').addEventListener('input', resetResponse);
daysInput.addEventListener('change', () => renderHours());
byId('add-subject').addEventListener('click', () => {
    addSubject();
    resetResponse();
});
byId('fill-example').addEventListener('click', () => {
    subjects.replaceChildren();
    const exampleSubjects = [
        ['Математика', 4, 20],
        ['Физика', 6, 50],
        ['Программирование', 8, 35],
    ];
    for (const [name, examDay, readiness] of exampleSubjects) {
        addSubject({ name, examDay, readiness, k: 0.3, weight: 1 });
    }
    daysInput.value = 7;
    byId('h-max').value = 4;
    byId('criterion').value = 'expected';
    byId('mode').value = 'refined';
    renderHours([6, 6, 6, 6, 5, 5, 4]);
    resetScenarios();
    resetResponse();
});
byId('download').addEventListener('click', () => {
    if (!lastResult) return;
    const file = new Blob([JSON.stringify(lastResult, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(file);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'exam-prep-plan.json';
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
});

const fieldNames = [['days', 'days'], ['h-max', 'hMax'], ['criterion', 'criterion'], ['mode', 'mode']];
for (const [id, field] of fieldNames) {
    byId(id).dataset.field = field;
}
addSubject();
renderHours();
resetScenarios();
