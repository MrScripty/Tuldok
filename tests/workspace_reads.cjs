'use strict';

// Observe which views an actual request supplied, including combined workspace reads.
function projectCall(request, keepBody = false) {
  const name = request.url.split('/').pop();
  let body = null;
  if ((name === 'summary' || name === 'workspace_refresh' || keepBody) && request.postData) {
    try { body = JSON.parse(request.postData); } catch { /* Malformed calls supply no views. */ }
  }
  const refresh = name === 'workspace_refresh' && body?.mode;
  const workspace = (name === 'summary' || refresh === 'inspect') && !body?.known_view && body?.workspace;
  const views = workspace === 'overview' ? ['map', 'definitions'] : workspace === 'map' ? ['map'] : [];
  if (refresh === 'inspect') views.push('summary');
  if (refresh === 'sources' || refresh === 'inspect') views.push('status', 'environments');
  if (refresh) views.push('runs', 'build_requests');
  return { name, views, mode: refresh, sent: Date.now(), ...(keepBody ? { body } : {}) };
}

function answered(finished, since, names) {
  return names.every(name => finished.some(call =>
    call.sent >= since && (call.name === name || call.views.includes(name))));
}

module.exports = { projectCall, answered };
