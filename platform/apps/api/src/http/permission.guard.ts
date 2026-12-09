import {
  CanActivate,
  ExecutionContext,
  ForbiddenException,
  Injectable,
  SetMetadata,
} from "@nestjs/common";
import { Reflector } from "@nestjs/core";
import { PERMISSIONS, type Permission } from "@semproj/contracts";

export const PERMISSIONS_KEY = "requiredPermissions";

export const RequirePermission = (...permissions: Permission[]) =>
  SetMetadata(PERMISSIONS_KEY, permissions);

// Deny by default: the permission must be an explicit row for this user. There
// are no user levels — permissions are the only access concept. Frontend
// affordances are advisory; this guard is authoritative.
@Injectable()
export class PermissionGuard implements CanActivate {
  constructor(private readonly reflector: Reflector) {}

  canActivate(context: ExecutionContext): boolean {
    const required = this.reflector.getAllAndOverride<Permission[]>(PERMISSIONS_KEY, [
      context.getHandler(),
      context.getClass(),
    ]);
    if (!required || required.length === 0) return true;
    const request = context.switchToHttp().getRequest();
    const user = request.user as { permissions?: string[] } | undefined;
    if (!user) throw new ForbiddenException({ code: "FORBIDDEN", message: "Not signed in" });
    const granted: string[] = user.permissions ?? [];
    const ok = required.every((p) => granted.includes(p));
    if (!ok) {
      // 404-style denial for a capability the user cannot discover (editor itself),
      // 403 when signed in but lacking a specific permission.
      const code = required.includes("editor") ? "NOT_FOUND" : "FORBIDDEN";
      throw new ForbiddenException({ code, message: "You do not have access to this" });
    }
    return true;
  }
}

function isValidPermission(p: string): p is Permission {
  return (PERMISSIONS as readonly string[]).includes(p);
}
