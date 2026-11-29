// Composition choice: which adapter sits behind the GraphParser port is decided
// from the configuration, not by the domain. Kept separate from EditorModule to
// avoid a module cycle (infrastructure imports this, editor imports infrastructure).
import type { Config } from "../../config";
import { FixtureParser } from "./adapters/fixture.parser";
import { HttpParser } from "./adapters/http.parser";
import { UnavailableParser } from "./adapters/unavailable.parser";
import type { GraphParser } from "./ports/graph-parser.port";

export function buildGraphParser(config: Config): GraphParser {
  switch (config.GRAPH_PARSER_MODE) {
    case "fixture":
      return new FixtureParser();
    case "http":
      return new HttpParser(config.GRAPH_PARSER_URL!);
    case "unavailable":
      return new UnavailableParser();
  }
}
