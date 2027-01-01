"""Measure two real inspect-only sessions against the same reproduced negative result."""
import asyncio
from collections import Counter
import hashlib
import json
import sys
import unittest
from unittest.mock import patch

import agent_api
from test_agent_workflow import private_file
from test_mcp_stdio import SDK_AVAILABLE, ROOT, initialize
from test_tuldok_project_assessment import policy
from test_tuldok_project_http import Served
from tuldok_project import replay, v1


AUTHOR = dict(question='Did we reach zero error?', outcome='Yes.', evidence='Validation scores.',
              limitation='One fixture.', next_experiment='Run another seed.')


@unittest.skipUnless(SDK_AVAILABLE, 'Requires the locked MCP environment')
class StudyHandoff(Served):
    def test_open_check_expand_and_refuse_stale_selection(self):
        criteria = policy()
        criteria['objectives'][1]['at_most'] = 0
        self.edit('benchmarks/score', lambda d: d.update(assessment=criteria))
        self.commit('Require zero error before running the benchmark.')
        self.build_all()
        note = self.folder / 'notes/validation-case.md'
        note.parent.mkdir(exist_ok=True)
        with v1.Project(self.folder) as project:
            note.write_text(project.handoff(['benchmarks/score'], study=AUTHOR))

        token = self.temporary / 'reader'
        private_file(token, self.reader['token'].encode('ascii'))
        config = self.temporary / 'reader.json'
        settings = dict(token_file=str(token), endpoint=self.base_url, catalog_id=self.catalog_id)
        private_file(config, json.dumps(settings).encode())
        before = self.runs(), self.products()
        full, original = asyncio.run(self.session(config, scoped=False))
        scoped, selected = asyncio.run(self.session(config, scoped=True))
        self.assertEqual(original, selected)
        self.assertEqual(before, (self.runs(), self.products()))
        self.assertLessEqual(scoped['listing'] * 100, full['listing'] * 15)
        self.assertLessEqual(full['listing'], 210 * 1024)
        self.assertLessEqual(scoped['listing'], 22 * 1024)
        self.assertLessEqual(scoped['refresh'], 52 * 1024)
        self.assertLessEqual(scoped['load'] + scoped['changed'], 1024)
        for route in (full, scoped):
            for stage, limit in dict(initialize=256, summary=2560, receipt=3072, detail=22528, stale=512).items():
                with self.subTest(stage=stage, scoped='refresh' in route):
                    self.assertLessEqual(route[stage], limit)

    async def session(self, config, *, scoped):
        args = ['--project-tools', 'research'] if scoped else []
        process = await asyncio.create_subprocess_exec(
            sys.executable, 'mcp_stdio.py', '--config', str(config), *args, cwd=ROOT,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, limit=512 * 1024)
        try:
            with patch.object(self.host.service, 'call', wraps=self.host.service.call) as calls, \
                    patch.object(replay, 'inspect_comparison', wraps=replay.inspect_comparison) as checks:
                result = await asyncio.wait_for(self.exchange(process, scoped, calls, checks), timeout=60)
            process.stdin.close()
            self.assertEqual(await asyncio.wait_for(process.wait(), timeout=10), 0)
            return result
        finally:
            if process.returncode is None:
                process.kill()
                await process.communicate()

    async def exchange(self, process, scoped, calls, checks):
        requests, responses = {}, {}

        async def rpc(stage, method, **params):
            message = dict(jsonrpc='2.0', method=method, params=params)
            if method != 'notifications/initialized':
                message['id'] = len(requests) + 1
            data = json.dumps(message, separators=(',', ':')).encode() + b'\n'
            requests[stage] = len(data)
            process.stdin.write(data)
            await process.stdin.drain()
            if 'id' not in message:
                return
            line = await process.stdout.readline()
            self.assertTrue(line, f'Agent bridge closed before replying to {stage}.')
            responses[stage] = len(line)
            reply = json.loads(line)
            self.assertEqual(reply['id'], message['id'])
            return reply['result']

        async def tool(stage, name, arguments, status=200):
            answer = await rpc(stage, 'tools/call', name=name, arguments=arguments)
            payload = answer['structuredContent']
            self.assertEqual(json.loads(answer['content'][0]['text']), payload)
            self.assertEqual(payload['status'], status)
            return payload['result']

        async def listing(stage, count):
            tools = (await rpc(stage, 'tools/list'))['tools']
            names = {item['name'] for item in tools}
            self.assertEqual(len(names), len(tools))
            self.assertEqual(len(names), count)
            self.assertIn('project_summary', names)
            return names

        await rpc('initialize', 'initialize', **initialize()['params'])
        await rpc('ready', 'notifications/initialized')
        names = await listing('listing', 14 if scoped else 127)
        self.assertEqual('project_request_checkpoint_stop' in names, not scoped)
        summary = await tool('summary', 'project_summary', dict(research={}))
        research = summary['research']
        self.assertEqual(research['state'], 'unchecked')
        self.assertEqual(research['author'], AUTHOR)
        if scoped:
            self.assertNotIn('project_saved_case', names)
            self.assertNotIn('project_request_build', names)
            await tool('load', 'tuldok_add_tools', dict(group='evidence'))
            changed = await process.stdout.readline()
            responses['changed'] = len(changed)
            self.assertEqual(json.loads(changed), dict(jsonrpc='2.0', method='notifications/tools/list_changed'))
            names = await listing('refresh', 25)
        self.assertIn('project_saved_case', names)
        self.assertEqual(checks.call_count, 0)
        choice = research['verify']
        result = await tool('receipt', 'project_saved_case', dict(choice, receipt_only=True))
        receipt = result['receipt']
        self.assertEqual(checks.call_count, 1)
        self.assertEqual([c.args[0] for c in calls.call_args_list], ['summary', 'saved_case'])
        self.assertEqual(receipt['coverage']['validation'], 'matched')
        self.assertEqual(receipt['producers'], {'cited-run': 2})
        self.assertEqual(receipt['objectives'], {'missed': 2})
        self.assertEqual(set(receipt['findings']), v1.StudyFindings.__required_keys__)
        self.assertEqual(receipt['findings'], dict(coverage='matched', producers='cited', producer_scope='checked',
                                                   objectives='missed', interpretation='unchecked'))
        detail = await tool('detail', 'project_saved_case', dict(choice, expected_report_sha256=receipt['report_sha256']))
        self.assertEqual(checks.call_count, 2)
        self.assertEqual(hashlib.sha256(agent_api.encoded(detail)).hexdigest(), receipt['report_sha256'])
        report = detail['study']['comparison']
        self.assertEqual(report['coverage'], receipt['coverage'])
        self.assertEqual({row['producer'] for row in report['files']}, {'cited-run'})
        rules = Counter(rule['status'] for row in report['assessments'] for rule in row['objectives'])
        self.assertEqual(rules, receipt['objectives'])
        stale = await tool('stale', 'project_saved_case', dict(choice, check='0'*64, receipt_only=True), status=409)
        self.assertEqual(stale['code'], 'stale')
        self.assertNotIn('receipt', stale)
        self.assertNotIn('findings', stale)
        self.assertEqual(checks.call_count, 2)
        operations = [c.args[0] for c in calls.call_args_list]
        self.assertEqual(operations, ['summary', 'saved_case', 'saved_case', 'saved_case'])
        print('Study handoff', json.dumps(dict(scoped=scoped, request_bytes=requests, response_bytes=responses,
                                               operations=operations, comparisons=checks.call_count)))
        return responses, (summary, result, detail)
