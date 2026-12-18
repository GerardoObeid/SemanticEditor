import { Controller, Get, Param, UseGuards } from "@nestjs/common";
import { AuthGuard } from "../../http/auth.guard";
import { CsrfGuard } from "../../http/csrf.guard";
import { PermissionGuard, RequirePermission } from "../../http/permission.guard";
import { DatasetService } from "./dataset.service";

// Dataset construction: browse our documents, their graphs, alignments and
// document-level links. Read-only; annotation comes later. Needs the developer permission.
@Controller("api/dataset")
@UseGuards(AuthGuard, PermissionGuard, CsrfGuard)
@RequirePermission("developer")
export class DatasetController {
  constructor(private readonly dataset: DatasetService) {}

  @Get("documents")
  catalog() {
    return this.dataset.catalog();
  }

  // The model-output documents: kept apart from the reviewed ones, never reviewed.
  @Get("expansion")
  expansion() {
    return this.dataset.expansion();
  }

  @Get("stats")
  stats() {
    return this.dataset.statistics();
  }

  @Get("documents/:id")
  document(@Param("id") id: string) {
    return this.dataset.document(id);
  }

  @Get("guidelines")
  guidelines() {
    return this.dataset.guidelines();
  }
}
