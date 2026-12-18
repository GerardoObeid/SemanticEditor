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
  reviewDecisionSchema,
  type CreateReviewComment,
  type ReviewDecision,
} from "@semproj/contracts";
import { AuthGuard } from "../../http/auth.guard";
import { CsrfGuard } from "../../http/csrf.guard";
import { CurrentUser, type RequestUser } from "../../http/current-user.decorator";
import { PermissionGuard, RequirePermission } from "../../http/permission.guard";
import { ZodValidationPipe } from "../../http/zod-validation.pipe";
import { ReviewService } from "./review.service";

// Review comments on dataset sentences. A reviewer sees and removes only their own open comments;
// the administrator (review.admin) sees all of them, decides, and exports. Nothing here edits the
// dataset.
@Controller("api/review")
@UseGuards(AuthGuard, PermissionGuard, CsrfGuard)
export class ReviewController {
  constructor(private readonly review: ReviewService) {}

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
}
