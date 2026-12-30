import {
  Body,
  Controller,
  Delete,
  Get,
  HttpCode,
  Param,
  ParseUUIDPipe,
  Post,
  Query,
  UseGuards,
} from "@nestjs/common";
import {
  createReviewCommentSchema,
  gateInputSchema,
  reviewDecisionSchema,
  suspectDecisionSchema,
  type GateInput,
  type CreateReviewComment,
  type ReviewDecision,
} from "@semproj/contracts";
import { AuthGuard } from "../../http/auth.guard";
import { CsrfGuard } from "../../http/csrf.guard";
import { CurrentUser, type RequestUser } from "../../http/current-user.decorator";
import { PermissionGuard, RequirePermission } from "../../http/permission.guard";
import { ZodValidationPipe } from "../../http/zod-validation.pipe";
import { ReviewService } from "./review.service";
import { SuspectsService } from "./suspects.service";

// Review comments on dataset sentences. A reviewer sees and removes only their own open comments;
// the administrator (review.admin) sees all of them, decides, and exports. Nothing here edits the
// dataset.
@Controller("api/review")
@UseGuards(AuthGuard, PermissionGuard, CsrfGuard)
export class ReviewController {
  constructor(
    private readonly review: ReviewService,
    private readonly suspects: SuspectsService,
  ) {}

  @Post("comments")
  @RequirePermission("review")
  @HttpCode(201)
  create(
    @CurrentUser() user: RequestUser,
    @Body(new ZodValidationPipe(createReviewCommentSchema)) body: CreateReviewComment,
  ) {
    return this.review.create(user.id, body);
  }

  // Own comments, optionally those on one sentence.
  @Get("comments")
  @RequirePermission("review")
  mine(@CurrentUser() user: RequestUser, @Query("sentenceId") sentenceId?: string) {
    return this.review.mine(user.id, sentenceId);
  }

  @Delete("comments/:id")
  @RequirePermission("review")
  @HttpCode(204)
  async remove(@CurrentUser() user: RequestUser, @Param("id", ParseUUIDPipe) id: string) {
    await this.review.removeOwn(user.id, id);
  }

  @Get("admin/comments")
  @RequirePermission("review.admin")
  all(@Query("status") status?: string) {
    return this.review.all(status);
  }

  @Post("admin/comments/:id/decision")
  @RequirePermission("review.admin")
  decide(
    @CurrentUser() user: RequestUser,
    @Param("id", ParseUUIDPipe) id: string,
    @Body(new ZodValidationPipe(reviewDecisionSchema)) body: ReviewDecision,
  ) {
    return this.review.decide(user.id, id, body);
  }

  @Post("admin/export")
  @RequirePermission("review.admin")
  export() {
    return this.review.exportAccepted();
  }

  // The "To check" list for the person asking: priority 1 by default (2 are nodes with no known frame).
  @Get("suspects")
  @RequirePermission("review")
  suspectList(@CurrentUser() user: RequestUser, @Query("priority") priority?: string) {
    return this.suspects.list(user.id, priority === "2" ? 2 : 1);
  }

  // "It is fine as it is": one answer per suspect, tied to the graph it was raised on.
  @Post("suspects/:id/decision")
  @RequirePermission("review")
  @HttpCode(204)
  async suspectDecision(
    @CurrentUser() user: RequestUser,
    @Param("id") id: string,
    @Body(new ZodValidationPipe(suspectDecisionSchema)) _body: unknown,
  ) {
    await this.suspects.decideOk(user.id, id.slice(0, 80));
  }

  @Delete("suspects/:id/decision")
  @RequirePermission("review")
  @HttpCode(204)
  async undoSuspectDecision(@CurrentUser() user: RequestUser, @Param("id") id: string) {
    await this.suspects.undoOk(user.id, id.slice(0, 80));
  }

  // Would this graph pass the project gate as a replacement of the current one?
  @Post("gate")
  @RequirePermission("review")
  @HttpCode(200)
  gate(@Body(new ZodValidationPipe(gateInputSchema)) body: GateInput) {
    return this.suspects.gate(body);
  }
}
