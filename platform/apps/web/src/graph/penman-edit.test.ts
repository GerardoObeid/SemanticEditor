// Run with: pnpm test:penman  (from platform/)
import assert from "node:assert/strict";
import { setConcept, setRole, variablesOf } from "./penman-edit";

// "police" (s1p) is the ARG0 of two events: relabelling one must not touch the other.
const shared = `(s1a / and
    :op1 (s1h / hunt-01
        :ARG0 (s1p / police)
        :ARG1 (s1t / thief))
    :op2 (s1c / chase-01
        :ARG0 s1p
        :ARG1 s1t))`;

// 1. the edge of the first parent only
const one = setRole(shared, "s1h", "s1p", ":ARG0", ":ARG1");
assert.ok(one);
assert.ok(one.includes("(s1h / hunt-01\n        :ARG1 (s1p / police)"));
assert.ok(one.includes(":ARG0 s1p"), "the other event keeps its ARG0");

// 2. the edge that is only a reference to the variable
const two = setRole(shared, "s1c", "s1p", ":ARG0", ":ARG2");
assert.ok(two);
assert.ok(two.includes(":ARG2 s1p"));
assert.ok(two.includes(":ARG0 (s1p / police)"), "the first event keeps its ARG0");

// 3. a relation that does not exist changes nothing
assert.equal(setRole(shared, "s1h", "s1t", ":ARG0", ":ARG2"), null);
assert.equal(setRole(shared, "s1c", "s1p", ":ARG1", ":ARG2"), null);
assert.equal(setRole(shared, "nope", "s1p", ":ARG0", ":ARG2"), null);

// 4. the same child twice under the same role of the same parent is ambiguous: refuse
const twice = "(s1a / and :op1 (s1x / x) :op1 s1x)";
assert.equal(setRole(twice, "s1a", "s1x", ":op1", ":op2"), null);

// 5. a role inside a string is not a role
const quoted = `(s1n / name :op1 ":ARG0 (s1p" :ARG0 (s1p / person))`;
assert.ok(setRole(quoted, "s1n", "s1p", ":ARG0", ":ARG1")?.includes(":ARG1 (s1p / person)"));

// concepts and variables
assert.deepEqual(variablesOf(shared), ["s1a", "s1h", "s1p", "s1t", "s1c"]);
assert.ok(setConcept(shared, "s1h", "hunt_down-02")?.includes("(s1h / hunt_down-02"));
assert.equal(setConcept(shared, "nope", "x"), null);

console.log("penman-edit: all checks passed");
