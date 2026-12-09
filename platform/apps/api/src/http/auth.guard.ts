import {
  CanActivate,
  ExecutionContext,
  HttpException,
  Injectable,
  UnauthorizedException,
} from "@nestjs/common";
import { Reflector } from "@nestjs/core";
import { SESSION_COOKIE } from "./cookies";
import { PUBLIC_KEY } from "./public.decorator";
import type { RequestUser } from "./request-user";
import { SessionService } from "../modules/auth/session.service";

// Reads the opaque session cookie, validates it against the database and attaches
// the current user. Unauthenticated requests stop here with 401. Routes marked
// @Public() (the sign-in dance) are exempt.
@Injectable()
export class AuthGuard implements CanActivate {
  constructor(
    private readonly sessions: SessionService,
    private readonly reflector: Reflector,
  ) {}

  async canActivate(context: ExecutionContext): Promise<boolean> {
    const isPublic = this.reflector.getAllAndOverride<boolean>(PUBLIC_KEY, [
      context.getHandler(),
      context.getClass(),
    ]);
    if (isPublic) return true;
    const request = context.switchToHttp().getRequest();
    const token: string | undefined = request.cookies?.[SESSION_COOKIE];
    if (!token)
      throw new UnauthorizedException({ code: "UNAUTHENTICATED", message: "Sign in required" });
    const user = await this.sessions.validate(token);
    if (!user)
      throw new UnauthorizedException({ code: "UNAUTHENTICATED", message: "Session expired" });
    request.user = user;
    return true;
  }
}

export { RequestUser };
