"""Protocol boundary tests, with an authored HTTP stub (not workflow acceptance).

Real SDK processes/clients are exercised only in the optional agent environment.
Public authenticated HTTP/domain acceptance is owned by test_agent_workflow.
"""
import importlib.util
import json
import os
from pathlib import Path
import select
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import mcp_stdio as bridge

SDK_AVAILABLE = all(importlib.util.find_spec(name) for name in ('mcp', 'anyio', 'jsonschema'))
CHILD = r'''
import os, time, anyio, copy
import agent_api
from mcp_stdio import serve
if os.environ.get('TULDOK_TEST_NEW_VERSION'):
    operation=copy.deepcopy(agent_api._CONTRACTS['context.get'][1])
    operation['inputSchema']={'type':'object','properties':{'future':{'type':'boolean'}},
                              'required':['future'],'additionalProperties':False}
    agent_api._CONTRACTS['context.get'][2]=operation
class AuthoredClient:
    def selected_contracts(self):
        return ({'context.get':1} if os.environ.get('TULDOK_TEST_CONTEXT_ONLY') else
                {name:1 for name in agent_api._CONTRACTS})
    def tool_definitions(self):
        return agent_api.tool_definitions(self.selected_contracts())
    def call(self, name, arguments):
        gate = os.environ.get('TULDOK_TEST_GATE')
        if gate:
            deadline = time.monotonic() + 10
            while not os.path.exists(gate):
                if time.monotonic() >= deadline:
                    raise RuntimeError('Authored test gate deadline')
                time.sleep(0.01)
        time.sleep(float(os.environ.get('TULDOK_TEST_DELAY', '0')))
        if os.environ.get('TULDOK_TEST_FAIL'):
            raise RuntimeError('SECRET_AUTH_TOKEN_MUST_NOT_LEAK')
        return {'status': 200, 'result': {'dataset_id': 'a' * 32, 'mode': 'real', 'observed': name,
            'payload': 'x' * int(os.environ.get('TULDOK_TEST_PAYLOAD', '0'))}}
anyio.run(serve, AuthoredClient())
'''


PROJECT_CHILD = r'''
import os, anyio
import agent_api
from mcp_stdio import serve
from mcp_project_tools import ProjectTools

selected = {name:1 for name in ('identity.get','context.get','project.summary','project.definition',
                                 'project.request_build','project.approve_build','project.decision_review')}

class ProjectClient:
    def selected_contracts(self):
        return selected

    def call(self, name, arguments):
        assert name == 'project_definition'
        fields = agent_api.operation(name,1)['outputSchema']['oneOf'][0]['properties']['result']['required']
        return {'status':200,'result':dict.fromkeys(fields,'fixture')}

groups = ProjectTools(selected, {'kind':'agent','scopes':['inspect']}, [os.environ['TULDOK_TEST_PROJECT']])
anyio.run(serve, ProjectClient(), 0, 1, None, groups)
'''


def request(method, request_id=1, params=None):
    value = {'jsonrpc': '2.0', 'id': request_id, 'method': method}
    if params is not None:
        value['params'] = params
    return value


def initialize(version='2025-06-18'):
    return request('initialize', params={'protocolVersion': version, 'capabilities': {},
        'clientInfo': {'name': 'authored-protocol-test', 'version': '1'}})


class FramingTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform.startswith('linux'), 'Linux pipe capacity controls required')
    def test_output_pipe_capacity_is_bounded_and_optional(self):
        import fcntl
        from unittest.mock import patch
        read_fd, write_fd = os.pipe()
        self.addCleanup(os.close, read_fd)
        self.addCleanup(os.close, write_fd)
        original = fcntl.fcntl(write_fd, fcntl.F_GETPIPE_SZ)
        actual = bridge.prepare_output_pipe(write_fd)
        self.assertGreaterEqual(actual, original)
        self.assertLessEqual(actual, max(original, bridge.OUTPUT_PIPE_BYTES))
        def unavailable(fd, action, *values):
            if action == fcntl.F_SETPIPE_SZ:
                raise PermissionError('Authored unavailable capacity')
            return 65536
        with patch('fcntl.fcntl', side_effect=unavailable):
            self.assertEqual(bridge.prepare_output_pipe(write_fd), 65536)
        self.assertIsNone(bridge.prepare_output_pipe(-1))

    def test_strict_json_bounds_unicode_duplicates_and_finite_values(self):
        self.assertEqual(bridge.parse_frame(b'{"id":1}\n'), {'id': 1})
        bad = [b'{"x":1,"x":2}\n', b'{"x":NaN}\n', b'{"x":1e999}\n',
               b'{"x":"\\ud800"}\n', b'\xff\n', b'{}', b'[]\n', b'null\n',
               b'{"x":' + b'[' * 66 + b'0' + b']' * 66 + b'}\n',
               b' ' * bridge.INPUT_LIMIT + b'{}\n']
        for raw in bad:
            with self.subTest(raw=raw[:60]), self.assertRaises(bridge.FrameError):
                bridge.parse_frame(raw)

    def test_nul_in_initialize_metadata_and_object_keys_is_refused(self):
        for value in (initialize(), {'jsonrpc': '2.0', 'method': 'ping', 'params': {'_meta': {'bad\x00key': 1}}}):
            if value.get('method') == 'initialize':
                value['params']['clientInfo']['name'] = 'client\x00name'
            with self.subTest(value=value), self.assertRaisesRegex(bridge.FrameError, 'NUL'):
                bridge.parse_frame(json.dumps(value).encode('utf-8') + b'\n')

    def test_profile_negotiates_only_admitted_version_and_requires_notification(self):
        profile = bridge.Profile(['context_get'])
        forwarded, error = profile.accept(initialize('1999-01-01'))
        self.assertIsNone(error)
        self.assertEqual(forwarded['params']['protocolVersion'], bridge.PROTOCOL_VERSION)
        profile.admitted(forwarded)
        self.assertEqual(profile.accept(request('tools/list', 2))[1]['error']['code'], -32000)
        profile.replied({'id': 1, 'result': {}})
        self.assertIsNotNone(profile.accept(request('tools/list', 2))[1])
        profile.accept({'jsonrpc': '2.0', 'method': 'notifications/initialized'})
        self.assertEqual(profile.accept(request('tools/list', 2)), (request('tools/list', 2), None))
        self.assertIsNotNone(profile.accept(initialize())[1])

    def test_invalid_ids_unknown_notifications_and_methods(self):
        profile = bridge.Profile([])
        for bad in (True, 1.2, None, 2 ** 54, 'x' * 129):
            with self.subTest(bad=bad):
                self.assertEqual(profile.accept(request('ping', bad))[1]['error']['code'], -32600)
        self.assertEqual(profile.accept(request('ping', '')), (request('ping', ''), None))
        self.assertEqual(profile.accept({'jsonrpc': '2.0', 'method': 'notifications/future'}), (None, None))
        self.assertEqual(profile.accept(request('resources/list'))[1]['error']['code'], -32601)

    def test_malformed_tool_names_and_arguments_are_typed_refusals(self):
        profile = bridge.Profile(['context_get'])
        profile.state = 'ready'
        for name in ([], {}, None, True, 1):
            with self.subTest(name=name):
                value, refusal = profile.accept(request('tools/call', 2, {'name': name, 'arguments': {}}))
                self.assertIsNone(value)
                self.assertEqual(refusal['error']['code'], -32602)
        for arguments in ([], None, 'text', True):
            with self.subTest(arguments=arguments):
                value, refusal = profile.accept(request('tools/call', 2, {'name': 'context_get', 'arguments': arguments}))
                self.assertIsNone(value)
                self.assertEqual(refusal['error']['code'], -32602)

    def test_final_encoding_cap_counts_structured_and_text_copies(self):
        value = {'data': 'x' * (bridge.OUTPUT_LIMIT // 2)}
        result = {'structuredContent': value, 'content': [{'type': 'text', 'text': json.dumps(value)}]}
        with self.assertRaises(bridge.FrameError):
            bridge.encode_response({'jsonrpc': '2.0', 'id': 1, 'result': result})


@unittest.skipUnless(SDK_AVAILABLE, 'Optional MCP environment required; skipped tests are not protocol qualification')
class SDKProcessTests(unittest.TestCase):
    def test_specialist_menu_describes_only_negotiated_and_permitted_tools(self):
        import agent_api as api
        from mcp_project_tools import ADD_TOOLS, ProjectTools

        selected = api.negotiate(api.capabilities('b'*32, profile='project_folder'), 'b'*32)
        for scopes in (['inspect'], ['inspect', 'cancel', 'edit'], ['inspect', 'execute']):
            profile = ProjectTools(selected, dict(kind='agent', scopes=scopes), ['research'])
            menu = next(t for t in profile.definitions() if t['name'] == ADD_TOOLS)
            entries = dict(line.split(' — ') for line in menu['description'].splitlines()[1:])
            self.assertEqual(list(entries), menu['inputSchema']['properties']['group']['enum'])
            self.assertIn('paired training seeds', entries['statistics'])
            self.assertEqual('Inspect only' in menu['description'], scopes == ['inspect'])
            self.assertEqual('save' in entries['definitions'].split(', '), 'edit' in scopes)
            self.assertEqual('cancel runs' in entries['training'], 'cancel' in scopes)
            self.assertEqual('save before stopping' in entries['training'], 'cancel' in scopes)
            for group in profile.offered:
                profile.add(group)
            self.assertNotIn('approve_build', entries['setup'])
            self.assertEqual(next(t for t in profile.definitions() if t['name'] == ADD_TOOLS), menu)

        old = ProjectTools({'project.summary': 1, 'project.intervals': 1, 'project.save': 1},
                           dict(kind='agent', scopes=['inspect']), ['research'])
        menu = next(t for t in old.definitions() if t['name'] == ADD_TOOLS)
        self.assertEqual(menu['description'].splitlines()[1:], ['statistics — case intervals only'])
        self.assertEqual(old.add('statistics'), ['project_intervals'])

        partial = ProjectTools({'project.summary': 1, 'project.graph': 1, 'project.training_budget': 1},
                               dict(kind='agent', scopes=['inspect', 'edit', 'cancel']), ['research'])
        menu = next(t for t in partial.definitions() if t['name'] == ADD_TOOLS)
        self.assertEqual(menu['description'].splitlines()[1:], ['definitions — graph', 'training — budgets'])

    def test_project_groups_cover_exact_negotiated_operations_and_filter_authority(self):
        import agent_api as api
        from mcp_project_tools import GROUPS, ProjectTools

        classified = [name for names in GROUPS.values() for name in names]
        self.assertCountEqual(classified, api.PROJECT_FOLDER_OPERATIONS)
        selected = api.negotiate(api.capabilities('b'*32, profile='project_folder'), 'b'*32)
        for scopes in (['inspect'], ['inspect','execute'], ['inspect','edit','cancel']):
            available = {name: version for name,version in selected.items()
                         if set(api.operation(name,version)['scopes']) <= set(scopes)}
            profile = ProjectTools(selected, dict(kind='agent',scopes=scopes), ['research'])
            self.assertEqual('project_request_build' in profile.names, 'execute' in scopes)
            for group in profile.offered:
                profile.add(group)
            listed = [tool for tool in profile.definitions() if tool['name'] != 'tuldok_add_tools']
            self.assertEqual(listed, api.tool_definitions(available))
        for identity in ({}, {'kind':'owner','scopes':['inspect']}, {'kind':'agent','scopes':'inspect'},
                         {'kind':'agent','scopes':['inspect','approve-execution']},
                         {'kind':'agent','scopes':['inspect',[]]}, {'kind':'agent','scopes':['execute']}):
            with self.assertRaises(ValueError):
                ProjectTools(selected, identity, ['research'])
        with self.assertRaises(ValueError):
            ProjectTools({'projects.list':1}, dict(kind='agent',scopes=['inspect']), ['research'])

    def test_startup_can_name_one_permitted_tool_without_loading_its_group(self):
        import agent_api as api
        from mcp_project_tools import ProjectTools

        selected = api.negotiate(api.capabilities('b'*32, profile='project_folder'), 'b'*32)
        identity = dict(kind='agent', scopes=['inspect'])
        research = ProjectTools(selected, identity, ['research'])
        choice = 'project_saved_case'
        profile = ProjectTools(selected, identity, [choice, choice])
        self.assertEqual(profile.names, research.names | {choice})
        listed = [t for t in profile.definitions() if t['name'] == choice]
        self.assertEqual(listed, api.tool_definitions({'project.saved_case': selected['project.saved_case']}))
        self.assertNotIn('project_resume', profile.names)
        with self.assertRaises(ValueError):
            profile.validate({'group': choice})
        added = profile.add('evidence')
        self.assertIn('project_resume', added)
        self.assertNotIn(choice, added)
        self.assertEqual(profile.definitions(), ProjectTools(selected, identity, ['evidence']).definitions())
        mixed = ProjectTools(selected, identity, ['statistics', choice])
        self.assertEqual(mixed.names, ProjectTools(selected, identity, ['statistics']).names | {choice})

        for name in ('project_request_build', 'project_approve_build', 'project_cancel_run',
                     'project_experiment_notes', 'project.saved_case', 'projects_list', 'tuldok_add_tools',
                     'project_missing', 'project_'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                ProjectTools(selected, identity, [name])
        with self.assertRaises(ValueError):
            ProjectTools({'project.summary': 1}, identity, [choice])
        old = ProjectTools({'project.summary': 1, 'project.saved_case': 1}, identity, [choice])
        self.assertIn(api.tool_definitions({'project.saved_case': 1})[0], old.definitions())
        self.assertEqual(old.add('evidence'), [])

    def test_unavailable_named_preload_stops_startup_before_serving(self):
        from contextlib import redirect_stderr
        from io import StringIO
        from unittest.mock import patch

        import agent_api as api
        with patch.object(api.AgentClient, 'from_config') as connect, patch('anyio.run') as start:
            client = connect.return_value
            client.bootstrap.return_value = {'identity': {'kind': 'agent', 'scopes': ['inspect']}}
            client.selected_contracts.return_value = {'project.summary': 1, 'project.request_build': 1}
            for tool in ('project_request_build', 'project_saved_case'):
                error = StringIO()
                with self.subTest(tool=tool), redirect_stderr(error):
                    result = bridge.main(['--config', 'private.json', '--project-tools', 'research',
                                          '--project-tools', tool])
                    self.assertEqual(result, 1)
                    self.assertIn('available groups or tools', error.getvalue())
                    self.assertNotIn('private.json', error.getvalue())
            start.assert_not_called()
            client.call.assert_not_called()

    def test_named_preload_is_callable_in_a_static_session(self):
        process = self.start(TULDOK_TEST_PROJECT='project_definition')
        self.send(process, initialize())
        self.assertIn('result', self.read(process))
        self.send(process, {'jsonrpc':'2.0','method':'notifications/initialized'})
        self.send(process, request('tools/list', 2, {}))
        names = [t['name'] for t in self.read(process)['result']['tools']]
        self.assertEqual(names.count('project_definition'), 1)
        self.assertNotIn('project_request_build', names)
        self.send(process, request('tools/call', 3, dict(name='project_definition',
                                                         arguments=dict(reference='recipes/a'))))
        self.assertFalse(self.read(process)['result']['isError'])

    def test_project_session_can_load_only_available_specialists(self):
        import agent_api as api
        process = self.start(TULDOK_TEST_PROJECT='research')
        def exchange(method, params):
            self.send(process, request(method, 2, params))
            return self.read(process)
        def call(name, **arguments):
            return exchange('tools/call', dict(name=name,arguments=arguments))
        def listed():
            return {t['name']:t for t in exchange('tools/list', {})['result']['tools']}

        self.send(process, initialize())
        self.assertTrue(self.read(process)['result']['capabilities']['tools']['listChanged'])
        self.send(process, {'jsonrpc':'2.0','method':'notifications/initialized'})
        before = listed()
        self.assertEqual(set(before), {'identity_get','context_get','project_summary',
                                      'project_decision_review','tuldok_add_tools'})
        self.assertEqual(before['project_decision_review']['inputSchema'],
                         api.operation('project.decision_review',1)['inputSchema'])
        self.assertEqual(before['tuldok_add_tools']['inputSchema']['properties']['group']['enum'], ['definitions'])
        for name in ('project_definition','project_request_build','project_approve_build','projects_list'):
            self.assertEqual(call(name)['error']['code'], -32602)
        for args in ({}, {'group':[]}, {'group':'training'}, {'group':'unknown'},
                     {'group':'definitions','grant':True}):
            self.assertEqual(call('tuldok_add_tools', **args)['error']['code'], -32602)
        self.assertEqual(listed(),before)
        reply = call('tuldok_add_tools', group='definitions')['result']
        self.assertFalse(reply['isError'])
        self.assertEqual(reply['structuredContent']['result']['added'], ['project_definition'])
        self.assertEqual(self.read(process), {'jsonrpc':'2.0','method':'notifications/tools/list_changed'})
        self.assertEqual(set(listed())-set(before), {'project_definition'})
        again = call('tuldok_add_tools', group='definitions')['result']
        self.assertEqual(again['structuredContent']['result']['added'], [])
        self.assertFalse(call('project_definition', reference='recipes/a')['result']['isError'])
        self.assertEqual(call('project_request_build')['error']['code'], -32602)

    def test_official_sdk_can_relist_after_a_group_change(self):
        import anyio
        from mcp import ClientSession, StdioServerParameters, types
        from mcp.client.stdio import stdio_client

        async def exercise():
            changed = anyio.Event()

            async def received(message):
                if isinstance(message, types.ServerNotification) and isinstance(
                        message.root, types.ToolListChangedNotification):
                    changed.set()

            params = StdioServerParameters(command=sys.executable, args=['-c', PROJECT_CHILD],
                                           cwd=str(ROOT), env={'TULDOK_TEST_PROJECT': 'research'})
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write, message_handler=received) as session:
                    await session.initialize()
                    self.assertNotIn('project_definition', [t.name for t in (await session.list_tools()).tools])
                    answer = await session.call_tool('tuldok_add_tools', {'group':'definitions'})
                    self.assertFalse(answer.isError)
                    with anyio.fail_after(5):
                        await changed.wait()
                    self.assertIn('project_definition', [t.name for t in (await session.list_tools()).tools])
                    answer = await session.call_tool('project_definition', {'reference':'steps/a'})
                    self.assertFalse(answer.isError)
        anyio.run(exercise)

    def test_project_groups_at_startup_work_with_a_static_client(self):
        process = self.start(TULDOK_TEST_PROJECT='definitions')
        self.send(process, initialize())
        self.assertIn('result',self.read(process))
        self.send(process, {'jsonrpc':'2.0','method':'notifications/initialized'})
        self.send(process, request('tools/list',2))
        names = {t['name'] for t in self.read(process)['result']['tools']}
        self.assertIn('project_definition', names)
        self.assertIn('project_summary', names)
        self.assertNotIn('project_approve_build', names)

    def test_bound_recipe_uses_the_same_selected_contract(self):
        import agent_api as api
        from mcp.types import Tool
        selected=api.negotiate(api.capabilities('b'*32),'b'*32)
        self.assertEqual(selected['recipes.inspect'],4)
        for contracts in ({'recipes.inspect':2},{'recipes.inspect':3},selected):
            version=contracts['recipes.inspect']
            with self.subTest(version=version):
                definition=next(item for item in api.tool_definitions(contracts)
                                if item['name']==api.operation('recipes.inspect')['mcp_name'])
                tool=Tool.model_validate(definition)
                contract=api.operation('recipes.inspect',version)
                self.assertEqual(tool.outputSchema,contract['outputSchema'])
                self.assertEqual(tool.inputSchema,contract['inputSchema'])

    def start(self, **env):
        child = PROJECT_CHILD if 'TULDOK_TEST_PROJECT' in env else CHILD
        process = subprocess.Popen([sys.executable, '-c', child], cwd=ROOT,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            env=dict(os.environ, **env))
        self.addCleanup(self.cleanup, process)
        return process

    def cleanup(self, process):
        if process.stdin is not None and process.stdin.closed:
            process.stdin = None
        if process.poll() is None:
            process.terminate()
        try:
            process.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate(timeout=5)

    def send(self, process, value):
        process.stdin.write(json.dumps(value).encode() + b'\n')
        process.stdin.flush()

    def read(self, process, timeout=8):
        deadline = time.monotonic() + timeout
        raw = bytearray()
        while not raw.endswith(b'\n'):
            remaining = deadline - time.monotonic()
            self.assertGreater(remaining, 0, 'Protocol reply exceeded test deadline')
            ready, _, _ = select.select([process.stdout], [], [], remaining)
            self.assertTrue(ready, 'No protocol reply')
            block = os.read(process.stdout.fileno(), 1)
            self.assertTrue(block, 'Bridge closed before reply')
            raw.extend(block)
            self.assertLessEqual(len(raw), bridge.OUTPUT_LIMIT)
        return json.loads(raw)

    def ready(self, process, version=bridge.PROTOCOL_VERSION):
        self.send(process, initialize(version))
        value = self.read(process)
        self.assertEqual(value['result']['protocolVersion'], bridge.PROTOCOL_VERSION)
        self.assertEqual(value['result']['capabilities'], {'tools': {}})
        self.send(process, {'jsonrpc': '2.0', 'method': 'notifications/initialized'})
        return value

    def test_real_sdk_lifecycle_versions_and_closed_capabilities(self):
        for version in ('2025-06-18', '2024-11-05', '2099-01-01'):
            with self.subTest(version=version):
                process = self.start()
                self.ready(process, version)
                self.send(process, request('ping', 2))
                self.assertEqual(self.read(process)['result'], {})
                self.send(process, request('ping', ''))
                self.assertEqual(self.read(process), {'jsonrpc': '2.0', 'id': '', 'result': {}})
                self.send(process, initialize())
                self.assertIn('error', self.read(process))
                process.stdin.close()
                self.assertEqual(process.wait(timeout=8), 0)
                self.assertEqual(process.stderr.read(), b'')

    def test_selected_tools_and_older_selected_schema_are_used_by_real_sdk(self):
        process=self.start(TULDOK_TEST_CONTEXT_ONLY='1',TULDOK_TEST_NEW_VERSION='1')
        self.ready(process)
        self.send(process,request('tools/list',2))
        tools=self.read(process)['result']['tools']
        self.assertEqual([item['name'] for item in tools],['context_get'])
        self.send(process,request('tools/call',3,{'name':'context_get','arguments':{}}))
        result=self.read(process)['result']
        self.assertEqual(result['structuredContent']['status'],200)
        self.assertFalse(result['isError'])
        self.send(process,request('tools/call',4,{'name':'projects_open','arguments':{}}))
        self.assertEqual(self.read(process)['error']['code'],-32602)

    def test_invalid_schema_is_protocol_error_and_never_dispatched(self):
        process = self.start()
        self.ready(process)
        self.send(process, request('tools/call', 2, {'name': 'context_get', 'arguments': {'unexpected': True}}))
        result = self.read(process)
        self.assertEqual(result, {'jsonrpc': '2.0', 'id': 2,
            'error': {'code': -32602, 'message': 'Invalid tool arguments'}})
        self.send(process, request('ping', 3))
        self.assertEqual(self.read(process)['result'], {})

    def test_unknown_method_malformed_json_and_incomplete_initialization(self):
        process = self.start()
        self.send(process, request('tools/list'))
        self.assertIn('error', self.read(process))
        process.stdin.write(b'{"jsonrpc":"2.0","id":1,"id":2,"method":"ping"}\n')
        process.stdin.flush()
        self.assertEqual(self.read(process)['error']['code'], -32700)
        self.send(process, request('resources/list', 3))
        self.assertEqual(self.read(process)['error']['code'], -32601)
        self.ready(process)
        for name in ([], {}):
            self.send(process, request('tools/call', 4, {'name': name, 'arguments': {}}))
            self.assertEqual(self.read(process)['error']['code'], -32602)
        self.send(process, request('tools/call', 4, {'name': 'unknown', 'arguments': {}}))
        self.assertEqual(self.read(process)['error']['code'], -32602)

    def test_serial_calls_refuse_overlap_and_do_not_retry_on_exception(self):
        process = self.start(TULDOK_TEST_DELAY='0.3', TULDOK_TEST_FAIL='1')
        self.ready(process)
        self.send(process, request('tools/call', 2, {'name': 'context_get', 'arguments': {}}))
        self.send(process, request('tools/call', 3, {'name': 'context_get', 'arguments': {}}))
        results = [self.read(process), self.read(process)]
        busy = next(item for item in results if item['id'] == 3)
        failed = next(item for item in results if item['id'] == 2)
        self.assertEqual(busy['error']['code'], -32000)
        self.assertEqual(failed['result']['structuredContent']['result']['code'], 'bridge_failure')
        self.assertNotIn('SECRET_AUTH', json.dumps(results))

    def test_duplicate_pending_id_refusal_does_not_consume_original_reply(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        gate = Path(directory.name) / 'release'
        process = self.start(TULDOK_TEST_GATE=str(gate))
        self.ready(process)
        self.send(process, request('tools/call', 2, {'name': 'context_get', 'arguments': {}}))
        self.send(process, request('ping', 2))
        refusal = self.read(process)
        self.assertEqual(refusal, {'jsonrpc': '2.0', 'id': None, 'error': {
            'code': -32600, 'message': 'Request ID is already in use'}})
        gate.touch()
        completed = self.read(process)
        self.assertEqual(completed['id'], 2)
        self.assertEqual(completed['result']['structuredContent']['status'], 200)
        self.send(process, request('ping', 3))
        self.assertEqual(self.read(process), {'jsonrpc': '2.0', 'id': 3, 'result': {}})

    def test_completed_request_id_can_be_reused_for_a_distinct_call(self):
        process = self.start()
        self.ready(process)
        for _ in range(2):
            self.send(process, request('tools/call', 2, {'name': 'context_get', 'arguments': {}}))
            completed = self.read(process)
            self.assertEqual(completed['id'], 2)
            self.assertEqual(completed['result']['structuredContent']['status'], 200)

    def test_partial_frame_at_eof_has_one_parse_refusal_and_no_raw_diagnostic(self):
        process = self.start()
        process.stdin.write(b'{"private_path":"/private/ISSUE59_SENTINEL"')
        process.stdin.close()
        self.assertEqual(self.read(process), {'jsonrpc': '2.0', 'id': None, 'error': {
            'code': -32700, 'message': 'Incomplete JSON line at EOF'}})
        self.assertEqual(process.wait(timeout=8), 0)
        self.assertEqual(process.stdout.read(), b'')
        self.assertEqual(process.stderr.read(), b'')

    def test_eof_and_oversized_line_are_bounded(self):
        process = self.start()
        process.stdin.write(b' ' * (bridge.INPUT_LIMIT + 1))
        process.stdin.flush()
        self.assertEqual(self.read(process)['error']['code'], -32700)
        process.stdin.close()
        self.assertEqual(process.wait(timeout=8), 0)

    def test_final_encoded_oversize_is_explicit_tool_error(self):
        process = self.start(TULDOK_TEST_PAYLOAD=str(17 * 1024 * 1024))
        self.ready(process)
        self.send(process, request('tools/call', 2, {'name': 'context_get', 'arguments': {}}))
        result = self.read(process)['result']
        self.assertTrue(result['isError'])
        self.assertEqual(result['structuredContent']['result']['code'], 'response_too_large')

    def test_official_sdk_client_negotiation_list_and_call(self):
        import anyio
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        async def exercise():
            params = StdioServerParameters(command=sys.executable, args=['-c', CHILD], cwd=str(ROOT))
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    initialized = await session.initialize()
                    self.assertEqual(initialized.protocolVersion, bridge.PROTOCOL_VERSION)
                    tools = await session.list_tools()
                    self.assertIn('context_get', [tool.name for tool in tools.tools])
                    result = await session.call_tool('context_get', {})
                    self.assertFalse(result.isError)
                    self.assertEqual(result.structuredContent['status'], 200)
        anyio.run(exercise)


if __name__ == '__main__':
    unittest.main()
