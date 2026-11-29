import { CanActivate, ExecutionContext, ForbiddenException, Injectable } from "@nestjs/common";
import { Reflector } from "@nestjs/core";
import type { Request } from "express";
import { PUBLIC_KEY } from "./public.decorator";

// CSRF: exact Origin match, Sec-Fetch-Site: same-origin when the browser sends it,
// and a session-bound token header on mutations. Runs after AuthGuard so the
// session's CSRF token is available. @Public() routes (no session yet) are exempt
// here but still pass the origin check in the middleware. Browser clients only; a
// machine client gets its own explicit scheme later, not a weakening of this one.
@Injectable()
export class CsrfGuard implements CanActivate {
  constructor(private readonly reflector: Reflector) {}

  canActivate(context: ExecutionContext): boolean {
    const isPublic = this.reflector.getAllAndOverride<boolean>(PUBLIC_KEY, [
      context.getHandler(),
      context.getClass(),
    ]);
    if (isPublic) return true;

    const request = context.switchToHttp().getRequest<Request>();
    const method = request.method.toUpperCase();
    if (method === "GET" || method === "HEAD" || method === "OPTIONS") return true;

    const user = (request as Request & { user?: { csrfToken?: string } }).user;
    if (!user?.csrfToken) {
      throw new ForbiddenException({ code: "CSRF_TOKEN", message: "Missing session" });
    }
    const token = request.headers["x-csrf-token"];
    if (typeof token !== "string" || token !== user.csrfToken) {
      throw new ForbiddenException({ code: "CSRF_TOKEN", message: "Missing or wrong CSRF token" });
    }
    return true;
  }
}

// Origin binding, checked before anything else runs (middleware stage, no session
// needed): a mutation without our exact origin is refused outright.
export function assertSameOrigin(request: Request, expectedOrigin: string): void {
  if (request.method === "GET" || request.method === "HEAD" || request.method === "OPTIONS") return;
  const origin = request.headers.origin;
  if (origin !== expectedOrigin) {
    throw new ForbiddenException({ code: "CSRF_ORIGIN", message: "Cross-site request refused" });
  }
  const fetchSite = request.headers["sec-fetch-site"];
  if (typeof fetchSite === "string" && fetchSite !== "same-origin") {
    throw new ForbiddenException({ code: "CSRF_ORIGIN", message: "Cross-site request refused" });
  }
}
