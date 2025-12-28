async function postForm(url, formData) {
  const res = await fetch(url, { method: 'POST', body: formData });
  return res.json();
}

document.getElementById('uploadBtn').addEventListener('click', async () => {
  const file = document.getElementById('csvfile').files[0];
  if (!file) { alert('Choose CSV'); return; }
  const fd = new FormData();
  fd.append('csvfile', file);
  const r = await fetch('/api/upload', { method: 'POST', body: fd });
  const json = await r.json();
  if (json.error) { document.getElementById('uploadResult').innerText = 'Error: '+json.error; return; }
  document.getElementById('uploadResult').innerText = `Uploaded listId=${json.listId} (${json.count} recipients)`;
  window._lastListId = json.listId;
});

document.getElementById('sendBtn').addEventListener('click', async () => {
  const listId = window._lastListId;
  if (!listId) return alert('Upload CSV first');
  const subject = document.getElementById('subject').value;
  const html = document.getElementById('htmlbody').value;
  const fd = new FormData();
  fd.append('listId', listId);
  fd.append('subject', subject);
  fd.append('html', html);
  const r = await fetch('/api/send', { method: 'POST', body: fd });
  const json = await r.json();
  if (json.jobId) {
    document.getElementById('status').innerText = 'Job queued: ' + json.jobId;
    pollJob(json.jobId);
  } else {
    document.getElementById('status').innerText = 'Error: ' + (json.error || 'unknown');
  }
});

function pollJob(jobId) {
  const el = document.getElementById('status');
  const iv = setInterval(async () => {
    const r = await fetch('/api/job/'+jobId);
    const job = await r.json();
    el.innerText = JSON.stringify(job, null, 2);
    if (job && (job.status === 'done' || job.status === 'error')) clearInterval(iv);
  }, 2000);
}
