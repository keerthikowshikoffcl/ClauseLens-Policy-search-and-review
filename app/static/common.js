const $ = (id) => document.getElementById(id);

function announce(message = '') {
  $('error').textContent = message;
}
async function api(path, body, headers = {}) {
  const r = await fetch(
    '/api/' + path,
    body === undefined
      ? {
          headers,
        }
      : {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            ...headers,
          },
          body: JSON.stringify(body),
        },
  );
  const result = await r.json();
  if (!r.ok)
    throw new Error(typeof result.detail === 'string' ? result.detail : 'Check the entered values.');
  return result;
}

function watch(path, receive) {
  const s = new EventSource('/api/' + path);
  s.onmessage = (e) => {
    $('status').textContent = 'Live updates';
    $('status').classList.remove('off');
    receive(JSON.parse(e.data));
  };
  s.onerror = () => {
    $('status').textContent = 'Reconnecting';
    $('status').classList.add('off');
  };
}

function node(tag, value = '', cls = '') {
  const e = document.createElement(tag);
  e.textContent = value;
  e.className = cls;
  return e;
}
