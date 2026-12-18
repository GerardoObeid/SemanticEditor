import { Module } from "@nestjs/common";
import { APP_FILTER, APP_GUARD } from "@nestjs/core";
import { InfrastructureModule } from "./infrastructure.module";
import { AuthGuard } from "./http/auth.guard";
import { CsrfGuard } from "./http/csrf.guard";
import { PermissionGuard } from "./http/permission.guard";
import { ProblemFilter } from "./http/problem.filter";
import { AuthModule } from "./modules/auth/auth.module";
import { EditorModule } from "./modules/editor/editor.module";
import { DatasetModule } from "./modules/dataset/dataset.module";
import { FramesModule } from "./modules/frames/frames.module";
import { ReviewModule } from "./modules/review/review.module";
import { UsersModule } from "./modules/users/users.module";
import { AccessModule } from "./modules/access/access.module";

// Composition root: the only place that knows all implementations.
@Module({
  imports: [
    InfrastructureModule,
    AuthModule,
    EditorModule,
    UsersModule,
    DatasetModule,
    FramesModule,
    ReviewModule,
    AccessModule,
  ],
  providers: [
    { provide: APP_FILTER, useClass: ProblemFilter },
    { provide: APP_GUARD, useClass: AuthGuard },
    { provide: APP_GUARD, useClass: PermissionGuard },
    { provide: APP_GUARD, useClass: CsrfGuard },
  ],
})
export class AppModule {}
