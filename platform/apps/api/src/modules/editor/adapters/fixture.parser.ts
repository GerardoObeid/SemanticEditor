// Fixture adapter: deterministic placeholder graphs, no model involved.
import type { GraphParser, ParserInput, ParserOutput } from "../ports/graph-parser.port";
import { placeholderParse } from "../domain/placeholder-graph";

export class FixtureParser implements GraphParser {
  readonly name = "fixture";

  async parse(input: ParserInput): Promise<ParserOutput> {
    return placeholderParse(input);
  }
}
