import { Controller, Get, HttpException, Inject, Query, UseGuards } from "@nestjs/common";
import type { Config } from "../../config";
import { AuthGuard } from "../../http/auth.guard";

// PropBank frames to check a node's sense and roles. Public reference data, read-only:
// any signed-in user may look them up. The work is done by serving/frames (port 8103).
@Controller("api/frames")
@UseGuards(AuthGuard)
export class FramesController {
  constructor(@Inject("CONFIG") private readonly config: Config) {}

  @Get()
  async lookup(
    @Query("lemma") lemma?: string,
    @Query("text") text?: string,
    @Query("k") k?: string,
  ) {
    if (!lemma && !text) {
      throw new HttpException({ code: "BAD_REQUEST", message: "Give a lemma or a text" }, 400);
    }
    const url = new URL("/lookup", this.config.FRAMES_SERVICE_URL);
    if (lemma) url.searchParams.set("lemma", lemma.slice(0, 80));
    if (text) url.searchParams.set("text", text.slice(0, 600));
    url.searchParams.set("k", String(Math.min(25, Math.max(1, Number(k) || 6))));
    try {
      const response = await fetch(url, { signal: AbortSignal.timeout(15_000) });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      return await response.json();
    } catch (error) {
      throw new HttpException(
        {
          code: "FRAMES_UNAVAILABLE",
          message: `The frame service is not reachable: ${(error as Error).message}`,
        },
        503,
      );
    }
  }
}
