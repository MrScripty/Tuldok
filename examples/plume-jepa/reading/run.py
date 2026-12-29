"""Send fixed, independent prediction requests to a local CPU llama-server Unix socket."""
import hashlib
import http.client
import json
from pathlib import Path
import random
import socket
import sys
import time


class LocalHTTP(http.client.HTTPConnection):
    def __init__(self, path):
        super().__init__('localhost', timeout=120)
        self.path = path

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.path)


def predict(address, prompt):
    request = dict(messages=[dict(role='user', content=prompt)], temperature=0, seed=90210,
                   max_tokens=160, cache_prompt=False, stream=False)
    connection = LocalHTTP(address)
    try:
        connection.request('POST', '/v1/chat/completions', body=json.dumps(request),
                           headers={'Content-Type': 'application/json'})
        response = connection.getresponse()
        if response.status != 200:
            return dict(error=f'HTTP {response.status}')
        answer = json.loads(response.read(1024 * 1024))
        choice = answer['choices'][0]
        return dict(answer=choice['message']['content'], finish=choice['finish_reason'], usage=answer['usage'])
    except (OSError, ValueError, LookupError, TypeError, http.client.HTTPException) as error:
        return dict(error=type(error).__name__)
    finally:
        connection.close()


def run(address, inputs, model, output):
    items = json.loads(Path(inputs).read_bytes())
    random.Random({'qwen': 218, 'gemma': 219}[model]).shuffle(items)
    with Path(output).open('x', encoding='utf-8') as out:
        for item in items:
            prompt = item.pop('prompt')
            start = time.monotonic()
            response = predict(address, prompt)
            row = dict(model=model, **item, prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
                       elapsed_seconds=time.monotonic() - start, **response)
            print(json.dumps(row, allow_nan=False), file=out, flush=True)


if __name__ == '__main__':
    run(*sys.argv[1:])
