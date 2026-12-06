import { Module } from "@nestjs/common";
import { InfrastructureModule } from "../../infrastructure.module";
import { AuthModule } from "../auth/auth.module"; // SessionService for the AuthGuard
import { AccessController } from "./access.controller";
import { AccessService } from "./access.service";

@Module({
  imports: [InfrastructureModule, AuthModule],
  controllers: [AccessController],
  providers: [AccessService],
})
export class AccessModule {}
