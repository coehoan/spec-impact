(() => {
  const buttons = Array.from(document.querySelectorAll('[data-filter]'));
  const findings = Array.from(document.querySelectorAll('details.finding'));
  const announcement = document.getElementById('announce');

  function filter(kind) {
    for (const button of buttons) {
      button.setAttribute('aria-pressed', String(button.dataset.filter === kind));
    }
    for (const item of findings) {
      item.hidden = kind !== 'all' && kind !== item.dataset.kind;
    }
    announcement.textContent = announcement.dataset.label + ' ' + findings.filter(item => !item.hidden).length;
  }
  for (const button of buttons) {
    button.addEventListener('click', () => filter(button.dataset.filter));
  }

  function openFinding(hash) {
    const target = document.getElementById(hash.slice(1));
    if (!target || !target.matches('details.finding')) return;
    if (target.hidden) filter(target.dataset.kind);
    target.open = true;
    target.querySelector('summary').focus({preventScroll: true});
    target.scrollIntoView({block: 'start'});
  }
  for (const link of document.querySelectorAll('a[data-finding]')) {
    link.addEventListener('click', event => {
      if (event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
      event.preventDefault();
      openFinding(link.getAttribute('href'));
    });
  }
  if (window.location.hash) openFinding(window.location.hash);
  window.addEventListener('hashchange', () => openFinding(window.location.hash));

  for (const diagram of document.querySelectorAll('.impact-diagram')) {
    const lanes = diagram.querySelectorAll('.workflow-band[data-lane]');
    const edges = diagram.querySelectorAll('.edges [data-from][data-to]');
    function emphasize(node) {
      diagram.classList.toggle('has-active', Boolean(node));
      for (const lane of lanes) {
        lane.classList.toggle('is-active', node?.dataset.lane === lane.dataset.lane);
      }
      for (const edge of edges) {
        edge.classList.toggle('connected', node?.dataset.node === edge.dataset.from || node?.dataset.node === edge.dataset.to);
      }
    }
    for (const node of diagram.querySelectorAll('[data-node]')) {
      node.addEventListener('pointerenter', () => emphasize(node));
      node.addEventListener('pointerleave', () => emphasize(null));
      node.addEventListener('focusin', () => emphasize(node));
      node.addEventListener('focusout', () => emphasize(null));
    }
  }

  let printState;
  window.addEventListener('beforeprint', () => {
    if (printState) return;
    printState = Array.from(document.querySelectorAll('details'), item => [item, item.hidden, item.open]);
    for (const [item] of printState) {
      item.hidden = false;
      item.open = true;
    }
  });
  window.addEventListener('afterprint', () => {
    for (const [item, hidden, open] of printState || []) {
      item.hidden = hidden;
      item.open = open;
    }
    printState = undefined;
  });
})();
