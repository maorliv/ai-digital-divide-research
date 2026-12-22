"""Parse the machine-readable tables of docs/integration-plan.md.

The plan states (Section 3) that its tables are intended to be parsed, so the
workflow keeps no second copy of the node graph. Whatever the plan on
origin/main says is what the selection uses.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

GC_ORDER = ["GC-SC", "GC-EDA", "GC-PEA", "GC-RAC", "GC-RRA", "GC-AIR"]
GS_ORDER = ["GS-01", "GS-02", "GS-03", "GS-04", "GS-05"]
DG_ORDER = ["DG-%02d" % i for i in range(16)]
GATE_ORDER = GS_ORDER + GC_ORDER + DG_ORDER
EXPECTED_NODE_COUNT = 56


@dataclass
class Node:
    order: int
    id: str
    title: str
    owner: str
    tier: int
    level: int
    wave: str
    prereqs: list
    api: str
    gate: str
    decision_gates: list
    review: str
    checkpoint: str

    @property
    def spec(self):
        """Two-digit spec number for S0n nodes, else None."""
        m = re.match(r"S(\d\d)-B(\d\d)", self.id)
        return m.group(1) if m else None

    @property
    def batch(self):
        m = re.match(r"S(\d\d)-B(\d\d)", self.id)
        return int(m.group(2)) if m else None

    @property
    def is_stage(self):
        return self.id.endswith(".min") or self.id.endswith(".full")


@dataclass
class Plan:
    nodes: dict = field(default_factory=dict)
    ordered: list = field(default_factory=list)
    contracts: dict = field(default_factory=dict)   # GC id -> contract name
    gate_contracts: dict = field(default_factory=dict)  # GF/GS-nn -> [GC ids]
    decisions: dict = field(default_factory=dict)   # DG id -> (text, owner)
    completion_gates: set = field(default_factory=set)  # node ids with 5.3 gates
    _closure: dict = field(default_factory=dict)

    def closure(self, node_id):
        """Transitive hard prerequisites, in Order."""
        if node_id in self._closure:
            return self._closure[node_id]
        seen = set()
        stack = list(self.nodes[node_id].prereqs)
        while stack:
            p = stack.pop()
            if p in seen:
                continue
            seen.add(p)
            stack.extend(self.nodes[p].prereqs)
        result = sorted(seen, key=lambda n: self.nodes[n].order)
        self._closure[node_id] = result
        return result

    def gates_of(self, node_id):
        """Gate ids of a node in the canonical sequence of Section 13.4, rule 6."""
        n = self.nodes[node_id]
        gates = set(n.decision_gates)
        if n.gate == "GF":
            gates.update(GC_ORDER)
        elif n.gate.startswith("GS-"):
            gates.add(n.gate)
        return sorted(gates, key=GATE_ORDER.index)

    def tracked_contract_files(self, node_id):
        """Contract file stems a node's gate depends on (for authorization lapse)."""
        n = self.nodes[node_id]
        key = "GF" if n.gate == "GF" else n.gate
        ids = GC_ORDER if key == "GF" else self.gate_contracts.get(key, [])
        return [self.contracts[i] for i in ids if i in self.contracts]


def _section(text, heading_prefix):
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if line.startswith(heading_prefix):
            start = i + 1
            break
    if start is None:
        raise ValueError("plan section not found: " + heading_prefix)
    out = []
    for line in lines[start:]:
        if re.match(r"#{2,3} ", line):
            break
        out.append(line)
    return out


def _rows(lines):
    for line in lines:
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if cells and set("".join(cells)) <= set("-: "):
            continue
        yield cells


def _ids(cell):
    cell = cell.strip()
    if cell in ("-", ""):
        return []
    return [c.strip() for c in cell.split(",") if c.strip()]


def parse_plan(text):
    plan = Plan()
    for cells in _rows(_section(text, "### 6.1 Node table")):
        if not cells[0].isdigit():
            continue
        if len(cells) != 13:
            raise ValueError("node row has %d cells: %r" % (len(cells), cells[:2]))
        n = Node(
            order=int(cells[0]), id=cells[1], title=cells[2], owner=cells[3],
            tier=int(cells[4]), level=int(cells[5]), wave=cells[6],
            prereqs=_ids(cells[7]), api=cells[8], gate=cells[9],
            decision_gates=_ids(cells[10]), review=cells[11],
            checkpoint=cells[12],
        )
        plan.nodes[n.id] = n
    plan.ordered = sorted(plan.nodes, key=lambda i: plan.nodes[i].order)
    if len(plan.nodes) != EXPECTED_NODE_COUNT:
        raise ValueError("expected %d nodes, parsed %d" % (EXPECTED_NODE_COUNT, len(plan.nodes)))
    for n in plan.nodes.values():
        for p in n.prereqs:
            if p not in plan.nodes:
                raise ValueError("%s has unknown prerequisite %s" % (n.id, p))

    for cells in _rows(_section(text, "### 5.1 Contract and spec-synchronization gates")):
        if cells[0].startswith("GC-"):
            plan.contracts[cells[0]] = cells[1].strip("`")
        elif cells[0] in ("GF",) or cells[0].startswith("GS-"):
            plan.gate_contracts[cells[0]] = re.findall(r"GC-[A-Z]+", cells[2])
    for cells in _rows(_section(text, "### 5.2 Decision gates")):
        if cells[0].startswith("DG-"):
            plan.decisions[cells[0]] = (cells[1], cells[3])
    for cells in _rows(_section(text, "### 5.3 Completion gates inside nodes")):
        if re.match(r"S\d\d-B\d\d", cells[0]):
            plan.completion_gates.add(cells[0])
    if len(plan.contracts) != 6 or len(plan.decisions) != 16:
        raise ValueError("gate tables incomplete: %d contracts, %d decisions"
                         % (len(plan.contracts), len(plan.decisions)))
    return plan
