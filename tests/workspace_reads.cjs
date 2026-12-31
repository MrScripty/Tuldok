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
    !call.failed && call.sent >= since && (call.name === name || call.views.includes(name))));
}

function projectNetwork(keepBody = false) {
  const calls = new Map(), finished = [];
  let documentLoader;
  function network(event) {
    const p = event.params;
    if (event.method === 'Page.frameNavigated' && !p.frame.parentId && p.frame.loaderId) {
      // Chromium can discard a document without sending terminal events for its reads.
      if (documentLoader && documentLoader !== p.frame.loaderId) {
        for (const [id, call] of calls) {
          if (call.loaderId === documentLoader) calls.delete(id);
        }
      }
      documentLoader = p.frame.loaderId;
    }
    if (event.method === 'Network.requestWillBeSent' && /\/api\/project\/[a-z_]+$/.test(p.request.url)) {
      calls.set(p.requestId, {...projectCall(p.request, keepBody), loaderId: p.loaderId});
    }
    if (event.method === 'Network.loadingFinished' || event.method === 'Network.loadingFailed') {
      const call = calls.get(p.requestId);
      if (call) {
        finished.push({...call, done: Date.now(), failed: event.method === 'Network.loadingFailed'});
        calls.delete(p.requestId);
      }
    }
  }
  return { calls, finished, network };
}

module.exports = { projectCall, answered, projectNetwork };
