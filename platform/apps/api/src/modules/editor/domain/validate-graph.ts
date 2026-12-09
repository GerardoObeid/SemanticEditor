// Pure graph invariants the platform checks on any parser output, whatever the
// adapter. The future model pipeline must satisfy the same contract.
import type { GraphEdge, GraphNode } from "@semproj/contracts";

export interface GraphValidationIssue {
  code: string;
  message: string;
}

export function validateGraph(nodes: GraphNode[], edges: GraphEdge[]): GraphValidationIssue[] {
  const issues: GraphValidationIssue[] = [];
  const ids = new Set(nodes.map((n) => n.id));
  if (nodes.length === 0) {
    issues.push({ code: "EMPTY_GRAPH", message: "the graph has no nodes" });
  }
  if (ids.size !== nodes.length) {
    issues.push({ code: "DUPLICATE_NODE", message: "two nodes share an id" });
  }
  for (const edge of edges) {
    if (!ids.has(edge.from) || !ids.has(edge.to)) {
      issues.push({
        code: "DANGLING_EDGE",
        message: `edge ${edge.from} -> ${edge.to} points outside the graph`,
      });
    }
  }
  const roots = nodes.filter((n) => n.kind === "root");
  if (nodes.length > 0 && roots.length !== 1) {
    issues.push({
      code: "ROOT_COUNT",
      message: `expected exactly one root, found ${roots.length}`,
    });
  }
  return issues;
}

// PENMAN well-formedness only: balanced parentheses, non-empty.
export function isBalancedParens(penman: string): boolean {
  let depth = 0;
  for (const ch of penman) {
    if (ch === "(") depth += 1;
    if (ch === ")") depth -= 1;
    if (depth < 0) return false;
  }
  return depth === 0;
}
