// Stand-in for when the models are not configured: every parse answers 503.
import type { GraphParser, ParserInput, ParserOutput } from "../ports/graph-parser.port";
import { ParserUnavailableError } from "../ports/graph-parser.port";

export class UnavailableParser implements GraphParser {
  readonly name = "unavailable";

  async parse(_input: ParserInput): Promise<ParserOutput> {
    throw new ParserUnavailableError(
      "no graph parser is configured (GRAPH_PARSER_MODE=unavailable)",
    );
  }
}
