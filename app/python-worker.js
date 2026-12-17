const runtimeUrl = 'https://cdn.jsdelivr.net/pyodide/v0.29.2/full/pyodide.mjs';
const modules = ['__init__.py', 'validation.py', 'model.py', 'bellman.py', 'refinement.py', 'solve.py'];
let runtime;

async function loadRuntime() {
    const { loadPyodide } = await import(runtimeUrl);
    const py = await loadPyodide();
    py.FS.mkdir('/home/pyodide/optimizer');

    await Promise.all(modules.map(async name => {
        const response = await fetch(new URL(`./optimizer/${name}`, import.meta.url));
        if (!response.ok) throw new Error(`Не удалось загрузить ${name}.`);
        py.FS.writeFile(`/home/pyodide/optimizer/${name}`, await response.text(), { encoding: 'utf8' });
    }));

    py.runPython("import sys, json\nsys.path.insert(0, '/home/pyodide')\nfrom optimizer import solve");
    return py;
}

self.addEventListener('message', async ({ data: task }) => {
    let py;
    try {
        runtime ??= loadRuntime();
        py = await runtime;
    } catch (error) {
        runtime = undefined;
        console.error(error);
        self.postMessage({
            type: 'error',
            message: 'Не удалось загрузить Python. Проверьте подключение к интернету и повторите расчёт.',
        });
        return;
    }

    try {
        py.globals.set('_task_json', JSON.stringify(task));
        const response = py.runPython(
            'json.dumps(solve(json.loads(_task_json)), ensure_ascii=False, allow_nan=False)',
        );
        self.postMessage({ type: 'result', result: JSON.parse(response) });
    } catch (error) {
        console.error(error);
        self.postMessage({
            type: 'error',
            message: 'Не удалось завершить расчёт. Проверьте исходные данные.',
        });
    } finally {
        py.globals.delete('_task_json');
    }
});
