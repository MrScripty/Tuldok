"""Optional session-local discovery over an authenticated project agent's contracts."""

ADD_TOOLS = 'tuldok_add_tools'

# Grouping affects visibility only. Schemas, scopes and dispatch stay in agent_api.
_GROUPS = {
    'research': ('summary check plan request_build wait_build runs progress products decision_review '
                 'results_overview results inspect_cases'),
    'definitions': ('status definitions definition graph draft_branch draft_script draft_case_variant '
                    'keep_case_variant set_definition remove_definition revert_definition save '
                    'resolve_conflict'),
    'workspace': 'workspace_refresh activity map note',
    'training': ('estimates training_budget run build_requests build_request build_request_status '
                 'cancel_build cancel_run request_checkpoint_stop stop_run training training_series training_histograms '
                 'training_samples training_sample'),
    'evaluation': ('assess matching_cases benchmark_axes benchmark_evidence recipe_results values '
                   'import_values chart report output_figure output_table draft_benchmark_variant '
                   'keep_benchmark_variant'),
    'statistics': 'intervals preview_matrix keep_matrix matrix_report sweeps sweep check_trials',
    'evidence': ('evidence handoff resume case_note case_followup case_link saved_case open_case_note '
                 'experiment_notes decision_proposal_plan decision_proposal_index decision_review_proposal'),
    'data': ('records record inside embeddings embedding_map embedding_neighbours embedding_duplicates '
             'embedding_outliers embedding_leakage'),
    'models': 'model_compare model_graph model_graph_overlay model_graph_compare weights weights_compare',
    'spatial': 'array_slice array_summary array_tiles fields field_compare',
    'annotation': ('annotation_tasks annotated_records annotation set_annotation revert_annotations '
                   'suggestion_models suggest_annotation annotation_sets annotation_agreement '
                   'annotation_compare keep_annotation'),
    'serving': 'served serve_session serve_start serve_approve serve_stop serve_predict serve_values',
    'setup': ('environments environment check_environment connect_environment disconnect_environment '
              'endpoint set_endpoint find_endpoints set_embedder approve_build decline_build'),
}
GROUPS = {group: tuple('project.' + name for name in names.split()) for group, names in _GROUPS.items()}


# Examples are conditional on the named operation, including on partial servers.
_EXAMPLES = {
    'definition': 'dependencies', 'status': 'file changes', 'set_definition': 'edit', 'save': 'save',
    'workspace_refresh': 'refresh', 'activity': 'activity', 'map': 'map',
    'training_budget': 'budgets', 'training_series': 'scalar logs', 'cancel_run': 'cancel runs',
    'request_checkpoint_stop': 'save before stopping',
    'build_requests': 'requests', 'training': 'training logs',
    'benchmark_evidence': 'benchmark cases', 'chart': 'charts', 'report': 'reports',
    'matrix_report': 'matrix reports', 'sweeps': 'sweeps', 'check_trials': 'trials',
    'evidence': 'hashes', 'saved_case': 'verify saved studies', 'resume': 'resume',
    'decision_proposal_index': 'proposals', 'records': 'records',
    'embeddings': 'embeddings', 'embedding_leakage': 'leakage',
    'model_graph': 'model graph', 'weights_compare': 'compare weights',
    'array_slice': 'array slices', 'array_tiles': 'tiles', 'fields': 'fields',
    'annotation': 'labels', 'annotation_agreement': 'agreement', 'suggestion_models': 'suggestion models',
    'served': 'served models', 'serve_session': 'sessions', 'serve_predict': 'predict',
    'environments': 'environments', 'endpoint': 'endpoint',
}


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
        self._inspect_only = scopes == ['inspect']
        self._versions = allowed
        self._tools = {name: agent_api.tool_definitions({name: version})[0]
                       for name, version in allowed.items()}
        self._active = common | set(GROUPS['research'])
        self.offered = [group for group, names in GROUPS.items()
                        if group != 'research' and any(name in allowed for name in names)]
        # Match exact MCP names only after negotiation and scope filtering.
        # The session loader still accepts whole groups exclusively.
        by_name = {tool['name']: key for key, tool in self._tools.items() if key.startswith('project.')}
        for choice in groups:
            if choice in by_name:
                self._active.add(by_name[choice])
            elif choice != 'research':
                self.add(choice)

    def add(self, group):
        if group not in self.offered:
            raise ValueError('Unavailable project tool group.')
        added = [self._tools[name]['name'] for name in GROUPS[group] if name in self._tools and name not in self._active]
        self._active.update(GROUPS[group])
        return added

    def _group_help(self, group):
        available = [n.removeprefix('project.') for n in GROUPS[group] if n in self._tools]
        hints = [_EXAMPLES[n] for n in available if n in _EXAMPLES]
        if 'intervals' in available:
            cases = self._versions['project.intervals'] == 1
            hints.insert(0, 'case intervals only' if cases else 'intervals for cases or paired training seeds')
        return group + ' — ' + ', '.join(hints or available)

    def _loader(self):
        labels = '\n'.join(self._group_help(group) for group in self.offered)
        access = ('Inspect only. No edits, saves, cancellations or build requests. '
                  if self._inspect_only else '')
        return {
            'name': ADD_TOOLS,
            'description': 'Add one group, then refresh tools/list. No permission changes. '
                           + access + 'Available examples by group\n' + labels,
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
