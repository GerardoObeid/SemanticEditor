import { Module } from "@nestjs/common";
import { InfrastructureModule } from "../../infrastructure.module";
import { AuthModule } from "../auth/auth.module";
import { FramesController } from "./frames.controller";

@Module({
  imports: [InfrastructureModule, AuthModule], // AuthModule: SessionService for the AuthGuard
  controllers: [FramesController],
})
export class FramesModule {}
