"""Capture the actual discovery menu and check the available calls before grading."""
import json
from pathlib import Path
import sys

import agent_api as api
from mcp_project_tools import ADD_TOOLS, ProjectTools
from tasks import LIMITED, TASKS


def capture(name, selected, scopes):
    allowed = {key: version for key, version in selected.items()
               if set(api.operation(key, version)['scopes']) <= set(scopes)}
    profile = ProjectTools(selected, dict(kind='agent', scopes=scopes), ['research'])
    initial = profile.definitions()
    menu = next(t for t in initial if t['name'] == ADD_TOOLS)
    groups = menu['inputSchema']['properties']['group']['enum']
    available = {key: profile.add(key) for key in groups}
    assert [t for t in profile.definitions() if t['name'] != ADD_TOOLS] == api.tool_definitions(allowed)
    answers = []
    for _, method, version, group in TASKS:
        if allowed.get('project.' + method, 0) >= version:
            assert 'project_' + method in available[group]
            answers.append(group)
        else:
            answers.append('none')

    def size(tools):
        rows = [{key: t[key] for key in ('name', 'description', 'inputSchema')} for t in tools]
        return len(json.dumps(rows, ensure_ascii=False, separators=(',', ':')).encode())

    return dict(profile=name, menu=menu['description'], available=available, answers=answers,
                compact_bytes=size(initial), full_bytes=size(api.tool_definitions(selected)))


def profiles():
    selected = api.negotiate(api.capabilities('1'*32, profile='project_folder'), '1'*32)
    return [capture('inspect', selected, ['inspect']),
            capture('editor', selected, ['inspect', 'edit', 'cancel']),
            capture('limited', {'project.' + name: 1 for name in LIMITED}, ['inspect'])]


def prompts(before, after):
    rows = []
    for first, second in zip(before, after, strict=True):
        for key in ('profile', 'available', 'answers', 'full_bytes'):
            if first[key] != second[key]:
                raise ValueError('Selection changed')
        for style, data in [('before', first), ('after', second)]:
            prompt = ('Choose the one specialist group to load for each independent task. '
                      'Use none when the requested operation is unavailable. '
                      'Use only the menu supplied. Return eight space-separated group names or none, '
                      'in order, with no punctuation or explanation.\n\n' + data['menu'] + '\n\n'
                      + '\n'.join(f'{i}. {task[0]}' for i, task in enumerate(TASKS, 1)))
            rows.append(dict(item=data['profile'], style=style, prompt=prompt))
    return rows


if __name__ == '__main__':
    if len(sys.argv) == 1:
        print('[\n' + ',\n'.join(json.dumps(p, ensure_ascii=False, separators=(',', ':')) for p in profiles()) + '\n]')
    elif len(sys.argv) == 3:
        result = prompts(*(json.loads(Path(f).read_bytes()) for f in sys.argv[1:]))
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        raise SystemExit('Supply two menu captures to generate paired prompts, or no arguments for a new capture.')
