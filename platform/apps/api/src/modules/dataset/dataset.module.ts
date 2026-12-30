import { Module } from "@nestjs/common";
import { InfrastructureModule } from "../../infrastructure.module";
import { AuthModule } from "../auth/auth.module";
import { DatasetController } from "./dataset.controller";
import { DatasetService } from "./dataset.service";

@Module({
  imports: [InfrastructureModule, AuthModule], // AuthModule: SessionService for the AuthGuard
  controllers: [DatasetController],
  providers: [DatasetService],
  exports: [DatasetService],
})
export class DatasetModule {}
