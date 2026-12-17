'use strict';

// Observe which views an actual request supplied, including combined workspace reads.
function projectCall(request, keepBody = false) {
  const name = request.url.split('/').pop();
  let body = null;
  if ((name === 'summary' || keepBody) && request.postData) {
    try { body = JSON.parse(request.postData); } catch { /* Malformed calls supply no views. */ }
  }
  const workspace = name === 'summary' && body?.workspace;
  const views = workspace === 'overview' ? ['map', 'definitions'] : workspace === 'map' ? ['map'] : [];
  return { name, views, sent: Date.now(), ...(keepBody ? { body } : {}) };
}

function answered(finished, since, names) {
  return names.every(name => finished.some(call =>
    call.sent >= since && (call.name === name || call.views.includes(name))));
}

module.exports = { projectCall, answered };
