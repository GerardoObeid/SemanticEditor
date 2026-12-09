import "reflect-metadata";
import { resolve } from "node:path";
import { existsSync } from "node:fs";
import dotenv from "dotenv";
// pnpm runs with apps/api as cwd; the environment lives at the repo root.
const rootEnv = resolve(process.cwd(), "../../.env");
if (existsSync(rootEnv)) dotenv.config({ path: rootEnv });
import { NestFactory } from "@nestjs/core";
import cookieParser from "cookie-parser";
import type { NestExpressApplication } from "@nestjs/platform-express";
import type { Request } from "express";
import { AppModule } from "./app.module";
import { loadConfig } from "./config";
import { assertSameOrigin } from "./http/csrf.guard";

async function bootstrap() {
  const config = loadConfig();

  const app = await NestFactory.create<NestExpressApplication>(AppModule);
  app.use(cookieParser());
  // Origin binding happens before any guard, on the raw request.
  app.use(
    (
      req: Request,
      res: { status: (n: number) => { json: (b: unknown) => void } },
      next: () => void,
    ) => {
      try {
        assertSameOrigin(req, config.API_PUBLIC_ORIGIN);
        next();
      } catch {
        res.status(403).json({ code: "CSRF_ORIGIN", message: "Cross-site request refused" });
      }
    },
  );

  await app.listen(config.API_PORT, "127.0.0.1");
  console.log(
    `api listening on http://127.0.0.1:${config.API_PORT} (origin ${config.API_PUBLIC_ORIGIN})`,
  );
}

void bootstrap();
