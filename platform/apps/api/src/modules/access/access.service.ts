import { HttpException, Inject, Injectable } from "@nestjs/common";
import { and, desc, eq } from "drizzle-orm";
import { drizzle } from "drizzle-orm/node-postgres";
import type {
  AccessRequest,
  AccessRequestCreate,
  AccessRequestDecision,
  Permission,
} from "@semproj/contracts";
import * as schema from "../../database/schema";

type Db = ReturnType<typeof drizzle>;
type RequestRow = typeof schema.accessRequests.$inferSelect;

// Access requests: an account asks for a permission it lacks; an administrator
// approves or denies it. Approval is the only way a permission is added this way.
@Injectable()
export class AccessService {
  constructor(@Inject("DB") private readonly db: Db) {}

  async create(
    user: { id: string; permissions: string[] },
    input: AccessRequestCreate,
  ): Promise<AccessRequest> {
    const permission = input.permission as Permission;
    if (user.permissions.includes(permission)) {
      throw new HttpException(
        { code: "ALREADY_GRANTED", message: "You already have this permission" },
        409,
      );
    }
    const pending = await this.db
      .select({ id: schema.accessRequests.id })
      .from(schema.accessRequests)
      .where(
        and(
          eq(schema.accessRequests.userId, user.id),
          eq(schema.accessRequests.permission, permission),
          eq(schema.accessRequests.status, "pending"),
        ),
      )
      .limit(1);
    if (pending[0]) {
      throw new HttpException(
        { code: "REQUEST_PENDING", message: "You already asked for this permission" },
        409,
      );
    }
    try {
      const inserted = await this.db
        .insert(schema.accessRequests)
        .values({ userId: user.id, permission, reason: input.reason })
        .returning({ id: schema.accessRequests.id });
      return this.viewOf(inserted[0]!.id);
    } catch (error) {
      // Two requests at the same time: the partial unique index keeps one.
      if ((error as { code?: string }).code === "23505") {
        throw new HttpException(
          { code: "REQUEST_PENDING", message: "You already asked for this permission" },
          409,
        );
      }
      throw error;
    }
  }

  async mine(userId: string): Promise<AccessRequest[]> {
    return this.listWhere(eq(schema.accessRequests.userId, userId));
  }

  async listAll(): Promise<AccessRequest[]> {
    return this.listWhere(undefined);
  }

  // Approve grants the permission row (once); deny only records the decision.
  async decide(
    actorId: string,
    requestId: string,
    input: AccessRequestDecision,
  ): Promise<AccessRequest> {
    await this.db.transaction(async (tx) => {
      const found = await tx
        .select()
        .from(schema.accessRequests)
        .where(eq(schema.accessRequests.id, requestId))
        .limit(1);
      const request: RequestRow | undefined = found[0];
      if (!request) throw new HttpException({ code: "NOT_FOUND", message: "No such request" }, 404);
      if (request.status !== "pending") {
        throw new HttpException(
          { code: "ALREADY_DECIDED", message: "This request was already decided" },
          409,
        );
      }
      if (input.decision === "approve") {
        const has = await tx
          .select({ permission: schema.userPermissions.permission })
          .from(schema.userPermissions)
          .where(
            and(
              eq(schema.userPermissions.userId, request.userId),
              eq(schema.userPermissions.permission, request.permission),
            ),
          )
          .limit(1);
        if (!has[0]) {
          await tx
            .insert(schema.userPermissions)
            .values({ userId: request.userId, permission: request.permission });
        }
      }
      await tx
        .update(schema.accessRequests)
        .set({
          status: input.decision === "approve" ? "approved" : "denied",
          decisionNote: input.note || null,
          decidedById: actorId,
          decidedAt: new Date(),
        })
        .where(eq(schema.accessRequests.id, requestId));
    });
    return this.viewOf(requestId);
  }

  private async viewOf(id: string): Promise<AccessRequest> {
    const rows = await this.listWhere(eq(schema.accessRequests.id, id));
    return rows[0]!;
  }

  private async listWhere(where: ReturnType<typeof eq> | undefined): Promise<AccessRequest[]> {
    const query = this.db
      .select({
        request: schema.accessRequests,
        email: schema.users.email,
        displayName: schema.users.displayName,
      })
      .from(schema.accessRequests)
      .innerJoin(schema.users, eq(schema.users.id, schema.accessRequests.userId))
      .orderBy(desc(schema.accessRequests.createdAt));
    const rows = await (where ? query.where(where) : query);
    return rows.map((r) => ({
      id: r.request.id,
      userId: r.request.userId,
      email: r.email,
      displayName: r.displayName,
      permission: r.request.permission,
      reason: r.request.reason,
      status: r.request.status as AccessRequest["status"],
      decisionNote: r.request.decisionNote,
      createdAt: r.request.createdAt.toISOString(),
      decidedAt: r.request.decidedAt ? r.request.decidedAt.toISOString() : null,
    }));
  }
}
