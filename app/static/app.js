const questions = [
  'How long do I have to return an item?',
  'When will my refund reach my bank?',
  'Is a student discount available?',
];
let library = [];

function showLibrary() {
  const term = $('filter').value.toLowerCase();
  const rows = library.filter((x) => Object.values(x).join(' ').toLowerCase().includes(term));
  $('policies').replaceChildren();
  $('total').textContent = rows.length + ' policies';
  for (const row of rows) {
    const d = node('details'),
      s = node('summary');
    d.id = row.id;
    s.append(node('span', row.id, 'mono'), node('span', row.title));
    d.append(s, node('p', row.text));
    $('policies').append(d);
  }
  if (!rows.length) $('policies').append(node('p', 'No policy matches that filter.'));
}
async function reviews() {
  const rows = await api('reviews');
  $('count').textContent = rows.length === 50 ? '50+' : rows.length;
  $('reviews').replaceChildren();
  if (!rows.length) $('reviews').append(node('p', 'No questions waiting for review.'));
  for (const row of rows) {
    const card = node('div'),
      done = node('button', 'Mark reviewed', 'link');
    done.onclick = async () => {
      try {
        await api('reviews/' + row.id + '/close', {});
        await reviews();
      } catch (e) {
        announce(e.message);
        $('dialog').close();
      }
    };
    card.append(node('strong', '#' + row.id + ' · ' + row.question), node('br'), done);
    $('reviews').append(card);
  }
}

function update(event) {
  const labels = {
    retrieve: 'Retrieved',
    check: 'Checked',
    review: 'Queued',
    answer: 'Cited',
  };
  $('trace').append(node('span', labels[event.step]));
  if (!event.result) return;
  const r = event.result;
  $('mode').textContent = r.ticket
    ? 'Review #' + r.ticket
    : {
        extractive: 'Direct quote',
        'model-selected': 'Model-selected quote',
        'extractive-fallback': 'Fallback quote',
      }[r.mode];
  $('answer').textContent = r.answer;
  if (r.source) {
    const s = r.source,
      btn = node('button');
    btn.append(node('span', s.id + '  ·  ' + s.title), node('span', 'View source ↗'));
    btn.onclick = () => {
      $('filter').value = '';
      showLibrary();
      const doc = $(s.id);
      doc.open = true;
      doc.scrollIntoView({
        behavior: 'smooth',
        block: 'nearest',
      });
    };
    $('source').append(btn);
  }
}
$('form').onsubmit = async (e) => {
  e.preventDefault();
  announce();
  $('submit').disabled = true;
  const question = $('question').value.trim();
  $('trace').replaceChildren();
  $('source').replaceChildren();
  $('asked').textContent = question;
  $('answer').textContent = 'Searching the policy library…';
  $('mode').textContent = 'Working';
  try {
    const r = await fetch('/api/live', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        question,
      }),
    });
    if (!r.ok) throw Error('Unable to search. Enter 4–450 characters and try again.');
    const reader = r.body.pipeThrough(new TextDecoderStream()).getReader();
    let buffer = '';
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += value;
      const lines = buffer.split('\n');
      buffer = lines.pop();
      for (const line of lines) if (line) update(JSON.parse(line));
    }
    if ($('mode').textContent === 'Working') throw Error('The answer stream stopped early.');
    await reviews();
  } catch (e) {
    announce(e.message);
    $('mode').textContent = 'Unavailable';
    $('answer').textContent = 'Please try again.';
  } finally {
    $('submit').disabled = false;
  }
};
[...$('samples').children].forEach(
  (b, i) =>
    (b.onclick = () => {
      $('question').value = questions[i];
      $('form').requestSubmit();
    }),
);
$('queue').onclick = async () => {
  try {
    await reviews();
    $('dialog').showModal();
  } catch (e) {
    announce(e.message);
  }
};
$('close').onclick = () => $('dialog').close();
$('filter').oninput = showLibrary;
api('policies')
  .then((rows) => {
    library = rows;
    showLibrary();
  })
  .catch((e) => announce(e.message));
reviews().catch((e) => announce(e.message));
