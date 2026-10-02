// Authoritative 10-Router / 15-Link Unified Topology Data for Website 2 Traffic Generator

export const ROUTER_NODES = [
  { id: 'R1', label: 'R1 (Edge Src)', role: 'Ingress Edge', x: 80, y: 260, loopback: '10.0.0.1' },
  { id: 'R2', label: 'R2 (Core)', role: 'Core Backbone', x: 230, y: 260, loopback: '10.0.0.2' },
  { id: 'R3', label: 'R3 (Core)', role: 'Core Backbone', x: 230, y: 100, loopback: '10.0.0.3' },
  { id: 'R4', label: 'R4 (Core)', role: 'Core Backbone', x: 420, y: 100, loopback: '10.0.0.4' },
  { id: 'R5', label: 'R5 (Core)', role: 'Core Backbone', x: 600, y: 100, loopback: '10.0.0.5' },
  { id: 'R6', label: 'R6 (Core)', role: 'Core Backbone', x: 420, y: 260, loopback: '10.0.0.6' },
  { id: 'R7', label: 'R7 (Edge Dst)', role: 'Egress Edge', x: 860, y: 260, loopback: '10.0.0.7' },
  { id: 'R8', label: 'R8 (Core)', role: 'Core Backbone', x: 380, y: 420, loopback: '10.0.0.8' },
  { id: 'R9', label: 'R9 (Core)', role: 'Core Backbone', x: 600, y: 420, loopback: '10.0.0.9' },
  { id: 'R10', label: 'R10 (Edge Dst)', role: 'Egress Edge', x: 740, y: 420, loopback: '10.0.0.10' },
];

export const TOPOLOGY_LINKS = [
  { id: 'L1', source: 'R1', target: 'R2', cost: 10 },
  { id: 'L2', source: 'R2', target: 'R3', cost: 10 },
  { id: 'L3', source: 'R3', target: 'R6', cost: 10 },
  { id: 'L4', source: 'R6', target: 'R7', cost: 10 },
  { id: 'L5', source: 'R2', target: 'R4', cost: 10 },
  { id: 'L6', source: 'R4', target: 'R5', cost: 10 },
  { id: 'L7', source: 'R5', target: 'R7', cost: 10 },
  { id: 'L8', source: 'R2', target: 'R8', cost: 10 },
  { id: 'L9', source: 'R8', target: 'R9', cost: 10 },
  { id: 'L10', source: 'R7', target: 'R9', cost: 10 },
  { id: 'L11', source: 'R8', target: 'R10', cost: 10 },
  { id: 'L12', source: 'R7', target: 'R10', cost: 10 },
  { id: 'L13', source: 'R3', target: 'R4', cost: 10 },
  { id: 'L14', source: 'R5', target: 'R6', cost: 10 },
  { id: 'L15', source: 'R9', target: 'R10', cost: 10 },
];

export const ADJACENCY_MAP = {
  R1: ['R2'],
  R2: ['R1', 'R3', 'R4', 'R8'],
  R3: ['R2', 'R6', 'R4'],
  R4: ['R2', 'R5', 'R3'],
  R5: ['R4', 'R7', 'R6'],
  R6: ['R3', 'R7', 'R5'],
  R7: ['R6', 'R5', 'R9', 'R10'],
  R8: ['R2', 'R9', 'R10'],
  R9: ['R8', 'R7', 'R10'],
  R10: ['R8', 'R7', 'R9'],
};

export function findShortestPath(startNode, endNode) {
  if (!startNode || !endNode) return [];
  if (startNode === endNode) return [startNode];

  const queue = [[startNode]];
  const visited = new Set([startNode]);

  while (queue.length > 0) {
    const path = queue.shift();
    const node = path[path.length - 1];

    if (node === endNode) {
      return path;
    }

    const neighbors = ADJACENCY_MAP[node] || [];
    for (const neighbor of neighbors) {
      if (!visited.has(neighbor)) {
        visited.add(neighbor);
        queue.push([...path, neighbor]);
      }
    }
  }

  return [startNode, endNode];
}

export function getLinkIdsForPath(nodePath) {
  if (!nodePath || nodePath.length < 2) return [];
  const linkIds = [];
  for (let i = 0; i < nodePath.length - 1; i++) {
    const u = nodePath[i];
    const v = nodePath[i + 1];
    const foundLink = TOPOLOGY_LINKS.find(
      l => (l.source === u && l.target === v) || (l.source === v && l.target === u)
    );
    if (foundLink) {
      linkIds.push(foundLink.id);
    }
  }
  return linkIds;
}
