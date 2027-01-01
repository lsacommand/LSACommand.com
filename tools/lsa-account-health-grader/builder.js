/* Page adapter. Plan fields are outside the grader form, share links and analytics. */
(function (P) {
  'use strict';

  const byId = id => document.getElementById(id);
  const write = (id, value) => { byId(id).textContent = value; };
  const click = (id, fn) => byId(id).addEventListener('click', fn);
  const dialog = byId('finding-dialog');
  const dateFormat = new Intl.DateTimeFormat('en-US', {
    month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC'
  });
  const formatDate = date => dateFormat.format(new Date(date + 'T00:00:00Z'));
  const inputs = { agency: 'agency', client: 'client', sector: 'sector', start: 'plan-start' };
  let plan = P.blank();
  let snapshot = null;
  let editing = null;
  let dirty = false;

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }
  function goTo(node) {
    node.focus({ preventScroll: true });
    node.scrollIntoView({ block: 'start' });
  }
  function notice(message, error = false) {
    write('plan-notice', message);
    byId('plan-notice').classList.toggle('error', error);
    if (error) goTo(byId('plan-notice'));
  }
  function showBuilder(open) {
    byId('builder').hidden = !open;
    byId('grader').hidden = open;
    byId('grader-notes').hidden = open;
    byId('show-grader').setAttribute('aria-pressed', String(!open));
    byId('show-plan').setAttribute('aria-pressed', String(open));
  }

  // Compare against markup defaults, including after a shared link or grader reset.
  const fields = Array.from(byId('calc').querySelectorAll('input[name]'));
  const defaults = {};
  fields.forEach(field => {
    if (field.type === 'number') defaults[field.name] = Number(field.defaultValue);
    else if (field.defaultChecked) defaults[field.name] = field.value;
  });
  function setGrade(result, answers) {
    const labels = {};
    for (const field of fields) {
      if (field.checked) labels[field.name] = field.closest('label').textContent.trim();
    }
    snapshot = result ? P.transfer(result, answers, defaults, labels) : null;
    byId('use-grader').disabled = !result;
    write('grade-origin', !result ? 'Incomplete' : snapshot.example ? 'Example answers' : 'Current answers');
    write('transfer-hint', !result ? 'Complete all answers to use these results.' :
      snapshot.example ? 'Turn these example findings into an example plan with owners and deadlines.' :
      snapshot.items.length ? 'Use all flagged answers. Check any unchanged example answers first.' :
      'No flagged answers. Start an empty plan for other audit findings.');
  }
  window.LSAPlanUI = { setGrade };

  function renderHeader() {
    const name = plan.client.trim();
    write('report-agency', plan.agency.trim() || 'LSA Command');
    write('report-title', (plan.example ? 'Example ' : '') + 'LSA action plan' + (name ? ' for ' + name : ''));
    write('report-meta', [plan.sector, plan.source === 'grader' ? 'Account health grader' : 'Free audit',
      P.validDate(plan.start) ? 'Starts ' + formatDate(plan.start) : 'Start date required'].join(' · '));
  }

  function card(entry, topic, number, deadline) {
    const { item, index } = entry;
    const article = element('article', 'action');
    const row = element('div', 'plan-row');
    const edit = element('button', 'text-button', 'Edit finding');
    edit.type = 'button';
    edit.id = 'edit-' + index;
    edit.setAttribute('aria-label', 'Edit finding ' + number + ', ' + topic.title);
    edit.addEventListener('click', () => editFinding(index));
    row.append(element('h4', '', (plan.example ? 'Example ' : '') + number + '. ' + topic.title), edit);
    const info = element('p', 'action-info');
    info.append(element('strong', 'owner', item.owner),
      'Due ' + deadline + ' · ' + P.levels[item.urgency - 1] + ' urgency · ' + P.levels[item.impact - 1] + ' impact');
    const finding = element('p', 'observation');
    finding.append(element('strong', '', 'Finding '), item.note);
    const recommendation = element('p', 'recommendation');
    recommendation.append(element('strong', '', topic.action), ' ' + topic.benefit);
    const measures = element('div', 'action-measures');
    measures.append(element('strong', '', topic.metric));
    for (const [label, value] of [['Baseline', item.baseline], ['Follow-up', item.followUp]]) {
      const pair = element('span', '', label + ' ');
      pair.append(element('b', '', P.measure(value, topic.unit)));
      measures.append(pair);
    }
    article.append(row, info, finding, recommendation, measures);
    return article;
  }

  function render() {
    const empty = !plan.items.length;
    const graded = plan.source === 'grader';
    byId('plan-report').hidden = empty;
    byId('plan-top').hidden = empty;
    byId('empty-plan').hidden = !empty;
    byId('example-banner').hidden = !plan.example;
    byId('save-plan').disabled = byId('print-plan').disabled = empty;
    byId('add-finding').disabled = plan.items.length >= P.limit;
    write('switch-hint', empty ? 'Enter completed audit findings or reopen a plan' :
      'Return to your ' + (plan.example ? 'example ' : '') + 'plan · ' + plan.items.length +
        (plan.items.length === 1 ? ' action' : ' actions'));
    write('empty-title', graded ? 'No grader findings in this plan' : 'Start with one finding');
    write('add-label', plan.items.length >= P.limit ? 'Limit of ' + P.limit + ' findings reached' : 'Add audit finding');
    renderHeader();
    const topics = P.catalog(plan.sector);
    const ranked = P.schedule(plan.items);
    const milestones = byId('milestones');
    const actions = byId('plan-actions');
    milestones.replaceChildren();
    actions.replaceChildren();
    let number = 0;
    for (const day of P.days) {
      const group = ranked.filter(entry => entry.day === day);
      const deadline = P.validDate(plan.start) ? formatDate(P.due(plan.start, day)) : 'date required';
      const label = 'By day ' + day;
      const jump = element('button', 'milestone');
      jump.type = 'button';
      jump.disabled = !group.length;
      jump.append(element('strong', '', label), element('span', '', deadline),
        element('small', '', group.length + (group.length === 1 ? ' action' : ' actions')));
      milestones.append(jump);
      const section = element('section', 'phase');
      const heading = element('h3', '', label + ' · ' + deadline);
      heading.tabIndex = -1;
      jump.addEventListener('click', () => goTo(heading));
      section.append(heading);
      for (const entry of group) section.append(card(entry, topics[entry.item.type], ++number, deadline));
      if (!group.length) section.append(element('p', 'phase-empty', 'No actions assigned to this milestone.'));
      actions.append(section);
    }
  }

  function replacePlan(next, message) {
    if (dirty && !window.confirm('Replace the current plan? Unsaved changes will be lost.')) return;
    plan = next;
    dirty = next.items.length > 0;
    for (const [key, id] of Object.entries(inputs)) byId(id).value = plan[key];
    byId('finding-form').reset();
    showBuilder(true);
    render();
    notice(message);
    goTo(byId('builder-title'));
  }

  for (const [key, id] of Object.entries(inputs)) {
    byId(id).addEventListener('input', event => {
      plan[key] = event.target.value;
      dirty = true;
      notice('');
      if (key === 'agency' || key === 'client') renderHeader();
      else render();
    });
  }
  click('show-grader', () => showBuilder(false));
  click('show-plan', () => showBuilder(true));
  click('skip-results', () => goTo(document.querySelector('.results')));
  click('plan-top', () => goTo(byId('builder-title')));
  click('use-grader', () => {
    if (!snapshot) return;
    const next = { ...snapshot, start: P.blank().start, items: snapshot.items.slice() };
    replacePlan(next, next.items.length ?
      'Grader findings copied. Check the observations before sharing. Later grader changes stay separate.' :
      'No questions lost enough points to flag. Add any other findings from the audit.');
  });
  click('clear-plan', () => replacePlan(P.blank(), 'Plan cleared. The grader answers are unchanged.'));
  click('home-example', () => replacePlan(P.sample('Home services'), 'Home-service example loaded.'));
  click('law-example', () => replacePlan(P.sample('Legal'), 'Legal example loaded.'));

  function option(select, value, label) {
    const node = element('option', '', label);
    node.value = value;
    select.append(node);
  }
  for (const id of ['urgency', 'impact']) {
    P.levels.forEach((label, i) => option(byId(id), i + 1, label));
  }

  function fillFinding(item) {
    const topic = P.catalog(plan.sector)[item.type];
    byId('owner').value = item.owner;
    byId('urgency').value = item.urgency;
    byId('impact').value = item.impact;
    write('metric', topic.metric);
    write('suggestion', topic.action + ' ' + topic.benefit);
    for (const [id, value] of [['baseline', item.baseline], ['follow-up', item.followUp]]) {
      const field = byId(id);
      field.value = value ?? '';
      Object.assign(field, P.bounds(topic.unit));
    }
    write('finding-error', '');
  }
  function editFinding(index) {
    editing = index;
    const existing = plan.items[index];
    const topic = byId('topic');
    topic.replaceChildren();
    for (const [key, spec] of Object.entries(P.catalog(plan.sector))) option(topic, key, spec.title);
    const item = existing || P.finding('missedCalls', '');
    topic.value = item.type;
    byId('observation').value = item.note;
    byId('observation').setCustomValidity('');
    write('finding-title', existing ? 'Edit audit finding' : 'Add audit finding');
    write('apply-finding', existing ? 'Update plan' : 'Add to plan');
    byId('remove-finding').hidden = !existing;
    fillFinding(item);
    dialog.showModal();
    dialog.scrollTop = 0;
  }
  click('add-finding', () => editFinding(null));
  click('cancel-finding', () => dialog.close());
  byId('topic').addEventListener('change', event => {
    const existing = plan.items[editing];
    const type = event.target.value;
    fillFinding(existing && existing.type === type ? existing : P.finding(type, ''));
  });
  byId('observation').addEventListener('input', event => event.target.setCustomValidity(''));

  function commit(items, message) {
    plan.items = items;
    dirty = true;
    dialog.close();
    render();
    notice(message);
    const focus = editing === null ? byId('add-finding') : byId('edit-' + editing);
    if (focus) focus.focus();
    else byId('add-finding').focus();
  }
  click('remove-finding', () => {
    if (!window.confirm('Remove this finding and its measurements?')) return;
    commit(plan.items.filter((_, index) => index !== editing), 'Finding removed.');
  });
  byId('finding-form').addEventListener('submit', event => {
    event.preventDefault();
    const note = byId('observation');
    if (!note.value.trim()) {
      note.setCustomValidity('Describe what the audit found.');
      note.reportValidity();
      return;
    }
    const number = id => byId(id).value === '' ? null : byId(id).valueAsNumber;
    const item = {
      type: byId('topic').value, note: note.value.trim().replace(/[\r\n\t]+/g, ' '),
      owner: byId('owner').value, urgency: Number(byId('urgency').value), impact: Number(byId('impact').value),
      baseline: number('baseline'), followUp: number('follow-up')
    };
    const items = plan.items.slice();
    items[editing ?? items.length] = item;
    try {
      P.validateItems(items, plan.sector);
    } catch (error) {
      write('finding-error', error.message);
      return;
    }
    const added = P.schedule([item])[0];
    commit(items, (editing === null ? 'Finding added.' : 'Plan updated.') +
      ' ' + item.owner + ' action due by day ' + added.day + '.');
  });

  function ready() {
    if (!byId('plan-start').reportValidity()) return false;
    try { P.validate(plan); } catch (error) { notice(error.message, true); return false; }
    return plan.items.length > 0;
  }
  click('print-plan', () => {
    if (ready()) window.print();
  });
  click('save-plan', () => {
    if (!ready()) return;
    const blob = new Blob([JSON.stringify(plan, null, 2)], { type: 'application/json' });
    const link = element('a');
    link.href = URL.createObjectURL(blob);
    link.download = 'lsa-' + (plan.example ? 'example-' : '') + 'action-plan-' + plan.start + '.json';
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    notice('Download requested. Keep the JSON file private to reopen this plan later.');
  });
  click('open-plan', () => byId('plan-file').click());
  byId('plan-file').addEventListener('change', async event => {
    const file = event.target.files[0];
    event.target.value = '';
    if (!file) return;
    if (!/\.json$/i.test(file.name) || file.size > P.maxBytes) {
      notice('Choose a saved .json plan up to 256 KB. Your plan is unchanged.', true);
      return;
    }
    let next;
    try {
      const text = new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer());
      next = P.parse(text);
    } catch (error) {
      notice((error instanceof TypeError ? 'Could not read a UTF-8 plan.' : error.message) +
        ' Your plan is unchanged.', true);
      return;
    }
    replacePlan(next, 'Plan reopened. Edit a finding to add follow-up measurements.');
  });
  for (const [key, id] of Object.entries(inputs)) byId(id).value = plan[key];
  render();
})(window.LSAPlan);
