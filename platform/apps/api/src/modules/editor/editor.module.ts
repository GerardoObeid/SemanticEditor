import { Module } from "@nestjs/common";
import { InfrastructureModule } from "../../infrastructure.module";
import { AuthModule } from "../auth/auth.module";
import { EditorController } from "./editor.controller";
import { EditorService } from "./editor.service";
import { EditsService } from "./edits.service";
import { EditorRepository } from "./editor.repository";

@Module({
  imports: [InfrastructureModule, AuthModule], // AuthModule: SessionService for the AuthGuard
  controllers: [EditorController],
  providers: [EditorService, EditorRepository, EditsService],
  exports: [EditorService],
})
export class EditorModule {}
