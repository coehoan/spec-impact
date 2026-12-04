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

  function bindArrowSelection(diagram, edges, nodes) {
    if (!edges.length) return;
    const captions = new Map(Array.from(diagram.querySelectorAll('.edge-name [data-edge]'),
      caption => [caption.dataset.edge, caption]));
    const endpoints = new Map(Array.from(nodes, node => [node.dataset.node, node]));
    const create = tag => document.createElementNS('http://www.w3.org/2000/svg', tag);
    const overlay = create('g');
    const halo = create('path');
    const trace = create('path');
    overlay.setAttribute('class', 'arrow-selection');
    overlay.setAttribute('aria-hidden', 'true');
    halo.setAttribute('class', 'arrow-halo');
    trace.setAttribute('class', 'arrow-trace');
    trace.setAttribute('marker-end', 'url(#impact-arrow-blue)');
    overlay.append(halo, trace);
    diagram.querySelector('.edges').after(overlay);

    let selected;
    function toggleArrow(entry, on) {
      entry.edge.classList.toggle('is-selected', on);
      entry.edge.setAttribute('aria-pressed', String(on));
      entry.ends.forEach(node => node?.classList.toggle('arrow-endpoint', on));
      entry.caption?.classList.toggle('is-selected', on);
    }

    function selectArrow(entry) {
      const previous = selected;
      selected = previous === entry ? undefined : entry;
      if (previous) toggleArrow(previous, false);
      diagram.classList.toggle('has-selected-arrow', Boolean(selected));
      if (selected) {
        toggleArrow(selected, true);
        const path = selected.edge.getAttribute('d');
        halo.setAttribute('d', path);
        trace.setAttribute('d', path);
      }
    }

    const entries = Array.from(edges, edge => {
      const length = edge.getTotalLength();
      const steps = Math.max(1, Math.ceil(length / 3));
      const entry = {
        edge,
        points: Array.from({length: steps + 1}, (_, i) => edge.getPointAtLength(i * length / steps)),
        caption: captions.get(edge.dataset.edge),
        ends: [endpoints.get(edge.dataset.from), endpoints.get(edge.dataset.to)],
      };
      edge.setAttribute('tabindex', '0');
      edge.setAttribute('role', 'button');
      edge.setAttribute('aria-pressed', 'false');
      edge.setAttribute('aria-label', edge.querySelector('title').textContent);
      edge.addEventListener('keydown', event => {
        if (event.key !== 'Enter' && event.key !== ' ') return;
        event.preventDefault();
        selectArrow(entry);
      });
      return entry;
    });

    function nearestArrow(event) {
      if (!diagram.contains(event.target) || event.target.closest('[data-node]')) return;
      const matrix = diagram.getScreenCTM();
      if (!matrix) return;
      const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(matrix.inverse());
      let distanceLimit = (event.pointerType === 'touch' ? 12 : 7) ** 2;
      let nearest;
      for (const entry of entries) {
        for (const sample of entry.points) {
          const distance = (sample.x - point.x) ** 2 + (sample.y - point.y) ** 2;
          if (distance < distanceLimit) {
            distanceLimit = distance;
            nearest = entry;
          }
        }
      }
      return nearest;
    }

    diagram.addEventListener('pointermove', event => {
      diagram.classList.toggle('arrow-under-pointer', Boolean(nearestArrow(event)));
    });
    diagram.addEventListener('pointerleave', () => diagram.classList.remove('arrow-under-pointer'));
    document.addEventListener('click', event => selectArrow(nearestArrow(event)));
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape' && selected) selectArrow(selected);
    });
  }

  for (const diagram of document.querySelectorAll('.impact-diagram')) {
    const lanes = diagram.querySelectorAll('.workflow-band[data-lane]');
    const edges = diagram.querySelectorAll('.edges [data-from][data-to]');
    const nodes = diagram.querySelectorAll('[data-node]');
    function emphasize(node) {
      diagram.classList.toggle('has-active', Boolean(node));
      for (const lane of lanes) {
        lane.classList.toggle('is-active', node?.dataset.lane === lane.dataset.lane);
      }
      for (const edge of edges) {
        edge.classList.toggle('connected', node?.dataset.node === edge.dataset.from || node?.dataset.node === edge.dataset.to);
      }
    }
    for (const node of nodes) {
      node.addEventListener('pointerenter', () => emphasize(node));
      node.addEventListener('pointerleave', () => emphasize(null));
      node.addEventListener('focusin', () => emphasize(node));
      node.addEventListener('focusout', () => emphasize(null));
    }
    bindArrowSelection(diagram, edges, nodes);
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
