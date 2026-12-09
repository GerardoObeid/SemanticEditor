import {
  Body,
  Controller,
  Get,
  HttpCode,
  Param,
  ParseUUIDPipe,
  Post,
  UseGuards,
} from "@nestjs/common";
import {
  accessRequestCreateSchema,
  accessRequestDecisionSchema,
  type AccessRequestCreate,
  type AccessRequestDecision,
} from "@semproj/contracts";
import { AuthGuard } from "../../http/auth.guard";
import { CsrfGuard } from "../../http/csrf.guard";
import { PermissionGuard, RequirePermission } from "../../http/permission.guard";
import { ZodValidationPipe } from "../../http/zod-validation.pipe";
import { CurrentUser, type RequestUser } from "../../http/current-user.decorator";
import { AccessService } from "./access.service";

// Any signed-in account can ask for a permission; only users.manage decides.
@Controller("api/access-requests")
@UseGuards(AuthGuard, PermissionGuard, CsrfGuard)
export class AccessController {
  constructor(private readonly access: AccessService) {}

  @Post()
  @HttpCode(201)
  create(
    @CurrentUser() user: RequestUser,
    @Body(new ZodValidationPipe(accessRequestCreateSchema)) body: AccessRequestCreate,
  ) {
    return this.access.create(user, body);
  }

  @Get("mine")
  mine(@CurrentUser() user: RequestUser) {
    return this.access.mine(user.id);
  }

  @Get()
  @RequirePermission("users.manage")
  listAll() {
    return this.access.listAll();
  }

  @Post(":id/decision")
  @RequirePermission("users.manage")
  decide(
    @CurrentUser() user: RequestUser,
    @Param("id", ParseUUIDPipe) id: string,
    @Body(new ZodValidationPipe(accessRequestDecisionSchema)) body: AccessRequestDecision,
  ) {
    return this.access.decide(user.id, id, body);
  }
}
