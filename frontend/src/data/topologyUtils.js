
export function getLinkIdsForPath(nodePath) {
  if (!nodePath || nodePath.length < 2) return [];
  const TOPOLOGY_LINKS = [
    { id: 'L1', source: 'R1', target: 'R2' },
    { id: 'L2', source: 'R2', target: 'R3' },
    { id: 'L3', source: 'R3', target: 'R6' },
    { id: 'L4', source: 'R6', target: 'R7' },
    { id: 'L5', source: 'R2', target: 'R4' },
    { id: 'L6', source: 'R4', target: 'R5' },
    { id: 'L7', source: 'R5', target: 'R7' },
    { id: 'L8', source: 'R2', target: 'R8' },
    { id: 'L9', source: 'R8', target: 'R9' },
    { id: 'L10', source: 'R9', target: 'R7' },
    { id: 'L11', source: 'R8', target: 'R10' },
    { id: 'L12', source: 'R10', target: 'R7' },
    { id: 'L13', source: 'R3', target: 'R4' },
    { id: 'L14', source: 'R5', target: 'R6' },
    { id: 'L15', source: 'R9', target: 'R10' },
  ];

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
