import { Module } from "@nestjs/common";
import { InfrastructureModule } from "../../infrastructure.module";
import { AuthModule } from "../auth/auth.module";
import { ReviewController } from "./review.controller";
import { ReviewService } from "./review.service";

@Module({
  imports: [InfrastructureModule, AuthModule], // AuthModule: SessionService for the AuthGuard
  controllers: [ReviewController],
  providers: [ReviewService],
})
export class ReviewModule {}
