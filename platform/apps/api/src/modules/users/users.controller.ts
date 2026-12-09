import {
  Body,
  Controller,
  Get,
  HttpCode,
  Param,
  ParseUUIDPipe,
  Post,
  Put,
  UseGuards,
} from "@nestjs/common";
import {
  createUserSchema,
  updateUserSchema,
  type CreateUserInput,
  type UpdateUserInput,
} from "@semproj/contracts";
import { AuthGuard } from "../../http/auth.guard";
import { CsrfGuard } from "../../http/csrf.guard";
import { PermissionGuard, RequirePermission } from "../../http/permission.guard";
import { ZodValidationPipe } from "../../http/zod-validation.pipe";
import { CurrentUser, type RequestUser } from "../../http/current-user.decorator";
import { UsersService } from "./users.service";

// User administration: list accounts, create accounts (deliberate provisioning),
// change role, permissions and disabled state. One capability, one permission.
@Controller("api/users")
@UseGuards(AuthGuard, PermissionGuard, CsrfGuard)
@RequirePermission("users.manage")
export class UsersController {
  constructor(private readonly users: UsersService) {}

  @Get()
  listUsers() {
    return this.users.listUsers();
  }

  @Post()
  @HttpCode(201)
  createUser(@Body(new ZodValidationPipe(createUserSchema)) body: CreateUserInput) {
    return this.users.createUser(body);
  }

  @Put(":userId")
  updateUser(
    @CurrentUser() user: RequestUser,
    @Param("userId", ParseUUIDPipe) userId: string,
    @Body(new ZodValidationPipe(updateUserSchema)) body: UpdateUserInput,
  ) {
    return this.users.updateUser(userId, { id: user.id }, body);
  }
}
