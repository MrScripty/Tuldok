"""Local Metaflow adapter for the generated CPU study commands."""
import json
import os
from pathlib import Path
import subprocess

from metaflow import FlowSpec, step


def launch(name):
    argv, variables = json.loads(Path('commands.json').read_bytes())[name]
    with Path('launches.log').open('a') as stream:
        print(name, file=stream)
    result = subprocess.run(argv, env={**os.environ, **variables}, cwd='code', stderr=subprocess.PIPE)
    if result.returncode:
        Path('failed.stderr').write_bytes(result.stderr)
        result.check_returncode()


class EvaluationFlow(FlowSpec):
    @step
    def start(self):
        launch('data')
        self.next(self.fit)

    @step
    def fit(self):
        launch('fit')
        self.next(self.end)

    @step
    def end(self):
        launch('evaluate')


if __name__ == '__main__':
    EvaluationFlow()
