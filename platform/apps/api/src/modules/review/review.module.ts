import { Module } from "@nestjs/common";
import { InfrastructureModule } from "../../infrastructure.module";
import { AuthModule } from "../auth/auth.module";
import { ReviewController } from "./review.controller";
import { ReviewService } from "./review.service";
import { SuspectsService } from "./suspects.service";
import { DatasetModule } from "../dataset/dataset.module";

@Module({
  imports: [InfrastructureModule, AuthModule, DatasetModule], // AuthModule: SessionService for the AuthGuard
  controllers: [ReviewController],
  providers: [ReviewService, SuspectsService],
})
export class ReviewModule {}
