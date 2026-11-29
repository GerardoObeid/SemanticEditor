import { Module } from "@nestjs/common";
import { InfrastructureModule } from "../../infrastructure.module";
import { AuthController } from "./auth.controller";
import { OidcService } from "./oidc.service";
import { SessionService } from "./session.service";

@Module({
  imports: [InfrastructureModule],
  controllers: [AuthController],
  providers: [OidcService, SessionService],
  exports: [SessionService],
})
export class AuthModule {}
