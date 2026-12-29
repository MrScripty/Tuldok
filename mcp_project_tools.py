"""Optional session-local discovery over an authenticated project agent's contracts."""

ADD_TOOLS = 'tuldok_add_tools'

# Grouping affects visibility only. Schemas, scopes and dispatch stay in agent_api.
_GROUPS = {
    'research': ('Start here for project state, execution, diagnosis and results',
                 'summary check plan request_build wait_build runs progress products decision_review '
                 'results_overview results inspect_cases'),
    'definitions': ('Inspect sources, edit, vary and save',
                    'status definitions definition graph draft_branch draft_script draft_case_variant '
                    'keep_case_variant set_definition remove_definition revert_definition save resolve_conflict'),
    'workspace': ('Refresh, map and track activity', 'workspace_refresh activity map note'),
    'training': ('Check budgets, requests, run details and training logs',
                 'estimates training_budget run build_requests build_request build_request_status cancel_build '
                 'cancel_run stop_run training training_series training_histograms training_samples training_sample'),
    'evaluation': ('Inspect benchmark evidence, cases and reports',
                   'assess matching_cases benchmark_axes benchmark_evidence recipe_results values import_values '
                   'chart report output_figure output_table draft_benchmark_variant keep_benchmark_variant'),
    'statistics': ('Intervals across cases within each fit, paired matrix reports and sweeps',
                   'intervals preview_matrix keep_matrix matrix_report sweeps sweep check_trials'),
    'evidence': ('Verify, resume and hand off studies or review proposals',
                 'evidence handoff resume case_note case_followup case_link saved_case open_case_note '
                 'experiment_notes decision_proposal_plan decision_proposal_index decision_review_proposal'),
    'data': ('Records, embeddings and leakage',
             'records record inside embeddings embedding_map embedding_neighbours embedding_duplicates '
             'embedding_outliers embedding_leakage'),
    'models': ('Compare models, graphs and weights',
               'model_compare model_graph model_graph_overlay model_graph_compare weights weights_compare'),
    'spatial': ('Inspect arrays, tiles and fields', 'array_slice array_summary array_tiles fields field_compare'),
    'annotation': ('Labels, agreement and suggestions',
                   'annotation_tasks annotated_records annotation set_annotation revert_annotations suggestion_models '
                   'suggest_annotation annotation_sets annotation_agreement annotation_compare keep_annotation'),
    'serving': ('Serving sessions and prediction',
                'served serve_session serve_start serve_approve serve_stop serve_predict serve_values'),
    'setup': ('Environments and endpoints',
              'environments environment check_environment connect_environment disconnect_environment endpoint '
              'set_endpoint find_endpoints set_embedder approve_build decline_build'),
}
GROUPS = {group: tuple('project.' + name for name in names.split()) for group, (_, names) in _GROUPS.items()}


class ProjectTools:
    """Only add already negotiated tools. Start over on each connection."""

    def __init__(self, selected, identity, groups):
        import agent_api

        scopes = identity.get('scopes')
        if (identity.get('kind') != 'agent' or type(scopes) is not list or
                any(type(s) is not str for s in scopes) or len(scopes) != len(set(scopes)) or
                'inspect' not in scopes or set(scopes) & {'approve-review', 'approve-execution', 'admin'}):
            raise ValueError('Expected a scoped agent credential.')
        common = {'identity.get', 'context.get'}
        if 'project.summary' not in selected or not set(selected) <= agent_api.PROJECT_FOLDER_OPERATIONS | common:
            raise ValueError('Expected a project folder.')
        allowed = {name: version for name, version in selected.items()
                   if set(agent_api.operation(name, version)['scopes']) <= set(scopes)}
        self._tools = {name: agent_api.tool_definitions({name: version})[0]
                       for name, version in allowed.items()}
        self._active = common | set(GROUPS['research'])
        self.offered = [group for group, names in GROUPS.items()
                        if group != 'research' and any(name in allowed for name in names)]
        for group in groups:
            if group != 'research':
                self.add(group)

    def add(self, group):
        if group not in self.offered:
            raise ValueError('Unavailable project tool group.')
        added = [self._tools[name]['name'] for name in GROUPS[group] if name in self._tools and name not in self._active]
        self._active.update(GROUPS[group])
        return added

    def _loader(self):
        labels = '. '.join(group + ' — ' + _GROUPS[group][0] for group in self.offered)
        return {
            'name': ADD_TOOLS,
            'description': 'Add project tools for this connection, then refresh tools/list. '
                           'No project changes or permission grants. ' + labels + '.',
            'inputSchema': {'type': 'object', 'additionalProperties': False, 'required': ['group'],
                            'properties': {'group': {'type': 'string', 'enum': self.offered}}},
            'outputSchema': {
                'type': 'object', 'required': ['status', 'result'], 'additionalProperties': False,
                'properties': {'status': {'const': 200}, 'result': {
                    'type': 'object', 'required': ['group', 'added'], 'additionalProperties': False,
                    'properties': {'group': {'type': 'string', 'enum': self.offered},
                                   'added': {'type': 'array', 'uniqueItems': True, 'items': {'type': 'string'}}},
                }},
            },
            'annotations': {'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True,
                            'openWorldHint': False},
        }

    def definitions(self):
        tools = [tool for name, tool in self._tools.items() if name in self._active]
        if self.offered:
            tools.append(self._loader())
        return tools

    @property
    def names(self):
        return frozenset(tool['name'] for tool in self.definitions())

    def validate(self, arguments):
        if type(arguments) is not dict or set(arguments) != {'group'} or arguments['group'] not in self.offered:
            raise ValueError('Choose one available project tool group.')
        return arguments['group']
