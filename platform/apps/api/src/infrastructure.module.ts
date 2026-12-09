import { Module } from "@nestjs/common";
import { loadConfig } from "./config";
import { createDatabase } from "./database/client";
import { buildGraphParser } from "./modules/editor/graph-parser.factory";

const config = loadConfig();
const { drizzle, pool } = createDatabase(config.DATABASE_URL);

// The shared adapters every module receives. This is the composition seam:
// the modules know the tokens, only this file knows the implementations.
const PROVIDERS = [
  { provide: "CONFIG", useValue: config },
  { provide: "DB", useValue: drizzle },
  { provide: "PG_POOL", useValue: pool },
  { provide: "GRAPH_PARSER", useFactory: () => buildGraphParser(config) },
];

@Module({
  providers: PROVIDERS,
  exports: PROVIDERS,
})
export class InfrastructureModule {}
